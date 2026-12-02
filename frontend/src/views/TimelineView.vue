<script setup lang="ts">
// Timeline: All / Today / Starred / Collection / Feed / Tag / Search. OWNED BY FE-READ.
// View modes: list · cards · magazine · continuous (Google Reader–style full articles).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDebounceFn, useIntersectionObserver, useLocalStorage, useResizeObserver } from '@vueuse/core'
import {
  AlertTriangle, ArrowUp, ArrowDownWideNarrow, Calendar, List, ArrowUpNarrowWide, CheckCheck, CloudOff, ExternalLink, Folder, Hash, Inbox,
  LayoutGrid, MoreHorizontal, Newspaper, PartyPopper, RefreshCw, Rows3, Rss, ScrollText, Search, Settings2, Star, Sun,
  X,
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { Counts, GroupBy, ItemState, ItemSummary, ViewMode } from '@/api/types'
import { useItemsStore, queryKey, type TimelineQuery, type TimelineScope } from '@/stores/items'
import { useLibraryStore } from '@/stores/library'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { useBreakpoints } from '@/composables/useBreakpoints'
import { useKeyboard } from '@/composables/useKeyboard'
import { useInfiniteScroll } from '@/composables/useInfiniteScroll'
import FeedArt from '@/components/ui/FeedArt.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Spinner from '@/components/ui/Spinner.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import DropdownMenu, { type MenuEntry } from '@/components/ui/DropdownMenu.vue'
import { resolveIcon } from '@/components/ui/icons'
import { requestSearchFocus } from '@/components/layout/shell'
import ItemRow from '@/components/items/ItemRow.vue'
import ItemCard from '@/components/items/ItemCard.vue'
import MagazineLayout from '@/components/items/MagazineLayout.vue'
import ContinuousArticle from '@/components/items/ContinuousArticle.vue'
import ArticleReader from '@/components/items/ArticleReader.vue'
import DayDivider from '@/components/items/DayDivider.vue'
import GroupHeader from '@/components/items/GroupHeader.vue'
import ItemSkeletons from '@/components/items/ItemSkeletons.vue'
import { fullDate, hostname, relativeLong, type TimelineGroup } from '@/components/items/time'
import { getScrollParent, getScrollTop, openOriginal, prefersReducedMotion, setScrollTop } from '@/components/items/dom'

const route = useRoute()
const router = useRouter()
const store = useItemsStore()
const library = useLibraryStore()
const session = useSessionStore()
const ui = useUiStore()
const { isDesktop, isMobile } = useBreakpoints()

const VIEWS: ViewMode[] = ['list', 'cards', 'magazine', 'continuous']
const STATES: ItemState[] = ['unread', 'all', 'starred']

// ---------------------------------------------------------------- route → query
const scope = computed<TimelineScope>(() => (route.meta.scope as TimelineScope) ?? 'all')
const routeId = computed(() => (route.params.id ? Number(route.params.id) : undefined))
const sub = computed(() => (scope.value === 'feed' && routeId.value != null ? library.subById.get(routeId.value) : undefined))
const collection = computed(() =>
  scope.value === 'collection' && routeId.value != null ? library.collectionById.get(routeId.value) : undefined,
)
const tagName = computed(() => String(route.params.tag ?? ''))
const searchQ = computed(() => String(route.query.q ?? ''))

const scopeKey = computed(() => `${scope.value}${routeId.value != null ? ':' + routeId.value : scope.value === 'tag' ? ':' + tagName.value : ''}`)
const savedViews = useLocalStorage<Record<string, ViewMode>>('bloomscroll.timeline.views', {})

const stateFilter = computed<ItemState>(() => {
  if (scope.value === 'starred') return 'starred'
  const q = String(route.query.state ?? '') as ItemState
  if (STATES.includes(q)) return q
  if (scope.value === 'search') return 'all'
  return session.reading.hide_read ? 'unread' : 'all'
})
const order = computed<'newest' | 'oldest'>(() => {
  const q = String(route.query.order ?? '')
  return q === 'oldest' || q === 'newest' ? q : session.reading.sort
})
const view = computed<ViewMode>(() => {
  const q = String(route.query.view ?? '') as ViewMode
  if (VIEWS.includes(q)) return q
  const pv = sub.value?.prefs?.view as ViewMode | undefined
  if (pv && VIEWS.includes(pv)) return pv
  const saved = savedViews.value[scopeKey.value]
  if (saved && VIEWS.includes(saved)) return saved
  return VIEWS.includes(session.reading.default_view) ? session.reading.default_view : 'cards'
})

const tlQuery = computed<TimelineQuery>(() => ({
  scope: scope.value,
  id: routeId.value,
  tag: scope.value === 'tag' ? tagName.value : undefined,
  q: scope.value === 'search' ? searchQ.value.trim() : undefined,
  state: stateFilter.value,
  order: order.value,
  continuous: view.value === 'continuous',
}))

// ---------------------------------------------------------------- layout refs & measurements
const root = ref<HTMLElement | null>(null)
const bar = ref<HTMLElement | null>(null)
const hero = ref<HTMLElement | null>(null)
const sentinel = ref<HTMLElement | null>(null)
const searchInput = ref<HTMLInputElement | null>(null)
const barH = ref(56)
const topOffset = ref(0)
const readLine = computed(() => topOffset.value + barH.value)

function measureOffsets() {
  const v = getComputedStyle(document.documentElement).getPropertyValue('--app-top-offset')
  topOffset.value = parseFloat(v) || 0
}
useResizeObserver(bar, (entries) => {
  const h = entries[0]?.borderBoxSize?.[0]?.blockSize ?? entries[0]?.contentRect.height
  if (h) barH.value = Math.round(h)
  measureOffsets()
})

const heroVisible = ref(true)
useIntersectionObserver(
  hero,
  ([e]) => {
    heroVisible.value = !!e?.isIntersecting
  },
  { rootMargin: '-120px 0px 0px 0px' },
)

// ---------------------------------------------------------------- scroll position
let scrollRaf = 0
function currentScrollTop(): number {
  return getScrollTop(getScrollParent(root.value))
}
function onScroll() {
  if (scrollRaf) return
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0
    if (!root.value) return
    store.scrollTop = currentScrollTop()
    if (view.value === 'continuous') trackCurrentArticle()
  })
}
async function restoreScroll() {
  await nextTick()
  const top = store.restoredFromCache ? store.scrollTop : 0
  // two frames: let cached content lay out first
  requestAnimationFrame(() =>
    requestAnimationFrame(() => {
      const t = getScrollParent(root.value)
      if (store.restoredFromCache) setScrollTop(t, top)
      else if (getScrollTop(t) > (hero.value?.offsetHeight ?? 0)) setScrollTop(t, 0)
    }),
  )
}

