// Cursor-paginated episode list with infinite scroll. OWNED BY FE-POD.
import { computed, ref, shallowRef, watch, type Ref } from 'vue'
import { useIntersectionObserver } from '@vueuse/core'
import { api } from '@/api/client'
import type { ItemQuery, ItemSummary } from '@/api/types'

export function useEpisodePages(query: () => ItemQuery | null, opts: { pageSize?: number } = {}) {
  const items = shallowRef<ItemSummary[]>([])
  const cursor = ref<string | null>(null)
  const total = ref<number | null>(null)
  const loading = ref(false)
  const loadingMore = ref(false)
  const error = ref<string | null>(null)
  const loaded = ref(false)
  const hasMore = computed(() => !!cursor.value)
  const sentinel: Ref<HTMLElement | null> = ref(null)
  let seq = 0

  async function load() {
    const q = query()
    if (!q) return
    const my = ++seq
    loading.value = true
    error.value = null
    try {
      const page = await api.items.list({ limit: opts.pageSize ?? 30, ...q })
      if (my !== seq) return
      items.value = page.items
      cursor.value = page.next_cursor
      total.value = page.total ?? null
      loaded.value = true
    } catch (e) {
      if (my !== seq) return
      error.value = (e as Error)?.message || 'Could not load episodes'
    } finally {
      if (my === seq) loading.value = false
    }
  }

  async function loadMore() {
    const q = query()
    if (!q || !cursor.value || loadingMore.value || loading.value) return
    const my = seq
    loadingMore.value = true
    try {
      const page = await api.items.list({ limit: opts.pageSize ?? 30, ...q, cursor: cursor.value })
      if (my !== seq) return
      const seen = new Set(items.value.map((i) => i.id))
      items.value = [...items.value, ...page.items.filter((i) => !seen.has(i.id))]
      cursor.value = page.next_cursor
    } catch (e) {
      if (my === seq) error.value = (e as Error)?.message || 'Could not load more episodes'
    } finally {
      loadingMore.value = false
    }
  }

  function replace(item: ItemSummary) {
    items.value = items.value.map((i) => (i.id === item.id ? item : i))
  }

  const visible = ref(false)
  useIntersectionObserver(
    sentinel,
    (entries) => {
      visible.value = entries.some((e) => e.isIntersecting)
    },
    { rootMargin: '600px 0px' },
  )
  // Keep loading while the sentinel stays in view (also re-triggers after a page arrives).
  watch(
    () => visible.value && hasMore.value && !loading.value && !loadingMore.value && !error.value,
    (go) => {
      if (go) void loadMore()
    },
  )

  watch(
    () => JSON.stringify(query()),
    () => {
      items.value = []
      cursor.value = null
      loaded.value = false
      void load()
    },
    { immediate: true },
  )

  return { items, total, loading, loadingMore, error, loaded, hasMore, sentinel, load, loadMore, replace }
}
