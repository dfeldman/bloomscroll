// FROZEN CONTRACT — collections, subscriptions and unread counts for the current user.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { Collection, Counts, ID, Subscription } from '@/api/types'

export const useLibraryStore = defineStore('library', () => {
  const collections = ref<Collection[]>([])
  const subscriptions = ref<Subscription[]>([])
  const counts = ref<Counts>({ unread: 0, starred: 0, in_progress: 0, podcasts_unread: 0, subscriptions: {}, collections: {} })
  const loaded = ref(false)

  const subById = computed(() => new Map(subscriptions.value.map((s) => [s.id, s])))
  const collectionById = computed(() => new Map(collections.value.map((c) => [c.id, c])))
  const podcasts = computed(() => subscriptions.value.filter((s) => s.kind === 'podcast'))
  const articles = computed(() => subscriptions.value.filter((s) => s.kind === 'article'))
  /** Subscriptions in no collection at all. */
  const uncollected = computed(() => subscriptions.value.filter((s) => s.collection_ids.length === 0))

  function subsInCollection(id: ID): Subscription[] {
    const c = collectionById.value.get(id)
    if (!c) return []
    return c.subscription_ids.map((sid) => subById.value.get(sid)).filter((s): s is Subscription => !!s)
  }
  function unreadForSub(id: ID): number {
    return counts.value.subscriptions[String(id)] ?? subById.value.get(id)?.unread_count ?? 0
  }
  function unreadForCollection(id: ID): number {
    return counts.value.collections[String(id)] ?? collectionById.value.get(id)?.unread_count ?? 0
  }

  async function load() {
    const [c, s, n] = await Promise.all([api.collections.list(), api.subscriptions.list(), api.items.counts()])
    collections.value = c
    subscriptions.value = s
    counts.value = n
    loaded.value = true
  }
  // Coalesce bursts of refreshCounts() calls (polling, focus, visibility, per-action refreshes)
  // into at most one in-flight request plus one trailing request.
  let countsInFlight: Promise<void> | null = null
  let countsQueued = false
  // A counts response requested before a local bump is older than that bump: applying it would undo
  // the optimistic change (until the next poll). Discard it and re-fetch once instead.
  let lastBumpAt = 0
  let staleRetry = false
  async function refreshCounts(): Promise<void> {
    if (countsInFlight) {
      countsQueued = true
      return countsInFlight
    }
    countsInFlight = (async () => {
      try {
        const startedAt = Date.now()
        const n = await api.items.counts()
        if (lastBumpAt >= startedAt && !staleRetry) {
          staleRetry = true
          countsQueued = true
        } else {
          staleRetry = false
          counts.value = n
        }
      } finally {
        countsInFlight = null
      }
      if (countsQueued) {
        countsQueued = false
        await refreshCounts()
      }
    })()
    return countsInFlight
  }
  async function refreshCollections() {
    collections.value = await api.collections.list()
  }

  function upsertSub(s: Subscription) {
    const i = subscriptions.value.findIndex((x) => x.id === s.id)
    if (i >= 0) subscriptions.value.splice(i, 1, s)
    else subscriptions.value.push(s)
  }

  async function addSubscription(url: string, opts: { title?: string; collection_ids?: ID[] } = {}) {
    const s = await api.subscriptions.create({ url, ...opts })
    upsertSub(s)
    await Promise.all([refreshCollections(), refreshCounts()])
    return s
  }
  async function updateSubscription(id: ID, patch: Parameters<typeof api.subscriptions.update>[1]) {
    const s = await api.subscriptions.update(id, patch)
    upsertSub(s)
    if (patch.collection_ids) await refreshCollections()
    return s
  }
  async function removeSubscription(id: ID) {
    await api.subscriptions.remove(id)
    subscriptions.value = subscriptions.value.filter((s) => s.id !== id)
    await Promise.all([refreshCollections(), refreshCounts()])
  }
  async function refreshSubscription(id: ID) {
    const s = await api.subscriptions.refresh(id)
    upsertSub(s)
    await refreshCounts()
    return s
  }
  async function uploadArtwork(id: ID, f: File) {
    const s = await api.subscriptions.uploadImage(id, f)
    upsertSub(s)
    return s
  }
  async function removeArtwork(id: ID) {
    const s = await api.subscriptions.removeImage(id)
    upsertSub(s)
    return s
  }

  async function createCollection(b: Parameters<typeof api.collections.create>[0]) {
    const c = await api.collections.create(b)
    collections.value.push(c)
    if (b.subscription_ids?.length) subscriptions.value = await api.subscriptions.list()
    return c
  }
  async function updateCollection(id: ID, b: Parameters<typeof api.collections.update>[1]) {
    const c = await api.collections.update(id, b)
    const i = collections.value.findIndex((x) => x.id === id)
    if (i >= 0) collections.value.splice(i, 1, c)
    if (b.subscription_ids) subscriptions.value = await api.subscriptions.list()
    return c
  }
  async function removeCollection(id: ID) {
    await api.collections.remove(id)
    collections.value = collections.value.filter((c) => c.id !== id)
    subscriptions.value = subscriptions.value.map((s) => ({ ...s, collection_ids: s.collection_ids.filter((x) => x !== id) }))
  }
  async function reorderCollections(ids: ID[]) {
    collections.value = await api.collections.reorder(ids)
  }

  /** Locally adjust unread counts after marking items read/unread (delta = -1 for read). */
  function bumpUnread(subscriptionId: ID, delta: number, isPodcast = false) {
    lastBumpAt = Date.now()
    const k = String(subscriptionId)
    counts.value.subscriptions[k] = Math.max(0, (counts.value.subscriptions[k] ?? 0) + delta)
    counts.value.unread = Math.max(0, counts.value.unread + delta)
    if (isPodcast) counts.value.podcasts_unread = Math.max(0, counts.value.podcasts_unread + delta)
    for (const c of collections.value) {
      if (c.subscription_ids.includes(subscriptionId)) {
        const ck = String(c.id)
        counts.value.collections[ck] = Math.max(0, (counts.value.collections[ck] ?? 0) + delta)
      }
    }
  }

  return {
    collections, subscriptions, counts, loaded, subById, collectionById, podcasts, articles, uncollected,
    subsInCollection, unreadForSub, unreadForCollection, load, refreshCounts, refreshCollections, upsertSub,
    addSubscription, updateSubscription, removeSubscription, refreshSubscription, uploadArtwork, removeArtwork,
    createCollection, updateCollection, removeCollection, reorderCollections, bumpUnread,
  }
})