watch(
  () => queryKey(tlQuery.value),
  async () => {
    if (root.value) store.scrollTop = currentScrollTop()
    await store.setQuery(tlQuery.value)
    restoreScroll()
  },
  { immediate: true },
)

const hasTopbarSlot = ref(false)
onMounted(() => {
  hasTopbarSlot.value = !!document.getElementById('topbar-actions')
  measureOffsets()
  document.addEventListener('scroll', onScroll, { capture: true, passive: true })
  window.addEventListener('resize', measureOffsets, { passive: true })
  if (scope.value === 'search' && !searchQ.value) nextTick(() => searchInput.value?.focus())
})
onBeforeUnmount(() => {
  if (root.value) store.saveScroll(currentScrollTop())
  document.removeEventListener('scroll', onScroll, { capture: true })
  window.removeEventListener('resize', measureOffsets)
  cancelAnimationFrame(scrollRaf)
})

// ---------------------------------------------------------------- infinite scroll
useInfiniteScroll(sentinel, () => store.loadMore(), {
  enabled: computed(() => store.hasMore && store.loaded && !store.loading && !store.loadingMore && !store.error),
})

// ---------------------------------------------------------------- derived display data
// ---------------------------------------------------------------- grouping
const groupSetting = computed<GroupBy>(() => {
  const g = session.reading.group_by
  return g === 'feed' || g === 'none' ? g : 'date'
})
/** Grouping by feed inside a single feed is pointless → fall back to date. */
const groupMode = computed<GroupBy>(() => (scope.value === 'feed' && groupSetting.value === 'feed' ? 'date' : groupSetting.value))
watch(groupMode, (m) => store.setGroupBy(m), { immediate: true })
const groups = computed(() => store.groups)
async function setGroupBy(g: GroupBy) {
  if (g === groupSetting.value) return
  try {
    await session.updateSettings({ reading: { group_by: g } })
  } catch {
    ui.toast('Couldn’t save grouping preference', 'error')
  }
}
/** In All/Collection scopes a feed group stands for the whole feed, so show its real unread count
 * (not just the loaded items) and mark the whole feed read on the server. */
const groupCoversWholeFeed = computed(() => scope.value === 'all' || scope.value === 'collection')
function groupUnread(g: TimelineGroup<ItemSummary>) {
  const loaded = g.items.reduce((n, e) => n + (e.item.read ? 0 : 1), 0)
  if (!groupCoversWholeFeed.value || !g.feed) return loaded
  return Math.max(loaded, library.unreadForSub(g.feed.subscription_id))
}
async function markGroup(g: TimelineGroup<ItemSummary>) {
  if (!groupCoversWholeFeed.value || !g.feed) {
    store.markItemsRead(g.items.map((e) => e.item), g.feed ? `${g.feed.title}` : undefined)
    return
  }
  // Whole feed: one server call, then local copies + server-true counts. (Previously this also ran
  // markItemsRead's optimistic bump + item_ids POST in parallel; if that POST failed after the
  // counts refresh, its revert inflated the counts.)
  const feed = g.feed
  const loadedUnread = g.items.map((e) => e.item).filter((i) => !i.read)
  // `before` must also cover loaded items dated in the future (some feeds do that), since we flip them locally.
  const maxLoaded = Math.max(Date.now(), ...loadedUnread.map((i) => (i.published_at ? Date.parse(i.published_at) || 0 : 0)))
  const before = new Date(maxLoaded).toISOString()
  const ids = loadedUnread.map((i) => i.id)
  const changed = store.applySubscriptionsReadLocally([feed.subscription_id], before)
  for (const it of loadedUnread) if (!it.read) changed.push(it)
  for (const it of loadedUnread) it.read = true
  library.bumpUnread(feed.subscription_id, -library.unreadForSub(feed.subscription_id), library.subById.get(feed.subscription_id)?.kind === 'podcast')
  try {
    const { updated, item_ids } = await api.items.markRead({ subscription_id: feed.subscription_id, before })
    store.invalidate()
    await library.refreshCounts().catch(() => {})
    // Undo restores exactly what the server changed (incl. items never loaded), else the loaded ones.
    const undoIds = item_ids ?? ids
    const undoSet = new Set(undoIds)
    ui.toast(`Marked ${updated} item${updated === 1 ? '' : 's'} from ${feed.title} as read`, 'success', undoIds.length
      ? {
          label: 'Undo',
          run: async () => {
            store.applyReadLocally((i) => undoSet.has(i.id), false)
            try {
              await api.items.markRead({ item_ids: undoIds, read: false })
              store.invalidate()
            } catch (e) {
              ui.toast(`Undo failed: ${e instanceof Error ? e.message : 'error'}`, 'error')
            }
            library.refreshCounts().catch(() => {})
          },
        }
      : undefined)
  } catch (e) {
    for (const it of changed) it.read = false
    library.refreshCounts().catch(() => {})
    ui.toast(`Couldn’t mark as read: ${e instanceof Error ? e.message : 'error'}`, 'error')
  }
}
const splitOpen = computed(() => isDesktop.value && store.openId != null && view.value !== 'continuous')

