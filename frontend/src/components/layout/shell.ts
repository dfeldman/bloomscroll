// Shared shell state & helpers. OWNED BY FE-SHELL.
//
//   usePageTitle(() => feed.value?.title)   — from any view: override the mobile top-bar title and
//                                             document.title while the view is mounted (null = route default).
//   requestSearchFocus()                     — focus the global search field (sidebar on desktop, top bar on mobile).
//   currentTitle                             — computed title for the current route (used by the shell).
import { computed, getCurrentInstance, onBeforeUnmount, ref, toValue, watchEffect, type MaybeRefOrGetter } from 'vue'
import { useRoute } from 'vue-router'
import { useLocalStorage } from '@vueuse/core'
import { useLibraryStore } from '@/stores/library'

const titleOverride = ref<string | null>(null)
let overrideOwner = 0
let ownerSeq = 0

export function usePageTitle(title: MaybeRefOrGetter<string | null | undefined>) {
  const me = ++ownerSeq
  const stop = watchEffect(() => {
    const t = toValue(title)
    overrideOwner = me
    titleOverride.value = t || null
  })
  if (getCurrentInstance()) {
    onBeforeUnmount(() => {
      stop()
      if (overrideOwner === me) titleOverride.value = null
    })
  }
}

/** Default titles for each route, falling back to library lookups. */
export function useRouteTitle() {
  const route = useRoute()
  const library = useLibraryStore()
  return computed<string>(() => {
    if (titleOverride.value) return titleOverride.value
    const id = Number(route.params.id)
    switch (route.name) {
      case 'all': return 'All articles'
      case 'today': return 'Today'
      case 'starred': return 'Starred'
      case 'collection': return library.collectionById.get(id)?.name ?? 'Collection'
      case 'feed': return library.subById.get(id)?.title ?? 'Feed'
      case 'podcast': return library.subById.get(id)?.title ?? 'Podcast'
      case 'tag': return `#${String(route.params.tag ?? '')}`
      case 'search': return route.query.q ? `“${String(route.query.q)}”` : 'Search'
      case 'item': return ''
      case 'podcasts': return 'Podcasts'
      case 'manage': return 'Library'
      case 'settings': return 'Settings'
      case 'notfound': return 'Not found'
      default: return 'BloomScroll'
    }
  })
}

export const searchFocusTick = ref(0)
export function requestSearchFocus() {
  searchFocusTick.value++
}

/** Persisted sidebar disclosure state. */
export const expandedCollections = useLocalStorage<number[]>('bloomscroll.sidebar.expanded', [])
export const sectionsOpen = useLocalStorage<{ collections: boolean; feeds: boolean }>(
  'bloomscroll.sidebar.sections',
  { collections: true, feeds: true },
  { mergeDefaults: true },
)
export const sidebarCollapsedPref = useLocalStorage<boolean>('bloomscroll.sidebar.collapsed', false)

export function toggleCollection(id: number) {
  const s = new Set(expandedCollections.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  expandedCollections.value = [...s]
}
