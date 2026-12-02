// Podcast player store. OWNED BY FE-POD — implementation may change, but this exported API is a
// contract other components rely on: play(item), enqueue(item), toggle(), pause(), seek(s),
// skip(delta), current, playing, position, duration, queue, isCurrent(id), hasMedia, rate.
//
// The single HTMLAudioElement lives here (not in a component) so playback survives navigation.
// Extra API used by the player UI and podcast views:
//   loading, error, buffered, ended, sleep, sleepRemaining, patches,
//   resume(), retry(), skipBack(), skipForward(), setRate(r), playNext(item), removeFromQueue(id),
//   moveInQueue(from, to), clearQueue(), next(), previous(), isQueued(id), setSleepTimer(m|'episode'|null),
//   markPlayed(item, played), view(item), progressOf(item), positionOf(item), stop()
import { defineStore } from 'pinia'
import { computed, reactive, ref, watch } from 'vue'
import { api, ApiError, getUserId } from '@/api/client'
import type { ID, ItemSummary } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import { useItemsStore } from '@/stores/items'

type Snapshot = Omit<ItemSummary, 'content_html'>
export type SleepMode = { kind: 'time'; endsAt: number; minutes: number } | { kind: 'episode' } | null

interface Persisted {
  v: 1
  current: Snapshot | null
  position: number
  queue: Snapshot[]
}

const SAVE_INTERVAL_MS = 15_000

function snapshot(item: ItemSummary): Snapshot {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { content_html: _omit, ...rest } = item as ItemSummary
  return { ...rest, tags: [...(rest.tags ?? [])] }
}

// Bind persistence to the user this page was loaded for. switchUser() changes the stored user id
// and then reloads; the pagehide save must still go to the *previous* user's key, not the new one.
let boundUid: number | null = null
function storageKey(): string | null {
  if (boundUid == null) boundUid = getUserId()
  const uid = boundUid
  return uid == null ? null : `bloomscroll.player.${uid}`
}

function isTypingTarget(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false
  if (el.isContentEditable) return true
  const tag = el.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || tag === 'BUTTON' || tag === 'A' || el.getAttribute('role') === 'slider'
}