// ---- adjustable split: drag the divider (or use ←/→ on it); double-click resets ----
const SPLIT_DEFAULT = 0.4
const SPLIT_MIN_LIST = 300 // px
const SPLIT_MIN_PANE = 420 // px
const splitFrac = useLocalStorage('bloomscroll.splitListFraction', SPLIT_DEFAULT)
const resizing = ref(false)
function clampFrac(f: number): number {
  const w = root.value?.getBoundingClientRect().width ?? 1200
  const lo = Math.min(0.5, SPLIT_MIN_LIST / w)
  const hi = Math.max(lo, 1 - SPLIT_MIN_PANE / w)
  return Math.min(hi, Math.max(lo, Number.isFinite(f) ? f : SPLIT_DEFAULT))
}
const splitStyle = computed(() =>
  splitOpen.value ? { gridTemplateColumns: `${(clampFrac(splitFrac.value) * 100).toFixed(2)}% minmax(0, 1fr)` } : undefined,
)
function startResize(e: PointerEvent) {
  if (!root.value) return
  e.preventDefault()
  const rect = root.value.getBoundingClientRect()
  resizing.value = true
  const move = (ev: PointerEvent) => (splitFrac.value = clampFrac((ev.clientX - rect.left) / rect.width))
  const up = () => {
    resizing.value = false
    window.removeEventListener('pointermove', move)
    window.removeEventListener('pointerup', up)
    window.removeEventListener('pointercancel', up)
  }
  window.addEventListener('pointermove', move)
  window.addEventListener('pointerup', up)
  window.addEventListener('pointercancel', up)
}
function resizeKey(e: KeyboardEvent) {
  const step = e.shiftKey ? 0.1 : 0.02
  if (e.key === 'ArrowLeft') splitFrac.value = clampFrac(splitFrac.value - step)
  else if (e.key === 'ArrowRight') splitFrac.value = clampFrac(splitFrac.value + step)
  else if (e.key === 'Home') splitFrac.value = clampFrac(0)
  else if (e.key === 'End') splitFrac.value = clampFrac(1)
  else return
  e.preventDefault()
  e.stopPropagation()
}
const openItemPrev = computed(() => (store.openId != null ? store.neighbor(store.openId, -1) : null))
const openItemNext = computed(() => (store.openId != null ? store.neighbor(store.openId, 1) : null))
const selectedId = computed(() => store.selected?.id ?? null)
const tintOn = computed(() => session.appearance.tint_with_artwork)

const tint = computed(() => {
  if (scope.value === 'feed') return tintOn.value ? sub.value?.image_color ?? null : null
  if (scope.value === 'collection') return collection.value?.color ?? null
  return null
})

const title = computed(() => {
  switch (scope.value) {
    case 'all':
      return 'All articles'
    case 'today':
      return 'Today'
    case 'starred':
      return 'Starred'
    case 'collection':
      return collection.value?.name ?? 'Collection'
    case 'feed':
      return sub.value?.title ?? 'Feed'
    case 'tag':
      return `#${tagName.value}`
    case 'search':
      return searchQ.value ? `Search: ${searchQ.value}` : 'Search'
  }
  return ''
})

const scopeIcon = computed(() => {
  switch (scope.value) {
    case 'today':
      return Sun
    case 'starred':
      return Star
    case 'tag':
      return Hash
    case 'search':
      return Search
    case 'collection':
      return resolveIcon(collection.value?.icon) ?? Folder
    default:
      return Inbox
  }
})

const unreadCount = computed<number | null>(() => {
  switch (scope.value) {
    case 'all':
      return library.counts.unread
    case 'feed':
      return routeId.value != null ? library.unreadForSub(routeId.value) : null
    case 'collection':
      return routeId.value != null ? library.unreadForCollection(routeId.value) : null
    default:
      return null
  }
})

// ---- live "N new stories" pill --------------------------------------------------------------
// library.counts is replaced (new object) only when counts are refetched from the server; local
// optimistic bumps mutate it in place. So comparing old vs new objects isolates server-side arrivals.
function scopeUnreadIn(c: Counts): number | null {
  switch (scope.value) {
    case 'all':
      return c.unread
    case 'feed':
      return routeId.value != null ? c.subscriptions[String(routeId.value)] ?? 0 : null
    case 'collection':
      return routeId.value != null ? c.collections[String(routeId.value)] ?? 0 : null
    default:
      return null
  }
}
const newStories = ref(0)
watch(
  () => library.counts,
  (next, prev) => {
    if (!prev || next === prev) return
    const a = scopeUnreadIn(prev)
    const b = scopeUnreadIn(next)
    if (a != null && b != null && b > a) newStories.value += b - a
  },
)
watch(scopeKey, () => (newStories.value = 0))
async function showNewStories() {
  newStories.value = 0
  const t = root.value ? getScrollParent(root.value) : null
  if (t) setScrollTop(t, 0)
  await store.reload()
}

const subtitle = computed(() => {
  const n = unreadCount.value
  const fmt = (x: number) => x.toLocaleString()
  switch (scope.value) {
    case 'all': {
      const feeds = library.subscriptions.length
      return `${fmt(n ?? 0)} unread${feeds ? ` across ${feeds} feed${feeds === 1 ? '' : 's'}` : ''}`
    }
    case 'starred':
      return `${fmt(library.counts.starred)} saved article${library.counts.starred === 1 ? '' : 's'}`
    case 'collection': {
      const feeds = collection.value?.subscription_ids.length ?? 0
      return `${feeds} feed${feeds === 1 ? '' : 's'} · ${fmt(n ?? 0)} unread`
    }
    case 'feed':
      return `${fmt(n ?? 0)} unread${sub.value?.last_success_at ? ` · updated ${relativeLong(sub.value.last_success_at).toLowerCase()}` : ''}`
    default:
      if (store.total != null) return `${fmt(store.total)} article${store.total === 1 ? '' : 's'}`
      if (store.loaded && !store.loading) return `${store.items.length}${store.hasMore ? '+' : ''} article${store.items.length === 1 ? '' : 's'}`
      return ''
  }
})

const viewOptions = [
  { value: 'list' as ViewMode, label: 'List', icon: Rows3, title: 'List (1)' },
  { value: 'cards' as ViewMode, label: 'Cards', icon: LayoutGrid, title: 'Cards (2)' },
  { value: 'magazine' as ViewMode, label: 'Magazine', icon: Newspaper, title: 'Magazine (3)' },
  { value: 'continuous' as ViewMode, label: 'Continuous', icon: ScrollText, title: 'Continuous reading (4)' },
]
const stateOptions = [
  { value: 'unread' as ItemState, label: 'Unread', title: 'Unread only' },
  { value: 'all' as ItemState, label: 'All', title: 'All articles — read ones dimmed' },
  { value: 'starred' as ItemState, label: 'Starred', title: 'Starred only' },
]

