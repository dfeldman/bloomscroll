// Timeline items store. OWNED BY FE-READ.
//
// The TimelineView derives an ItemQuery from the route (scope + params + state filter + view mode)
// and calls `setQuery()`. The store loads pages with an opaque cursor, keeps a small cache of recent
// timelines (so returning from the reader restores the list and scroll position instantly), and
// exposes optimistic item mutations that keep the library's unread counts in sync.
import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'
import { api, ApiError } from '@/api/client'
import type { ID, Item, ItemQuery, ItemState, ItemSummary, MarkReadRequest } from '@/api/types'
import { router } from '@/router'
import { groupItems, type GroupMode } from '@/components/items/time'
import { useLibraryStore } from './library'
import { useUiStore } from './ui'

export type TimelineScope = 'all' | 'today' | 'starred' | 'collection' | 'feed' | 'tag' | 'search'

export interface TimelineQuery {
  scope: TimelineScope
  /** collection / subscription id */
  id?: ID
  tag?: string
  q?: string
  state: ItemState
  order: 'newest' | 'oldest'
  /** continuous mode embeds full content with smaller pages */
  continuous: boolean
}

interface CachedTimeline {
  key: string
  query: TimelineQuery
  items: ItemSummary[]
  nextCursor: string | null
  total: number | null
  scrollTop: number
  selectedIndex: number
  openId: ID | null
  at: number
}

const CACHE_MAX = 6
const CACHE_TTL = 15 * 60 * 1000
const DETAIL_MAX = 40

function localMidnightISO(): string {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  return d.toISOString()
}

export function queryKey(q: TimelineQuery): string {
  return JSON.stringify([q.scope, q.id ?? null, q.tag ?? null, q.q ?? null, q.state, q.order, q.continuous])
}

export function toApiQuery(q: TimelineQuery, cursor?: string | null): ItemQuery {
  const out: ItemQuery = { state: q.state, order: q.order, limit: q.continuous ? 10 : 40 }
  if (q.continuous) out.include_content = true
  if (cursor) out.cursor = cursor
  switch (q.scope) {
    case 'today':
      out.since = localMidnightISO()
      break
    case 'starred':
      out.state = 'starred'
      break
    case 'collection':
      out.collection_id = q.id
      break
    case 'feed':
      out.subscription_id = q.id
      break
    case 'tag':
      out.tag = q.tag
      break
    case 'search':
      out.q = q.q
      break
  }
  return out
}