export const usePlayerStore = defineStore('player', () => {
  const session = useSessionStore()
  const library = useLibraryStore()
  const ui = useUiStore()
  // Lazily resolved: the items store owns the timeline/reader copies whose `read` must agree with ours.
  const itemsStore = () => useItemsStore()

  // ---------------------------------------------------------------- state
  const current = ref<Snapshot | null>(null)
  const queue = ref<Snapshot[]>([])
  const playing = ref(false)
  const position = ref(0)
  const duration = ref(0)
  const buffered = ref(0) // seconds buffered ahead (end of range containing currentTime)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const ended = ref(false)
  const rate = ref<number>(session.podcast.playback_rate || 1)
  const sleep = ref<SleepMode>(null)
  const sleepRemaining = ref(0) // seconds, for 'time' mode
  /** Local overrides for items whose playback state changed in this session (keyed by id). */
  const patches = reactive(new Map<ID, Partial<Pick<ItemSummary, 'playback_position' | 'playback_completed' | 'read'>>>())

  const hasMedia = computed(() => !!current.value)
  const remaining = computed(() => Math.max(0, duration.value - position.value))
  const progress = computed(() => (duration.value > 0 ? Math.min(1, position.value / duration.value) : 0))

  // ---------------------------------------------------------------- audio element
  const audio: HTMLAudioElement | null = typeof Audio !== 'undefined' ? new Audio() : null
  if (audio) {
    audio.preload = 'metadata'
    ;(audio as HTMLAudioElement & { preservesPitch?: boolean }).preservesPitch = true
  }
  let loadedSrcFor: ID | null = null // item id whose src is set on the element
  let pendingSeek: number | null = null
  let metadataReady = false
  let lastServerSave = 0
  let lastSavedPos = -1
  let lastLocalSave = 0
  let lastPositionState = 0

  function srcFor(item: Snapshot) {
    return item.enclosure?.url ?? ''
  }

  function loadSrc(item: Snapshot, startAt: number) {
    if (!audio) return
    metadataReady = false
    pendingSeek = startAt > 0 ? startAt : null
    error.value = null
    ended.value = false
    buffered.value = 0
    audio.src = srcFor(item)
    audio.playbackRate = rate.value
    loadedSrcFor = item.id
    audio.load()
  }

  let playEpoch = 0
  async function startPlayback() {
    if (!audio) return
    const epoch = ++playEpoch
    try {
      loading.value = true
      await audio.play()
    } catch (e) {
      const err = e as DOMException
      // A newer play()/load superseded this one: its state belongs to the newer episode.
      if (epoch !== playEpoch) return
      loading.value = false
      playing.value = false
      if (err?.name === 'AbortError') return // superseded by another load
      if (err?.name === 'NotAllowedError') ui.toast('Tap play to start listening', 'info')
      else if (!error.value) error.value = 'This episode could not be played.'
    }
  }

  // ---------------------------------------------------------------- core API
  function isCurrent(id: ID) {
    return current.value?.id === id
  }

  function startPositionFor(item: ItemSummary | Snapshot): number {
    const p = patches.get(item.id)
    const completed = p?.playback_completed ?? item.playback_completed
    if (completed) return 0
    const pos = p?.playback_position ?? item.playback_position ?? 0
    const dur = item.enclosure?.duration_seconds ?? 0
    // Don't resume within the last 10s; start over instead.
    if (dur && pos > dur - 10) return 0
    return pos
  }

  function play(item: ItemSummary) {
    if (!item.enclosure?.url) {
      ui.toast('This episode has no audio file', 'error')
      return
    }
    if (isCurrent(item.id) && current.value) {
      resume()
      return
    }
    // Save where we were in the previous episode.
    if (current.value) persistPosition(true)
    const snap = snapshot(item)
    const wasCompleted = patches.get(item.id)?.playback_completed ?? item.playback_completed
    const start = startPositionFor(item)
    if (wasCompleted) {
      setPatch(item.id, { playback_completed: false, playback_position: 0 })
      api.items.update(item.id, { playback_completed: false, playback_position: 0 }).catch(() => {})
      snap.playback_completed = false
    }
    queue.value = queue.value.filter((q) => q.id !== item.id)
    current.value = snap
    position.value = start
    duration.value = item.enclosure.duration_seconds ?? 0
    lastSavedPos = start
    lastServerSave = Date.now()
    loadSrc(snap, start)
    updateMediaMetadata()
    saveLocal(true)
    void startPlayback()
  }

  function resume() {
    if (!audio || !current.value) return
    if (loadedSrcFor !== current.value.id || error.value) {
      const at = ended.value ? 0 : position.value
      loadSrc(current.value, at)
    } else if (ended.value) {
      seek(0)
      ended.value = false
    }
    // Replaying a finished episode: it is no longer completed (mirrors play()).
    const cur = current.value
    if (view(cur).playback_completed) {
      setPatch(cur.id, { playback_completed: false })
      current.value = { ...cur, playback_completed: false }
      api.items.update(cur.id, { playback_completed: false }).catch(() => {})
    }
    void startPlayback()
  }

  function pause() {
    audio?.pause()
    playing.value = false
  }

  function toggle() {
    if (!current.value) return
    if (playing.value || (audio && !audio.paused)) pause()
    else resume()
  }

  function stop() {
    if (current.value) persistPosition(true)
    audio?.pause()
    if (audio) {
      audio.removeAttribute('src')
      audio.load()
    }
    loadedSrcFor = null
    current.value = null
    playing.value = false
    position.value = 0
    duration.value = 0
    loading.value = false
    error.value = null
    ui.playerExpanded = false
    saveLocal(true)
    if ('mediaSession' in navigator) navigator.mediaSession.metadata = null
  }

  function retry() {
    if (!current.value) return
    error.value = null
    loadSrc(current.value, position.value)
    void startPlayback()
  }

  function seek(seconds: number) {
    if (!current.value) return
    const max = duration.value > 0 ? duration.value : Number.POSITIVE_INFINITY
    const s = Math.max(0, Math.min(seconds, max))
    position.value = s
    ended.value = false
    if (audio && loadedSrcFor === current.value.id && metadataReady) audio.currentTime = s
    else pendingSeek = s
    updatePositionState(true)
    saveLocal(true)
    schedulePersist()
  }

  function skip(delta: number) {
    seek(position.value + delta)
  }
  function skipBack() {
    skip(-(session.podcast.skip_back_seconds || 15))
  }
  function skipForward() {
    skip(session.podcast.skip_forward_seconds || 30)
  }

  function setRate(r: number) {
    const v = Math.max(0.5, Math.min(3, Math.round(r * 100) / 100))
    rate.value = v
    if (audio) audio.playbackRate = v
    updatePositionState(true)
    if (rateTimer) clearTimeout(rateTimer)
    rateTimer = setTimeout(() => session.updateSettings({ podcast: { playback_rate: rate.value } }).catch(() => {}), 400)
  }
  let rateTimer: ReturnType<typeof setTimeout> | null = null

  // ---------------------------------------------------------------- queue
  function isQueued(id: ID) {
    return queue.value.some((q) => q.id === id)
  }
  function enqueue(item: ItemSummary) {
    if (isCurrent(item.id)) return
    if (!queue.value.some((q) => q.id === item.id)) queue.value.push(snapshot(item))
  }
  function playNext(item: ItemSummary) {
    if (isCurrent(item.id)) return
    queue.value = [snapshot(item), ...queue.value.filter((q) => q.id !== item.id)]
  }
  function removeFromQueue(id: ID) {
    queue.value = queue.value.filter((q) => q.id !== id)
  }
  function moveInQueue(from: number, to: number) {
    const q = [...queue.value]
    if (from < 0 || from >= q.length || to < 0 || to >= q.length || from === to) return
    const [it] = q.splice(from, 1)
    q.splice(to, 0, it)
    queue.value = q
  }
  function clearQueue() {
    queue.value = []
  }
  function next() {
    const n = queue.value[0]
    if (n) play(n as ItemSummary)
  }
  function previous() {
    // No history: restart the episode (standard podcast-app behaviour).
    seek(0)
  }

  // ---------------------------------------------------------------- per-item state helpers
  function setPatch(id: ID, p: Partial<Pick<ItemSummary, 'playback_position' | 'playback_completed' | 'read'>>) {
    patches.set(id, { ...(patches.get(id) ?? {}), ...p })
  }
  /** Item merged with any local playback changes from this session. */
  function view<T extends ItemSummary | Snapshot>(item: T): T {
    const p = patches.get(item.id)
    const live = isCurrent(item.id) ? { playback_position: position.value } : null
    if (!p && !live) return item
    return { ...item, ...(p ?? {}), ...(live ?? {}) }
  }
  function positionOf(item: ItemSummary | Snapshot): number {
    if (isCurrent(item.id)) return position.value
    return patches.get(item.id)?.playback_position ?? item.playback_position ?? 0
  }
  function durationOf(item: ItemSummary | Snapshot): number {
    if (isCurrent(item.id) && duration.value) return duration.value
    return item.enclosure?.duration_seconds ?? 0
  }
  function progressOf(item: ItemSummary | Snapshot): number {
    const v = view(item)
    if (v.playback_completed) return 1
    const d = durationOf(item)
    return d > 0 ? Math.min(1, positionOf(item) / d) : 0
  }

  /** Current read state: the items store copy (timeline/reader) is authoritative when present, since
   * marking read there doesn't go through our patches. */
  function isReadNow(item: ItemSummary | Snapshot): boolean {
    const known = itemsStore().findItem(item.id)
    return known ? known.read : !!view(item).read
  }
  /** Propagate a read change made here to the timeline/reader copies (no count change). */
  function syncReadToItems(id: ID, read: boolean) {
    itemsStore().applyReadLocally((it) => it.id === id, read)
  }
  /** Apply a read state that changed elsewhere (e.g. "mark all played") to our local overrides. */
  function setReadLocally(ids: ID[], read: boolean) {
    for (const id of ids) {
      const p = patches.get(id)
      if (p && 'read' in p) setPatch(id, { read })
    }
    if (current.value && ids.includes(current.value.id)) current.value = { ...current.value, read }
  }

  async function markPlayed(item: ItemSummary | Snapshot, played = true) {
    const wasUnread = !isReadNow(item)
    const patch = played
      ? { playback_completed: true, playback_position: 0, read: true }
      : { playback_completed: false, playback_position: 0, read: false }
    setPatch(item.id, patch)
    if (played && wasUnread) library.bumpUnread(item.subscription_id, -1, true)
    if (!played && !wasUnread) library.bumpUnread(item.subscription_id, 1, true)
    syncReadToItems(item.id, played)
    if (played) removeFromQueue(item.id)
    try {
      await api.items.update(item.id, patch)
    } catch {
      ui.toast('Could not update episode', 'error')
      library.refreshCounts().catch(() => {})
    }
  }

  // ---------------------------------------------------------------- persistence
  function saveLocal(force = false) {
    const now = Date.now()
    if (!force && now - lastLocalSave < 2000) return
    lastLocalSave = now
    try {
      const key = storageKey()
      if (!key) return
      const data: Persisted = { v: 1, current: current.value, position: position.value, queue: queue.value }
      localStorage.setItem(key, JSON.stringify(data))
    } catch {
      /* ignore quota/private mode */
    }
  }

  function restoreLocal() {
    if (current.value) return
    try {
      const key = storageKey()
      const raw = key ? localStorage.getItem(key) : null
      if (!raw) return
      const data = JSON.parse(raw) as Persisted
      if (data?.v !== 1) return
      queue.value = Array.isArray(data.queue) ? data.queue.filter((q) => q?.enclosure?.url) : []
      if (data.current?.enclosure?.url) {
        current.value = data.current
        const pos = Math.max(data.position || 0, data.current.playback_completed ? 0 : data.current.playback_position || 0)
        position.value = pos
        duration.value = data.current.enclosure.duration_seconds ?? 0
        lastSavedPos = pos
        updateMediaMetadata()
        verifyRestored(data.current.id)
      }
      verifyRestoredQueue(queue.value.map((q) => q.id))
    } catch {
      /* ignore */
    }
  }

  /** The restored episode may have expired on the server since it was saved: drop it on 404 (unless
   * the user has already started it — the enclosure URL itself may still play). */
  function verifyRestored(id: ID) {
    api.items
      .get(id)
      .catch((e) => {
        if (!(e instanceof ApiError) || e.status !== 404) return
        if (current.value?.id !== id || loadedSrcFor === id) return
        current.value = null
        position.value = 0
        duration.value = 0
        saveLocal(true)
        updateMediaMetadata()
      })
  }

  /** Drop queued episodes that have expired on the server since the queue was saved. */
  function verifyRestoredQueue(ids: ID[]) {
    for (const id of ids.slice(0, 50)) {
      api.items.get(id).catch((e) => {
        if (!(e instanceof ApiError) || e.status !== 404) return
        if (!queue.value.some((q) => q.id === id)) return
        queue.value = queue.value.filter((q) => q.id !== id)
        saveLocal(true)
      })
    }
  }

  let persistTimer: ReturnType<typeof setTimeout> | null = null
  function schedulePersist() {
    if (persistTimer) clearTimeout(persistTimer)
    persistTimer = setTimeout(() => persistPosition(true), 600)
  }

  /** Save the current position to the server (best effort). */
  function persistPosition(force = false) {
    const item = current.value
    if (!item) return
    const pos = Math.floor(audio && loadedSrcFor === item.id && metadataReady ? audio.currentTime : position.value)
    if (!force && Math.abs(pos - lastSavedPos) < 2) return
    if (Math.abs(pos - lastSavedPos) < 1 && force && lastSavedPos >= 0) return
    if (ended.value) return
    // Marked played (e.g. "Mark played" in the full player): don't write a position back over it.
    // Resuming playback clears the completed flag first, so saving starts again then.
    if (patches.get(item.id)?.playback_completed) return
    lastSavedPos = pos
    lastServerSave = Date.now()
    setPatch(item.id, { playback_position: pos })
    current.value = { ...item, playback_position: pos }
    saveLocal(true)
    api.items.update(item.id, { playback_position: pos }).catch(() => {})
  }

  async function onEnded() {
    const item = current.value
    if (!item) return
    ended.value = true
    playing.value = false
    position.value = duration.value || position.value
    const autoRead = session.podcast.auto_mark_played
    const wasUnread = !isReadNow(item)
    const patch: { playback_completed: boolean; playback_position: number; read?: boolean } = {
      playback_completed: true,
      playback_position: 0,
    }
    if (autoRead) patch.read = true
    setPatch(item.id, patch)
    current.value = { ...item, ...patch }
    if (autoRead && wasUnread) library.bumpUnread(item.subscription_id, -1, true)
    if (autoRead) syncReadToItems(item.id, true)
    api.items.update(item.id, patch).catch(() => {})

    if (sleep.value?.kind === 'episode') {
      setSleepTimer(null)
      ui.toast('Sleep timer ended', 'info')
      saveLocal(true)
      return
    }
    if (queue.value.length) next()
    else saveLocal(true)
  }

  // ---------------------------------------------------------------- sleep timer
  let sleepInterval: ReturnType<typeof setInterval> | null = null
  function setSleepTimer(mode: number | 'episode' | null) {
    if (sleepInterval) clearInterval(sleepInterval)
    sleepInterval = null
    sleepRemaining.value = 0
    if (audio) audio.volume = 1
    if (mode == null) {
      sleep.value = null
      return
    }
    if (mode === 'episode') {
      sleep.value = { kind: 'episode' }
      return
    }
    const endsAt = Date.now() + mode * 60_000
    sleep.value = { kind: 'time', endsAt, minutes: mode }
    sleepRemaining.value = mode * 60
    sleepInterval = setInterval(() => {
      const s = sleep.value
      if (!s || s.kind !== 'time') return
      const left = Math.max(0, Math.round((s.endsAt - Date.now()) / 1000))
      sleepRemaining.value = left
      // gentle fade over the last 10s
      if (audio && left <= 10) audio.volume = Math.max(0.05, left / 10)
      if (left <= 0) {
        pause()
        setSleepTimer(null)
        ui.toast('Sleep timer ended — paused', 'info')
      }
    }, 1000)
  }

  // ---------------------------------------------------------------- media session
  function absUrl(u: string) {
    try {
      return new URL(u, location.href).href
    } catch {
      return u
    }
  }
  function updateMediaMetadata() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return
    const it = current.value
    if (!it) {
      navigator.mediaSession.metadata = null
      return
    }
    const art = it.image_url || it.feed_image_url
    const sizes = ['96x96', '128x128', '192x192', '256x256', '384x384', '512x512']
    const artwork = art ? sizes.map((s) => ({ src: absUrl(art), sizes: s, type: art.endsWith('.webp') ? 'image/webp' : undefined })) : []
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: it.title || 'Untitled episode',
        artist: it.author || it.feed_title,
        album: it.feed_title,
        artwork: artwork.map((a) => (a.type ? a : { src: a.src, sizes: a.sizes })),
      })
    } catch {
      /* ignore */
    }
  }
  function updatePositionState(force = false) {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return
    const now = Date.now()
    if (!force && now - lastPositionState < 1000) return
    lastPositionState = now
    const d = duration.value
    if (!Number.isFinite(d) || d <= 0) return
    try {
      navigator.mediaSession.setPositionState({
        duration: d,
        playbackRate: rate.value,
        position: Math.min(Math.max(0, position.value), d),
      })
    } catch {
      /* ignore */
    }
  }
  function setupMediaSession() {
    if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return
    const ms = navigator.mediaSession
    const handlers: [MediaSessionAction, MediaSessionActionHandler][] = [
      ['play', () => resume()],
      ['pause', () => pause()],
      ['stop', () => pause()],
      ['seekbackward', (d) => skip(-(d.seekOffset || session.podcast.skip_back_seconds || 15))],
      ['seekforward', (d) => skip(d.seekOffset || session.podcast.skip_forward_seconds || 30)],
      ['seekto', (d) => {
        if (d.seekTime == null) return
        if (d.fastSeek && audio && 'fastSeek' in audio && metadataReady) {
          audio.fastSeek(d.seekTime)
          position.value = d.seekTime
        } else seek(d.seekTime)
      }],
      ['previoustrack', () => previous()],
      ['nexttrack', () => next()],
    ]
    for (const [action, h] of handlers) {
      try {
        ms.setActionHandler(action, h)
      } catch {
        /* unsupported action */
      }
    }
  }

  // ---------------------------------------------------------------- element events
  if (audio) {
    audio.addEventListener('loadedmetadata', () => {
      metadataReady = true
      if (Number.isFinite(audio.duration) && audio.duration > 0) duration.value = audio.duration
      audio.playbackRate = rate.value // iOS resets it on load
      if (pendingSeek != null) {
        try {
          audio.currentTime = Math.min(pendingSeek, duration.value || pendingSeek)
        } catch {
          /* ignore */
        }
        pendingSeek = null
      }
      updatePositionState(true)
    })
    audio.addEventListener('durationchange', () => {
      if (Number.isFinite(audio.duration) && audio.duration > 0) duration.value = audio.duration
    })
    audio.addEventListener('timeupdate', () => {
      if (!metadataReady || pendingSeek != null) return
      position.value = audio.currentTime
      updatePositionState()
      saveLocal()
      if (playing.value && Date.now() - lastServerSave >= SAVE_INTERVAL_MS) persistPosition()
    })
    audio.addEventListener('progress', () => {
      const b = audio.buffered
      const t = audio.currentTime
      let end = 0
      for (let i = 0; i < b.length; i++) {
        if (b.start(i) <= t + 1 && b.end(i) >= t) end = Math.max(end, b.end(i))
      }
      buffered.value = end
    })
    audio.addEventListener('play', () => {
      playing.value = true
      if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'playing'
    })
    audio.addEventListener('playing', () => {
      playing.value = true
      loading.value = false
      error.value = null
    })
    audio.addEventListener('pause', () => {
      playing.value = false
      loading.value = false
      if ('mediaSession' in navigator) navigator.mediaSession.playbackState = 'paused'
      if (!audio.ended) persistPosition(true)
    })
    audio.addEventListener('waiting', () => {
      if (!audio.paused) loading.value = true
    })
    audio.addEventListener('stalled', () => {
      if (!audio.paused && audio.readyState < 3) loading.value = true
    })
    audio.addEventListener('canplay', () => {
      loading.value = false
    })
    audio.addEventListener('seeked', () => {
      position.value = audio.currentTime
      loading.value = false
    })
    audio.addEventListener('ended', () => void onEnded())
    audio.addEventListener('error', () => {
      if (!audio.getAttribute('src')) return
      loading.value = false
      playing.value = false
      const code = audio.error?.code
      error.value =
        code === 2 ? 'Network error while loading audio.' : code === 4 ? 'Audio format not supported or file unavailable.' : 'Playback failed.'
    })
  }

  // ---------------------------------------------------------------- global wiring
  if (typeof window !== 'undefined') {
    setupMediaSession()
    restoreLocal()

    const flush = () => {
      saveLocal(true)
      if (current.value && playing.value) persistPosition(true)
    }
    window.addEventListener('pagehide', flush)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') flush()
    })

    // Space toggles playback when not typing / not focused on a control. Other handlers win
    // if they call preventDefault first.
    document.addEventListener('keydown', (e) => {
      if (e.defaultPrevented || e.repeat) return
      if (e.code !== 'Space' && e.key !== ' ') return
      if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return
      if (!hasMedia.value || isTypingTarget(e.target)) return
      // Outside the podcast pages & full player, space keeps its native "scroll page" meaning.
      const path = location.pathname
      if (!ui.playerExpanded && !path.startsWith('/podcast')) return
      e.preventDefault()
      toggle()
    })

    // Expose the mini-player height to layout code as --player-offset.
    watch(
      hasMedia,
      (has) => {
        document.documentElement.style.setProperty('--player-offset', has ? 'var(--player-height)' : '0px')
        if (has) document.documentElement.setAttribute('data-has-player', '')
        else document.documentElement.removeAttribute('data-has-player')
      },
      { immediate: true },
    )
  }

  // Settings arrive asynchronously; keep rate in sync with the user's preference.
  watch(
    () => session.podcast.playback_rate,
    (r) => {
      if (!r || r === rate.value) return
      rate.value = r
      if (audio) audio.playbackRate = r
    },
  )
  // The user id may be resolved after the store is created (first load) — try restoring then.
  watch(
    () => session.user?.id,
    () => restoreLocal(),
  )
  watch(queue, () => saveLocal(true), { deep: true })
  watch(() => current.value?.id, () => updateMediaMetadata())

  return {
    // contract
    current, queue, playing, position, duration, rate, hasMedia, isCurrent, play, enqueue, toggle, pause, seek, skip,
    // extras
    buffered, loading, error, ended, remaining, progress, sleep, sleepRemaining, patches,
    resume, retry, stop, skipBack, skipForward, setRate,
    isQueued, playNext, removeFromQueue, moveInQueue, clearQueue, next, previous,
    setSleepTimer, markPlayed, setReadLocally, view, positionOf, durationOf, progressOf,
  }
})