// ---------------------------------------------------------------- actions
function setState(s: ItemState) {
  router.replace({ query: { ...route.query, state: s } })
}
function setOrder(o: 'newest' | 'oldest') {
  router.replace({ query: { ...route.query, order: o } })
}
async function setView(v: ViewMode) {
  if (v === view.value) return
  const query = { ...route.query }
  delete query.view
  if (scope.value === 'feed' && sub.value) {
    const s = sub.value
    const prefs = { ...s.prefs, view: v }
    library.upsertSub({ ...s, prefs })
    router.replace({ query })
    try {
      await library.updateSubscription(s.id, { prefs })
    } catch {
      // Roll back to what the feed had, unless something else changed it meanwhile.
      const now = library.subById.get(s.id)
      if (now && now.prefs?.view === v) library.upsertSub({ ...now, prefs: s.prefs })
      ui.toast('Couldn’t save the view for this feed', 'error')
    }
  } else {
    savedViews.value = { ...savedViews.value, [scopeKey.value]: v }
    router.replace({ query })
  }
}

const refreshing = ref(false)
async function refresh() {
  if (refreshing.value) return
  refreshing.value = true
  try {
    if (scope.value === 'feed' && routeId.value != null) {
      const s = await library.refreshSubscription(routeId.value)
      if (s.last_error) ui.toast(`Feed error: ${s.last_error}`, 'error')
    } else {
      library.refreshCounts().catch(() => {})
    }
  } catch (e) {
    ui.toast(`Refresh failed: ${e instanceof Error ? e.message : 'error'}`, 'error')
  }
  await store.reload()
  newStories.value = 0
  refreshing.value = false
}

const confirmOpen = ref(false)
function askMarkAll() {
  if (scope.value === 'all' || scope.value === 'collection') confirmOpen.value = true
  else store.markAllRead()
}
function doMarkAll() {
  confirmOpen.value = false
  store.markAllRead()
}

function scrollItemIntoView(id: number, block: ScrollLogicalPosition = 'nearest') {
  nextTick(() => {
    const el = root.value?.querySelector<HTMLElement>(`.tl-list [data-item-id="${id}"]`)
    el?.scrollIntoView({ block, behavior: 'auto' })
  })
}

function open(item: ItemSummary) {
  const i = store.indexOf(item.id)
  if (i >= 0) store.select(i)
  if (isDesktop.value) {
    store.openId = item.id
    scrollItemIntoView(item.id)
  } else {
    store.saveScroll(currentScrollTop())
    router.push(`/item/${item.id}`)
  }
}
function closePane() {
  const id = store.openId
  store.openId = null
  if (id != null) scrollItemIntoView(id)
}

// ---------------------------------------------------------------- continuous mode
function articleEls(): HTMLElement[] {
  return Array.from(root.value?.querySelectorAll<HTMLElement>('.tl-continuous .ca') ?? [])
}
function trackCurrentArticle() {
  const els = articleEls()
  if (!els.length) return
  const line = readLine.value + 8
  // binary search: first article whose bottom is below the reading line
  let lo = 0
  let hi = els.length - 1
  let ans = els.length - 1
  while (lo <= hi) {
    const mid = (lo + hi) >> 1
    if (els[mid].getBoundingClientRect().bottom > line) {
      ans = mid
      hi = mid - 1
    } else lo = mid + 1
  }
  const id = Number(els[ans].dataset.itemId)
  const idx = store.indexOf(id)
  if (idx >= 0 && idx !== store.selectedIndex) store.selectedIndex = idx
}
function scrollToArticle(index: number) {
  const it = store.ordered[index]
  if (!it) return
  store.select(index)
  const el = root.value?.querySelector<HTMLElement>(`.tl-continuous [data-item-id="${it.id}"]`)
  el?.scrollIntoView({ block: 'start', behavior: prefersReducedMotion() ? 'auto' : 'auto' })
  if (store.ordered.length - index <= 3) store.loadMore()
}
function onContinuousRead(item: ItemSummary) {
  if (session.reading.mark_read_on_scroll) store.markRead(item, true)
}

// ---------------------------------------------------------------- keyboard
function move(dir: 1 | -1) {
  const list = store.ordered
  if (!list.length) return
  if (view.value === 'continuous') {
    trackCurrentArticle()
    const cur = Math.max(0, store.selectedIndex)
    const el = articleEls()[cur]
    const top = el ? el.getBoundingClientRect().top : 0
    const line = readLine.value
    let target = cur + dir
    // like Google Reader: j from above an article goes to its top; k from mid-article goes back to its top
    if (dir > 0 && top > line + 2) target = cur
    if (dir < 0 && top < line - 2) target = cur
    scrollToArticle(Math.max(0, Math.min(list.length - 1, target)))
    return
  }
  const base = store.openId != null ? store.indexOf(store.openId) : store.selectedIndex
  const next = base < 0 ? 0 : Math.max(0, Math.min(list.length - 1, base + dir))
  store.select(next)
  const it = list[next]
  if (!it) return
  if (splitOpen.value) store.openId = it.id
  scrollItemIntoView(it.id)
  if (list.length - next <= 5) store.loadMore()
}
const focusItem = computed(() => (store.openId != null ? store.findItem(store.openId) : store.selected))

useKeyboard({
  next: () => move(1),
  prev: () => move(-1),
  open: () => {
    if (view.value === 'continuous') return
    const it = store.selected ?? store.ordered[0]
    if (it) open(it)
  },
  openOriginal: () => focusItem.value && openOriginal(focusItem.value, true),
  star: () => focusItem.value && store.toggleStar(focusItem.value),
  toggleRead: () => focusItem.value && store.toggleRead(focusItem.value),
  markAllRead: askMarkAll,
  refresh,
  view: (n) => setView(VIEWS[n - 1]),
  search: () => {
    if (scope.value === 'search' && searchInput.value) searchInput.value.focus()
    else requestSearchFocus()
  },
  close: () => {
    if (splitOpen.value) {
      closePane()
      return true
    }
    return false
  },
})

// close the pane when leaving desktop or switching to continuous
watch([isDesktop, view], () => {
  if (!splitOpen.value && store.openId != null && (view.value === 'continuous' || !isDesktop.value)) store.openId = null
})

// ---------------------------------------------------------------- search box
const searchText = ref(searchQ.value)
watch(searchQ, (q) => {
  if (q !== searchText.value.trim()) searchText.value = q
})
const pushSearch = useDebounceFn((q: string) => {
  router.replace({ query: { ...route.query, q: q.trim() || undefined } })
}, 300)
watch(searchText, (q) => {
  if (scope.value === 'search') pushSearch(q)
})