export const useItemsStore = defineStore('items', () => {
  const query = ref<TimelineQuery | null>(null)
  const key = ref('')
  const items = ref<ItemSummary[]>([])
  const nextCursor = ref<string | null>(null)
  const total = ref<number | null>(null)
  const loading = ref(false) // first page
  const loadingMore = ref(false)
  const error = ref<string | null>(null)
  const loaded = ref(false)
  const selectedIndex = ref(-1)
  /** Item open in the desktop split-pane reader (null = closed). */
  const openId = ref<ID | null>(null)
  /** Scroll position of the timeline, saved before leaving and restored on return. */
  const scrollTop = ref(0)
  /** Set when restoring from cache so the view knows to restore scroll. */
  const restoredFromCache = ref(false)

  const cache = shallowRef<CachedTimeline[]>([])
  /** Full item details (with content_html) fetched by the reader. */
  const details = ref<Record<number, Item>>({})
  const detailOrder: ID[] = []
  const detailInflight = new Map<ID, Promise<Item>>()

  let reqToken = 0

  /** How the timeline is grouped (set by TimelineView from settings; 'feed' falls back to 'date' in feed scope). */
  const groupBy = ref<GroupMode>('date')
  /** Groups as displayed; each entry's `index` is its position in `ordered`. */
  const groups = computed(() => groupItems(items.value, groupBy.value))
  /** Items in VISUAL order (group by group) — selection, j/k and prev/next all use this. */
  const ordered = computed<ItemSummary[]>(() => groups.value.flatMap((g) => g.items.map((e) => e.item)))

  const hasMore = computed(() => nextCursor.value != null)
  const selected = computed(() => ordered.value[selectedIndex.value] ?? null)
  const unreadLoaded = computed(() => items.value.filter((i) => !i.read).length)
  const searchIsEmpty = computed(() => query.value?.scope === 'search' && !query.value.q?.trim())

  // ---------- cache ----------
  function snapshot() {
    if (!query.value || !loaded.value) return
    const entry: CachedTimeline = {
      key: key.value,
      query: query.value,
      items: items.value,
      nextCursor: nextCursor.value,
      total: total.value,
      scrollTop: scrollTop.value,
      selectedIndex: selectedIndex.value,
      openId: openId.value,
      at: Date.now(),
    }
    cache.value = [entry, ...cache.value.filter((c) => c.key !== entry.key)].slice(0, CACHE_MAX)
  }

  /** Persist the current scroll position (call before navigating away). */
  function saveScroll(top: number) {
    scrollTop.value = top
    snapshot()
  }

  /**
   * Point the store at a timeline. Reloads only if the query changed; otherwise keeps the
   * current list. Recently viewed timelines are restored from cache (items + scroll).
   */
  async function setQuery(q: TimelineQuery, opts: { force?: boolean } = {}) {
    const k = queryKey(q)
    if (!opts.force && k === key.value && (loaded.value || loading.value)) {
      restoredFromCache.value = loaded.value
      return
    }
    snapshot()
    query.value = q
    key.value = k
    openId.value = null
    const hit = !opts.force ? cache.value.find((c) => c.key === k && Date.now() - c.at < CACHE_TTL) : undefined
    if (hit) {
      reqToken++
      items.value = hit.items
      nextCursor.value = hit.nextCursor
      total.value = hit.total
      scrollTop.value = hit.scrollTop
      selectedIndex.value = hit.selectedIndex
      openId.value = hit.openId
      error.value = null
      loading.value = false
      loadingMore.value = false
      loaded.value = true
      restoredFromCache.value = true
      return
    }
    restoredFromCache.value = false
    await loadFirst()
  }

  async function loadFirst() {
    const q = query.value
    if (!q) return
    const token = ++reqToken
    items.value = []
    nextCursor.value = null
    total.value = null
    selectedIndex.value = -1
    scrollTop.value = 0
    error.value = null
    loaded.value = false
    loadingMore.value = false
    if (q.scope === 'search' && !q.q?.trim()) {
      loading.value = false
      loaded.value = true
      return
    }
    loading.value = true
    try {
      const page = await api.items.list(toApiQuery(q))
      if (token !== reqToken) return
      syncDetails(page.items)
      items.value = page.items
      nextCursor.value = page.next_cursor
      total.value = page.total ?? null
      loaded.value = true
    } catch (e) {
      if (token !== reqToken) return
      error.value = e instanceof Error ? e.message : 'Something went wrong'
    } finally {
      if (token === reqToken) loading.value = false
    }
  }

  async function loadMore() {
    const q = query.value
    if (!q || !nextCursor.value || loading.value || loadingMore.value || error.value) return
    const token = reqToken
    loadingMore.value = true
    try {
      const page = await api.items.list(toApiQuery(q, nextCursor.value))
      if (token !== reqToken) return
      syncDetails(page.items)
      const seen = new Set(items.value.map((i) => i.id))
      items.value = items.value.concat(page.items.filter((i) => !seen.has(i.id)))
      nextCursor.value = page.next_cursor
      if (page.total != null) total.value = page.total
    } catch (e) {
      if (token !== reqToken) return
      ui().toast(`Couldn’t load more: ${e instanceof Error ? e.message : 'error'}`, 'error', { label: 'Retry', run: () => loadMore() })
    } finally {
      if (token === reqToken) loadingMore.value = false
    }
  }

  /** Reload the current timeline from the top (drops cache for it). */
  async function reload() {
    if (!query.value) return
    cache.value = cache.value.filter((c) => c.key !== key.value)
    openId.value = null
    await loadFirst()
  }

  /** Forget all cached timelines (e.g. after mark-all-read elsewhere). */
  function invalidate() {
    cache.value = []
  }

  // ---------- local patching ----------
  function eachCopy(id: ID, fn: (it: ItemSummary) => void) {
    for (const it of items.value) if (it.id === id) fn(it)
    const d = details.value[id]
    if (d) fn(d)
    for (const c of cache.value) if (c.key !== key.value) for (const it of c.items) if (it.id === id) fn(it)
  }

  /** A freshly fetched list page is newer than any cached detail: copy its per-user state over, so a
   * stale detail (e.g. still unread after a server-side mark-all) can't trigger a second decrement. */
  function syncDetails(fresh: ItemSummary[]) {
    for (const it of fresh) {
      const d = details.value[it.id]
      if (!d) continue
      d.read = it.read
      d.starred = it.starred
      d.playback_position = it.playback_position
      d.playback_completed = it.playback_completed
    }
  }

  /**
   * Set `read` on every local copy (current list, details, cached timelines) matching `pred`, without
   * touching counts. Use after a bulk server-side mark (whole feed / collection / everything) so
   * unloaded or cached copies don't keep claiming to be unread. Callers refresh counts themselves.
   */
  function applyReadLocally(pred: (it: ItemSummary) => boolean, read = true): ItemSummary[] {
    const changed: ItemSummary[] = []
    const fix = (it: ItemSummary) => {
      if (it.read !== read && pred(it)) {
        it.read = read
        changed.push(it)
      }
    }
    items.value.forEach(fix)
    Object.values(details.value).forEach(fix)
    for (const c of cache.value) c.items.forEach(fix)
    return changed
  }
  function applySubscriptionsReadLocally(subIds: ID[] | null, before?: string): ItemSummary[] {
    const set = subIds ? new Set(subIds) : null
    const t = before ? Date.parse(before) : null
    return applyReadLocally(
      (it) => (!set || set.has(it.subscription_id)) && (t == null || !it.published_at || Date.parse(it.published_at) <= t),
    )
  }

  function findItem(id: ID): ItemSummary | null {
    return details.value[id] ?? items.value.find((i) => i.id === id) ?? null
  }

  function rememberDetail(item: Item) {
    details.value[item.id] = item
    const i = detailOrder.indexOf(item.id)
    if (i >= 0) detailOrder.splice(i, 1)
    detailOrder.push(item.id)
    while (detailOrder.length > DETAIL_MAX) {
      const old = detailOrder.shift()!
      delete details.value[old]
    }
    // keep the list copy in sync with fresher server state
    for (const it of items.value) {
      if (it.id === item.id) {
        it.tags = item.tags
        it.ai_summary = item.ai_summary
      }
    }
  }

  /** Load full item details (cached). */
  async function fetchDetail(id: ID, opts: { force?: boolean } = {}): Promise<Item> {
    const have = details.value[id]
    if (have && !opts.force) return have
    // prefetch + open of the same item overlap constantly (j/k): share one request
    let req = !opts.force ? detailInflight.get(id) : undefined
    if (!req) {
      req = api.items.get(id)
      detailInflight.set(id, req)
      req.then(
        () => detailInflight.get(id) === req && detailInflight.delete(id),
        () => detailInflight.get(id) === req && detailInflight.delete(id),
      )
    }
    const item = { ...(await req) }
    // preserve optimistic local state if the user toggled something while loading
    const local = items.value.find((i) => i.id === id)
    if (local) {
      item.read = local.read
      item.starred = local.starred
    }
    rememberDetail(item)
    return details.value[id]
  }

  function prefetchDetail(id: ID | undefined) {
    if (id == null || details.value[id]) return
    fetchDetail(id).catch(() => {})
  }

  // ---------- mutations ----------
  function markRead(item: ItemSummary, read = true) {
    const current = findItem(item.id) ?? item
    if (current.read === read && item.read === read) return
    eachCopy(item.id, (it) => (it.read = read))
    item.read = read
    library().bumpUnread(item.subscription_id, read ? -1 : 1, item.kind === 'podcast')
    api.items.update(item.id, { read }).catch((e) => {
      // Only roll back if nothing changed it since (a later toggle owns the state and the counts).
      if ((findItem(item.id) ?? item).read !== read) return
      eachCopy(item.id, (it) => (it.read = !read))
      item.read = !read
      library().bumpUnread(item.subscription_id, read ? 1 : -1, item.kind === 'podcast')
      ui().toast(`Couldn’t update item: ${e instanceof Error ? e.message : 'error'}`, 'error')
    })
  }

  function toggleRead(item: ItemSummary) {
    markRead(item, !item.read)
  }

  function toggleStar(item: ItemSummary) {
    const starred = !item.starred
    const lib = library()
    eachCopy(item.id, (it) => (it.starred = starred))
    item.starred = starred
    lib.counts.starred = Math.max(0, lib.counts.starred + (starred ? 1 : -1))
    api.items.update(item.id, { starred }).catch((e) => {
      if ((findItem(item.id) ?? item).starred !== starred) return
      eachCopy(item.id, (it) => (it.starred = !starred))
      item.starred = !starred
      lib.counts.starred = Math.max(0, lib.counts.starred + (starred ? -1 : 1))
      ui().toast(`Couldn’t update star: ${e instanceof Error ? e.message : 'error'}`, 'error')
    })
  }

  /** Mark everything in the current scope as read, with an Undo toast. */
  async function markAllRead() {
    const q = query.value
    if (!q) return
    const previouslyUnread = items.value.filter((i) => !i.read)
    const ids = previouslyUnread.map((i) => i.id)
    let body: MarkReadRequest
    switch (q.scope) {
      case 'all':
        body = { before: new Date().toISOString() }
        break
      case 'feed':
        body = { subscription_id: q.id, before: new Date().toISOString() }
        break
      case 'collection':
        body = { collection_id: q.id, before: new Date().toISOString() }
        break
      default:
        if (!ids.length) {
          ui().toast('Nothing unread here', 'info')
          return
        }
        body = { item_ids: ids }
    }
    for (const it of previouslyUnread) eachCopy(it.id, (x) => (x.read = true))
    try {
      const res = await api.items.markRead(body)
      // A scope-wide mark also covered items that aren't in this list (details, other cached timelines).
      if (q.scope === 'all') applySubscriptionsReadLocally(null, body.before)
      else if (q.scope === 'feed' && q.id != null) applySubscriptionsReadLocally([q.id], body.before)
      else if (q.scope === 'collection' && q.id != null)
        applySubscriptionsReadLocally(library().collectionById.get(q.id)?.subscription_ids ?? [], body.before)
      invalidate()
      await library().refreshCounts().catch(() => {})
      const n = res.updated
      // The server reports exactly which items it changed, so Undo restores all of them — including
      // ones never loaded on screen. Fall back to the loaded ids for very large marks (no item_ids).
      const undoIds = res.item_ids ?? ids
      ui().toast(n ? `Marked ${n} item${n === 1 ? '' : 's'} as read` : 'All caught up', 'success', undoIds.length
        ? {
            label: 'Undo',
            run: async () => {
              for (const id of undoIds) eachCopy(id, (x) => (x.read = false))
              try {
                await api.items.markRead({ item_ids: undoIds, read: false })
                invalidate()
                await library().refreshCounts()
              } catch (e) {
                ui().toast(`Undo failed: ${e instanceof Error ? e.message : 'error'}`, 'error')
              }
            },
          }
        : undefined)
    } catch (e) {
      for (const it of previouslyUnread) eachCopy(it.id, (x) => (x.read = false))
      ui().toast(`Couldn’t mark as read: ${e instanceof Error ? e.message : 'error'}`, 'error')
    }
  }

  /** Mark a set of loaded items read (e.g. one feed group), with Undo. */
  async function markItemsRead(list: ItemSummary[], label?: string) {
    const targets = list.filter((i) => !i.read)
    if (!targets.length) return
    const ids = targets.map((i) => i.id)
    const lib = library()
    for (const it of targets) {
      eachCopy(it.id, (x) => (x.read = true))
      lib.bumpUnread(it.subscription_id, -1, it.kind === 'podcast')
    }
    const revert = () => {
      for (const it of targets) {
        eachCopy(it.id, (x) => (x.read = false))
        lib.bumpUnread(it.subscription_id, 1, it.kind === 'podcast')
      }
    }
    try {
      await api.items.markRead({ item_ids: ids, read: true })
      invalidate()
      const n = ids.length
      ui().toast(`Marked ${n} item${n === 1 ? '' : 's'}${label ? ` from ${label}` : ''} as read`, 'success', {
        label: 'Undo',
        run: async () => {
          revert()
          try {
            await api.items.markRead({ item_ids: ids, read: false })
          } catch (e) {
            ui().toast(`Undo failed: ${e instanceof Error ? e.message : 'error'}`, 'error')
            lib.refreshCounts().catch(() => {})
          }
        },
      })
    } catch (e) {
      revert()
      ui().toast(`Couldn’t mark as read: ${e instanceof Error ? e.message : 'error'}`, 'error')
    }
  }

  /** Generate an AI summary. Returns the updated item, or null if AI is disabled / failed. */
  async function summarize(id: ID): Promise<Item | null> {
    try {
      const item = await api.items.summarize(id)
      const local = findItem(id)
      if (local) {
        item.read = local.read
        item.starred = local.starred
      }
      rememberDetail(item)
      return details.value[id]
    } catch (e) {
      if (e instanceof ApiError && e.code === 'ai_disabled') {
        ui().toast('AI features are turned off', 'info', {
          label: 'Settings → AI',
          run: () => {
            router.push('/settings?tab=ai')
          },
        })
      } else {
        ui().toast(`Summary failed: ${e instanceof Error ? e.message : 'error'}`, 'error')
      }
      return null
    }
  }

  // ---------- selection ----------
  function select(index: number) {
    if (!ordered.value.length) {
      selectedIndex.value = -1
      return
    }
    selectedIndex.value = Math.max(0, Math.min(ordered.value.length - 1, index))
  }
  function indexOf(id: ID) {
    return ordered.value.findIndex((i) => i.id === id)
  }
  function neighbor(id: ID, dir: 1 | -1): ItemSummary | null {
    const i = indexOf(id)
    if (i < 0) return null
    return ordered.value[i + dir] ?? null
  }
  function setGroupBy(mode: GroupMode) {
    if (mode === groupBy.value) return
    const keep = selected.value?.id
    groupBy.value = mode
    selectedIndex.value = keep != null ? indexOf(keep) : -1
  }

  function library() {
    return useLibraryStore()
  }
  function ui() {
    return useUiStore()
  }

  return {
    query, key, items, nextCursor, total, loading, loadingMore, error, loaded, selectedIndex, openId, scrollTop,
    restoredFromCache, details, groupBy, groups, ordered, hasMore, selected, unreadLoaded, searchIsEmpty,
    setQuery, loadMore, reload, invalidate, saveScroll, snapshot, findItem, fetchDetail, prefetchDetail,
    markRead, toggleRead, toggleStar, markAllRead, markItemsRead, summarize, applyReadLocally, applySubscriptionsReadLocally, select, indexOf, neighbor, setGroupBy,
  }
})