// ---------------------------------------------------------------- menus
const moreItems = computed<MenuEntry[]>(() => {
  const entries: MenuEntry[] = [
    { heading: 'Sort' },
    { label: 'Newest first', icon: ArrowDownWideNarrow, checked: order.value === 'newest', onSelect: () => setOrder('newest') },
    { label: 'Oldest first', icon: ArrowUpNarrowWide, checked: order.value === 'oldest', onSelect: () => setOrder('oldest') },
    { heading: 'Group by' },
    { label: 'Date', icon: Calendar, checked: groupSetting.value === 'date', onSelect: () => setGroupBy('date') },
    {
      label: 'Feed',
      icon: Rss,
      checked: groupSetting.value === 'feed',
      description: scope.value === 'feed' ? 'Shown by date inside a single feed' : undefined,
      onSelect: () => setGroupBy('feed'),
    },
    { label: 'None', icon: List, checked: groupSetting.value === 'none', onSelect: () => setGroupBy('none') },
    { divider: true },
    { label: 'Refresh', icon: RefreshCw, shortcut: 'R', onSelect: refresh },
    { label: 'Mark all as read', icon: CheckCheck, shortcut: '⇧A', onSelect: askMarkAll },
  ]
  if (scope.value === 'feed' && sub.value) {
    entries.push({ divider: true })
    if (sub.value.site_url)
      entries.push({ label: 'Open website', icon: ExternalLink, onSelect: () => window.open(sub.value!.site_url!, '_blank', 'noopener') })
    entries.push({ label: 'Manage feed', icon: Settings2, to: { path: '/manage', query: { tab: 'feeds' } } })
  }
  if (scope.value === 'collection') {
    entries.push({ divider: true }, { label: 'Manage collections', icon: Settings2, to: { path: '/manage', query: { tab: 'collections' } } })
  }
  return entries
})

const emptyKind = computed(() => {
  if (store.searchIsEmpty) return 'search-prompt'
  if (library.loaded && library.subscriptions.length === 0) return 'no-feeds'
  if (scope.value === 'search') return 'no-results'
  if (scope.value === 'starred' || stateFilter.value === 'starred') return 'no-starred'
  if (stateFilter.value === 'unread') return 'caught-up'
  return 'empty'
})
</script>

<template>
  <div
    ref="root"
    class="tl"
    :class="[`v-${view}`, { split: splitOpen, tinted: !!tint, resizing }]"
    :style="{ '--tint': tint || undefined, '--tl-header-h': barH + 'px', ...splitStyle }"
  >
    <div class="tl-list">
      <Transition name="newpill">
        <button v-if="newStories > 0" type="button" class="new-pill" @click="showNewStories">
          <ArrowUp :size="15" :stroke-width="2.5" />
          {{ newStories }} new {{ newStories === 1 ? 'story' : 'stories' }}
        </button>
      </Transition>
      <!-- ============ hero ============ -->
      <section ref="hero" class="hero" :class="`hero-${scope}`">
        <div class="hero-wash" aria-hidden="true" />
        <div class="hero-inner">
          <template v-if="scope === 'feed'">
            <FeedArt class="hero-art" :src="sub?.image_url" :title="sub?.title || 'Feed'" :color="sub?.image_color" :size="88" rounded="lg" />
            <div class="hero-text">
              <span class="eyebrow">{{ sub?.kind === 'podcast' ? 'Podcast' : 'Feed' }}</span>
              <h1 class="hero-title">{{ title }}</h1>
              <p v-if="sub?.description" class="hero-desc">{{ sub.description }}</p>
              <div class="hero-meta">
                <span class="tabular">{{ subtitle }}</span>
                <a v-if="sub?.site_url" :href="sub.site_url" target="_blank" rel="noopener noreferrer" class="hero-link">
                  {{ hostname(sub.site_url) }}<ExternalLink :size="12" />
                </a>
                <span v-if="sub?.last_error" class="hero-err" :title="sub.last_error"><AlertTriangle :size="13" />Feed error</span>
              </div>
            </div>
          </template>
          <template v-else>
            <span class="hero-icon" :style="collection?.color ? { '--ic': collection.color } : undefined">
              <component :is="scopeIcon" :size="26" />
            </span>
            <div class="hero-text">
              <span class="eyebrow">{{ scope === 'all' || scope === 'today' ? fullDate(new Date().toISOString()) : scope === 'collection' ? 'Collection' : scope === 'tag' ? 'Tag' : scope === 'starred' ? 'Saved for later' : 'Search' }}</span>
              <h1 v-if="scope !== 'search'" class="hero-title">{{ title }}</h1>
              <form v-else class="hero-search" role="search" @submit.prevent="pushSearch(searchText)">
                <Search :size="20" class="hs-ico" />
                <input
                  ref="searchInput"
                  v-model="searchText"
                  type="search"
                  class="hs-input"
                  placeholder="Search articles…"
                  aria-label="Search articles"
                  enterkeyhint="search"
                />
                <button v-if="searchText" type="button" class="icon-btn hs-clear" aria-label="Clear search" @click="searchText = ''"><X :size="18" /></button>
              </form>
              <p v-if="collection?.description" class="hero-desc">{{ collection.description }}</p>
              <div v-if="subtitle && !store.searchIsEmpty" class="hero-meta"><span class="tabular">{{ subtitle }}</span></div>
            </div>
          </template>
        </div>
      </section>

      <!-- ============ sticky toolbar ============ -->
      <div ref="bar" class="bar frosted">
        <div class="bar-title" :class="{ show: !heroVisible }" aria-hidden="true">
          <FeedArt v-if="scope === 'feed'" :src="sub?.image_url" :title="sub?.title || 'Feed'" :color="sub?.image_color" :size="24" rounded="sm" />
          <component :is="scopeIcon" v-else :size="17" class="bt-ico" />
          <span class="bt-text">{{ title }}</span>
          <span v-if="unreadCount" class="bt-count tabular">{{ unreadCount.toLocaleString() }}</span>
        </div>
        <SegmentedControl
          v-if="scope !== 'starred'"
          class="bar-state"
          :model-value="stateFilter"
          :options="stateOptions"
          size="sm"
          aria-label="Filter"
          @update:model-value="setState"
        />
        <span class="bar-grow" />
        <SegmentedControl
          class="bar-view"
          :model-value="view"
          :options="viewOptions"
          size="sm"
          icon-only
          aria-label="View mode"
          @update:model-value="setView"
        />
        <button
          class="icon-btn bar-wide"
          :aria-label="order === 'newest' ? 'Newest first — switch to oldest first' : 'Oldest first — switch to newest first'"
          :title="order === 'newest' ? 'Newest first' : 'Oldest first'"
          @click="setOrder(order === 'newest' ? 'oldest' : 'newest')"
        >
          <ArrowDownWideNarrow v-if="order === 'newest'" :size="18" /><ArrowUpNarrowWide v-else :size="18" />
        </button>
        <button class="icon-btn bar-wide" :aria-label="'Refresh'" title="Refresh (r)" :disabled="refreshing" @click="refresh">
          <RefreshCw :size="18" :class="{ spin: refreshing }" />
        </button>
        <button class="icon-btn bar-wide" aria-label="Mark all as read" title="Mark all as read (⇧A)" @click="askMarkAll">
          <CheckCheck :size="18" />
        </button>
        <Teleport defer to="#topbar-actions" :disabled="!isMobile || !hasTopbarSlot">
          <button v-if="isMobile" class="icon-btn" aria-label="Mark all as read" @click="askMarkAll"><CheckCheck :size="20" /></button>
        </Teleport>
        <DropdownMenu :items="moreItems" align="end" label="Timeline options">
          <template #trigger="{ toggle, attrs }">
            <button class="icon-btn" v-bind="attrs" aria-label="More options" @click="toggle"><MoreHorizontal :size="19" /></button>
          </template>
        </DropdownMenu>
      </div>

      <!-- ============ content ============ -->
      <div class="content">
        <EmptyState v-if="store.error && !store.items.length" :icon="CloudOff" title="Couldn’t load articles" :message="store.error">
          <button class="btn btn-primary" @click="store.reload()"><RefreshCw :size="16" />Try again</button>
        </EmptyState>

        <ItemSkeletons v-else-if="store.loading && !store.items.length" :view="view" />

        <template v-else-if="!store.items.length && store.loaded">
          <EmptyState v-if="emptyKind === 'search-prompt'" :icon="Search" title="Search your library" message="Find articles by title, author or summary across every feed you follow." />
          <EmptyState v-else-if="emptyKind === 'no-feeds'" :icon="Rss" title="Your reading list is empty" message="Subscribe to a site, blog or podcast and new stories will bloom here.">
            <button class="btn btn-primary" @click="ui.openAddFeed()">Add a feed</button>
          </EmptyState>
          <EmptyState
            v-else-if="emptyKind === 'no-results'"
            :icon="Search"
            :title="`No results for “${searchQ}”`"
            :message="stateFilter !== 'all' ? 'Try a different word, or search all items instead of just unread ones.' : 'Nothing in your library matches that. Try a different word or a shorter phrase.'"
          >
            <button v-if="stateFilter !== 'all'" class="btn" @click="setState('all')">Search all items</button>
          </EmptyState>
          <EmptyState v-else-if="emptyKind === 'no-starred'" :icon="Star" title="Nothing starred yet" message="Tap the star on any article you want to keep — it’ll wait for you here.">
            <RouterLink v-if="scope === 'starred'" class="btn" to="/">Browse your feeds</RouterLink>
            <button v-else class="btn" @click="setState('all')">Show all articles</button>
          </EmptyState>
          <EmptyState v-else-if="emptyKind === 'caught-up'" :icon="PartyPopper" title="You’re all caught up" message="No unread articles here. Enjoy the quiet, or browse what you’ve already read.">
            <button class="btn" @click="setState('all')">Show all articles</button>
            <button class="btn btn-ghost" :disabled="refreshing" @click="refresh"><RefreshCw :size="16" :class="{ spin: refreshing }" />Refresh</button>
          </EmptyState>
          <EmptyState v-else :icon="Inbox" title="Nothing here yet" message="New articles will appear as soon as the feed is fetched.">
            <button class="btn" :disabled="refreshing" @click="refresh"><RefreshCw :size="16" :class="{ spin: refreshing }" />Refresh</button>
          </EmptyState>
        </template>

        <div v-else class="feed-wrap">
          <!-- list -->
          <div v-if="view === 'list'" class="tl-rows">
            <section v-for="g in groups" :key="g.key" class="tl-day" :class="`g-${g.kind}`">
              <DayDivider v-if="g.kind === 'date'" :label="g.label" sticky />
              <GroupHeader v-else-if="g.feed" :feed="g.feed" :unread="groupUnread(g)" :total="g.items.length" sticky @mark-read="markGroup(g)" />
              <ItemRow
                v-for="{ item, index } in g.items"
                :key="item.id"
                :item="item"
                :selected="index === store.selectedIndex"
                :active="item.id === store.openId"
                :show-feed="scope !== 'feed' && g.kind !== 'feed'"
                @open="open"
              />
            </section>
          </div>

          <!-- cards -->
          <div v-else-if="view === 'cards'" class="tl-cards">
            <section v-for="g in groups" :key="g.key" class="tl-day" :class="`g-${g.kind}`">
              <DayDivider v-if="g.kind === 'date'" :label="g.label" sticky />
              <GroupHeader v-else-if="g.feed" :feed="g.feed" :unread="groupUnread(g)" :total="g.items.length" sticky @mark-read="markGroup(g)" />
              <div class="grid">
                <ItemCard
                  v-for="{ item, index } in g.items"
                  :key="item.id"
                  :item="item"
                  :selected="index === store.selectedIndex"
                  :active="item.id === store.openId"
                  @open="open"
                />
              </div>
            </section>
          </div>

          <!-- magazine -->
          <div v-else-if="view === 'magazine'" class="tl-mags">
            <section v-for="g in groups" :key="g.key" class="tl-day" :class="`g-${g.kind}`">
              <DayDivider v-if="g.kind === 'date'" :label="g.label" sticky />
              <GroupHeader v-else-if="g.feed" :feed="g.feed" :unread="groupUnread(g)" :total="g.items.length" sticky @mark-read="markGroup(g)" />
              <MagazineLayout class="tl-mag" :items="g.items.map((e) => e.item)" :selected-id="selectedId" :active-id="store.openId" @open="open" />
            </section>
          </div>

          <!-- continuous -->
          <div v-else class="tl-continuous">
            <section v-for="g in groups" :key="g.key" class="tl-day" :class="`g-${g.kind}`">
              <!-- not sticky here: articles land exactly under the toolbar on j/k -->
              <DayDivider v-if="g.kind === 'date'" :label="g.label" />
              <GroupHeader v-else-if="g.feed" :feed="g.feed" :unread="groupUnread(g)" :total="g.items.length" @mark-read="markGroup(g)" />
              <ContinuousArticle
                v-for="{ item, index } in g.items"
                :key="item.id"
                :item="item"
                :current="index === store.selectedIndex"
                :read-line="readLine"
                :auto-read="session.reading.mark_read_on_scroll"
                @read="onContinuousRead"
                @focus="store.select(index)"
              />
            </section>
          </div>

          <div ref="sentinel" class="sentinel" aria-hidden="true" />

          <div class="tl-end">
            <div v-if="store.loadingMore" class="loading-more"><Spinner :size="18" /><span>Loading more…</span></div>
            <div v-else-if="!store.hasMore" class="the-end">
              <span class="end-mark" aria-hidden="true"><CheckCheck :size="18" /></span>
              <p class="end-title">{{ store.unreadLoaded ? 'That’s everything for now' : 'You’re all caught up' }}</p>
              <button v-if="store.unreadLoaded" class="btn btn-sm" @click="askMarkAll"><CheckCheck :size="14" />Mark all as read</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ split-pane reader (desktop) ============ -->
    <Transition name="pane">
      <aside v-if="splitOpen && store.openId != null" class="pane" aria-label="Article">
        <div
          class="pane-resizer"
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize reading pane"
          :aria-valuenow="Math.round(clampFrac(splitFrac) * 100)"
          aria-valuemin="0"
          aria-valuemax="100"
          tabindex="0"
          title="Drag to resize · double-click to reset"
          @pointerdown="startResize"
          @dblclick="splitFrac = SPLIT_DEFAULT"
          @keydown="resizeKey"
        />
        <ArticleReader
          embedded
          :item-id="store.openId"
          :prev-item="openItemPrev"
          :next-item="openItemNext"
          @prev="move(-1)"
          @next="move(1)"
          @close="closePane"
        />
      </aside>
    </Transition>

    <BaseModal :open="confirmOpen" title="Mark all as read?" size="sm" @close="confirmOpen = false">
      <p class="confirm-text">
        Every unread article in <strong>{{ title }}</strong>
        <template v-if="unreadCount"> ({{ unreadCount.toLocaleString() }})</template>
        will be marked as read.
      </p>
      <template #footer>
        <button class="btn btn-ghost" @click="confirmOpen = false">Cancel</button>
        <button class="btn btn-primary" @click="doMarkAll"><CheckCheck :size="16" />Mark all read</button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.new-pill {
  position: fixed; z-index: 30; left: calc(var(--app-left-offset, 0px) + (100vw - var(--app-left-offset, 0px)) / 2);
  top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 56px) + var(--space-3));
  transform: translateX(-50%);
  display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 var(--space-4);
  border: none; border-radius: 999px; cursor: pointer;
  background: var(--accent); color: var(--accent-contrast);
  font-size: var(--fs-sm); font-weight: 650; box-shadow: var(--shadow-lg);
}
.new-pill:hover { background: color-mix(in oklab, var(--accent) 88%, black); }
.newpill-enter-active, .newpill-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease-spring); }
.newpill-enter-from, .newpill-leave-to { opacity: 0; transform: translate(-50%, -10px); }
.tl { display: grid; grid-template-columns: minmax(0, 1fr); min-height: 100%; }
.tl.split { grid-template-columns: minmax(340px, 40%) minmax(0, 1fr); }
@media (min-width: 1440px) { .tl.split { grid-template-columns: minmax(380px, 36%) minmax(0, 1fr); } }
.tl-list { container-type: inline-size; min-width: 0; position: relative; }

/* ---------------- hero ---------------- */
.hero { position: relative; overflow: hidden; }
.hero-wash {
  position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(80% 140% at 0% 0%, color-mix(in oklab, var(--tint, var(--accent)) 18%, transparent), transparent 70%),
    linear-gradient(to bottom, transparent 40%, var(--bg));
  opacity: 0.55;
}
.tinted .hero-wash {
  opacity: 1;
  background:
    radial-gradient(90% 160% at 0% 0%, color-mix(in oklab, var(--tint) 34%, transparent), transparent 72%),
    radial-gradient(60% 120% at 100% 0%, color-mix(in oklab, var(--tint) 14%, transparent), transparent 70%);
}
.hero-inner {
  position: relative; display: flex; align-items: flex-start; gap: var(--space-4);
  padding: var(--space-6) var(--space-5) var(--space-4);
  max-width: 1200px;
}
.hero-feed .hero-inner { padding-top: var(--space-7); }
.hero-art { box-shadow: var(--shadow-md); }
.hero-icon {
  --ic: var(--accent);
  display: grid; place-items: center; flex: none; width: 52px; height: 52px; border-radius: var(--radius-lg);
  background: color-mix(in oklab, var(--ic) 16%, var(--surface)); color: var(--ic);
  box-shadow: inset 0 0 0 1px color-mix(in oklab, var(--ic) 22%, transparent);
}
.hero-text { display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1; }
.hero-title {
  margin: 0; font-family: var(--font-reading); font-weight: 650; letter-spacing: -0.022em; line-height: 1.08;
  font-size: clamp(1.75rem, 1.2rem + 2.4cqi, 2.6rem); color: var(--text);
  overflow-wrap: anywhere;
}
.hero-desc {
  margin: 2px 0 0; max-width: 64ch; color: var(--text-2); font-size: var(--fs-md); line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.hero-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-top: 4px; font-size: var(--fs-sm); color: var(--text-3); }
.hero-link { display: inline-flex; align-items: center; gap: 4px; color: var(--text-2); font-weight: 550; }
.hero-err { display: inline-flex; align-items: center; gap: 4px; color: var(--danger); font-weight: 600; }
.tabular { font-variant-numeric: tabular-nums; }
.hero-search { position: relative; display: flex; align-items: center; margin-top: 4px; max-width: 640px; }
.hs-ico { position: absolute; left: 16px; color: var(--text-3); pointer-events: none; }
.hs-input {
  width: 100%; height: 52px; padding: 0 48px 0 48px; border-radius: 999px;
  border: 1px solid var(--border-strong); background: var(--surface); color: var(--text);
  font-family: var(--font-reading); font-size: var(--fs-xl); box-shadow: var(--shadow-sm);
  -webkit-appearance: none; appearance: none;
}
.hs-input::-webkit-search-cancel-button { -webkit-appearance: none; }
.hs-input:focus { outline: none; border-color: var(--accent); box-shadow: var(--focus-ring), var(--shadow-sm); }
.hs-clear { position: absolute; right: 6px; }

/* ---------------- toolbar ---------------- */
.bar {
  position: sticky; top: var(--app-top-offset, 0px); z-index: 6;
  display: flex; align-items: center; gap: var(--space-2);
  min-height: 56px; padding: 8px var(--space-3) 8px var(--space-4);
  border-bottom: 1px solid var(--border);
}
.bar-title {
  display: flex; align-items: center; gap: 8px; min-width: 0; max-width: 0; overflow: hidden;
  opacity: 0; transition: opacity var(--dur) var(--ease), max-width var(--dur-slow) var(--ease);
}
.bar-title.show { opacity: 1; max-width: 340px; }
.bt-ico { color: var(--text-2); flex: none; }
.bt-text { font-weight: 650; font-size: var(--fs-md); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--text); }
.bt-count {
  flex: none; height: 20px; min-width: 20px; padding: 0 7px; display: inline-grid; place-items: center; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent); font-size: 11px; font-weight: 700;
}
.bar-grow { flex: 1; }
.bar .icon-btn:disabled { opacity: 0.6; cursor: progress; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@container (max-width: 560px) {
  .bar { padding-left: var(--space-3); gap: 4px; }
  .bar-wide { display: none; }
  .bar-title { display: none; }
}
/* very narrow / large text: tighten the two segmented controls so "Starred" isn't clipped */
@container (max-width: 400px) {
  .bar { padding-right: var(--space-2); gap: 2px; }
  .bar-state :deep(.seg) { padding: 0 7px; }
  .bar-view :deep(.seg) { width: 27px; }
}

/* ---------------- content ---------------- */
.content { min-height: 50vh; }
.feed-wrap { position: relative; }
.sentinel { position: absolute; left: 0; right: 0; bottom: 0; height: min(220vh, 100%); pointer-events: none; z-index: -1; }
.tl-list :deep([data-item-id]) {
  scroll-margin-top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 56px) + 44px);
  scroll-margin-bottom: calc(var(--app-bottom-offset, 0px) + 16px);
}
.tl-list :deep(.ca[data-item-id]) { scroll-margin-top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 56px) - 1px); }

.tl-rows { padding-bottom: var(--space-4); }
.tl-rows .tl-day + .tl-day { margin-top: var(--space-2); }

.tl-cards { padding: 0 var(--space-4) var(--space-4); }
.tl-cards :deep(.day) { padding-left: 0; padding-right: 0; }
.grid {
  display: grid; gap: var(--space-4);
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr));
  padding: var(--space-1) 0 var(--space-5);
}
@container (min-width: 1100px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@container (min-width: 1500px) { .grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }

.tl-mag { max-width: 1240px; }
.tl-mags .tl-day + .tl-day { margin-top: var(--space-4); }
.tl-mags :deep(.day), .tl-mags :deep(.gh) { max-width: 1240px; }
.tl-cards :deep(.gh) { padding-left: 0; padding-right: 0; }
.tl-continuous :deep(.gh) { max-width: calc(var(--reading-width) + 2 * var(--space-6)); margin: 0 auto; padding-left: var(--space-5); padding-right: var(--space-5); }
.tl-rows .g-feed + .g-feed, .tl-cards .g-feed + .g-feed { margin-top: var(--space-3); }
.g-none { padding-top: var(--space-2); }

.tl-continuous { padding-bottom: var(--space-4); }
.tl-continuous :deep(.day) { max-width: calc(var(--reading-width) + 2 * var(--space-6)); margin: 0 auto; padding-left: var(--space-5); padding-right: var(--space-5); }

/* ---------------- end of list ---------------- */
.tl-end { padding: var(--space-5) var(--space-4) var(--space-8); display: grid; place-items: center; }
.loading-more { display: inline-flex; align-items: center; gap: 10px; color: var(--text-3); font-size: var(--fs-sm); }
.the-end { display: flex; flex-direction: column; align-items: center; gap: var(--space-2); text-align: center; color: var(--text-3); }
.end-mark { display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; background: var(--surface-2); border: 1px solid var(--border); color: var(--success); }
.end-title { margin: 0; font-family: var(--font-reading); font-size: var(--fs-lg); color: var(--text-2); font-style: italic; }

/* ---------------- split pane ---------------- */
.split .tl-list { border-right: 1px solid var(--border); }
.pane {
  position: sticky; top: var(--app-top-offset, 0px);
  height: calc(100dvh - var(--app-top-offset, 0px) - var(--app-bottom-offset, 0px));
  min-width: 0; background: var(--surface);
  box-shadow: -12px 0 32px -24px rgba(0, 0, 0, 0.25);
}
.pane-resizer {
  position: absolute; z-index: 5; top: 0; bottom: 0; left: -5px; width: 10px;
  cursor: col-resize; touch-action: none; outline: none;
}
.pane-resizer::after {
  content: ''; position: absolute; top: 0; bottom: 0; left: 4px; width: 2px;
  background: transparent; transition: background var(--dur-fast) var(--ease);
}
.pane-resizer:hover::after, .pane-resizer:focus-visible::after, .resizing .pane-resizer::after { background: var(--accent); }
.tl.resizing { cursor: col-resize; user-select: none; }
.tl.resizing .pane { pointer-events: none; }
.pane-enter-active, .pane-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.pane-enter-from, .pane-leave-to { opacity: 0; transform: translateX(24px); }

.confirm-text { margin: 0; color: var(--text-2); line-height: 1.55; }

@media (max-width: 767px) {
  .hero-inner { padding: var(--space-5) var(--space-4) var(--space-3); gap: var(--space-3); }
  .hero-icon { width: 44px; height: 44px; }
  .hero-feed .hero-inner { padding-top: var(--space-5); }
  .hero-art { width: 64px !important; height: 64px !important; }
  .hs-input { height: 48px; font-size: var(--fs-lg); }
}
</style>
