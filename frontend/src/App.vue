<script setup lang="ts">
/**
 * App shell. OWNED BY FE-SHELL.
 *
 * Layout
 *   ≥1024px  persistent sidebar (collapsible to an icon rail with `[` or the panel button; persisted)
 *   768–1023 icon rail; the full sidebar opens as an overlay drawer
 *   <768px   frosted top app bar + bottom tab bar; full sidebar in a swipeable drawer
 *   The DOCUMENT scrolls (window), not an inner container — use window scroll / IntersectionObserver.
 *
 * ── For views ──────────────────────────────────────────────────────────────────────────────────
 * • Mobile top-bar actions: teleport buttons into the top bar's action slot. Use `defer` (the target
 *   is rendered in the same pass as your view) and disable it on tablet/desktop so the content renders
 *   inline in your own header instead:
 *
 *     // in your script setup:  const { isMobile } = useBreakpoints()
 *     <Teleport defer to="#topbar-actions" :disabled="!isMobile">
 *       <IconButton :icon="CheckCheck" label="Mark all read" @click="markAll" />
 *     </Teleport>
 *
 * • Mobile top-bar title defaults to the route (collection/feed name, "Starred", …). Override with
 *     import { usePageTitle } from '@/components/layout/shell';  usePageTitle(() => item.value?.feed_title)
 *   (also sets document.title).
 * • Sticky headers: `position: sticky; top: var(--app-top-offset)` (accounts for the mobile top bar).
 * • Bottom chrome (tab bar + mini player) is already reserved as padding on <main>. For your own fixed
 *   elements use `bottom: var(--app-bottom-offset)`; see styles/base.css for all --app-* variables.
 * • Views are keyed by route PATH: changing params (/feed/1 → /feed/2) remounts the view; changing only
 *   the query (?view=cards) does not.
 * • Global keys handled here (only if no view handled them first via preventDefault):
 *     ?  shortcuts overlay · /  focus search · [  toggle sidebar
 */
import { computed, onBeforeUnmount, onMounted, ref, watch, watchEffect } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import { usePlayerStore } from '@/stores/player'
import { useBreakpoints } from '@/composables/useBreakpoints'
import AppSidebar from '@/components/layout/AppSidebar.vue'
import SidebarRail from '@/components/layout/SidebarRail.vue'
import MobileTopBar from '@/components/layout/MobileTopBar.vue'
import MobileTabBar from '@/components/layout/MobileTabBar.vue'
import MobileDrawer from '@/components/layout/MobileDrawer.vue'
import BootSplash from '@/components/layout/BootSplash.vue'
import BootError from '@/components/layout/BootError.vue'
import { makeSwapEnter, swapLeave } from '@/composables/safeTransition'
import ShortcutsOverlay from '@/components/layout/ShortcutsOverlay.vue'
import { requestSearchFocus, sidebarCollapsedPref, useRouteTitle } from '@/components/layout/shell'
import ToastHost from '@/components/ui/ToastHost.vue'
import MiniPlayer from '@/components/player/MiniPlayer.vue'
import FullPlayer from '@/components/player/FullPlayer.vue'
import AddFeedDialog from '@/components/feeds/AddFeedDialog.vue'

const session = useSessionStore()
const library = useLibraryStore()
const ui = useUiStore()
const player = usePlayerStore()
const route = useRoute()
const router = useRouter()
const { isMobile, isTablet, isDesktop } = useBreakpoints()

// ---------------------------------------------------------------- boot
type BootState = 'loading' | 'ready' | 'error'
const boot = ref<BootState>('loading')
const bootError = ref<unknown>(null)
const retrying = ref(false)
// Background / hidden tabs pause requestAnimationFrame, which stalls CSS-class transitions (Vue waits
// for frames + transitionend) and left the splash up indefinitely. The boot cross-fade is therefore
// driven by JS hooks: the Web Animations API for the visual, and a plain timer to complete it.
const bootAnimate = ref(true)
const BOOT_FADE = 280
function bootFade(el: Element, done: () => void, from: number, to: number) {
  const reduce = document.documentElement.hasAttribute('data-reduce-motion') || matchMedia('(prefers-reduced-motion: reduce)').matches
  if (!bootAnimate.value || reduce || document.hidden) return done()
  const anim = (el as HTMLElement).animate?.([{ opacity: from }, { opacity: to }], { duration: BOOT_FADE, easing: 'ease', fill: 'forwards' })
  // Cancel (drop the animation's effect) when the timer fires, so a stalled animation timeline can
  // never leave the shell stuck at opacity 0.
  setTimeout(() => {
    anim?.cancel()
    done()
  }, BOOT_FADE + 20)
}
const onBootEnter = (el: Element, done: () => void) => bootFade(el, done, 0, 1)
const onBootLeave = (el: Element, done: () => void) => bootFade(el, done, 1, 0)
// Route swaps: frame-independent fade (see composables/safeTransition) so a page can never be left at
// opacity 0 in a background tab; the outgoing page is removed at once.
const routeEnter = makeSwapEnter(200, 0)

async function load() {
  try {
    await session.load()
    await library.load()
    bootAnimate.value = !document.hidden
    boot.value = 'ready'
    bootError.value = null
    setTimeout(() => {
      try { sessionStorage.removeItem('bs:chunk-reload') } catch { /* ignore */ }
    }, 5000)
  } catch (e) {
    console.error('BloomScroll failed to boot', e)
    bootError.value = e
    boot.value = 'error'
  }
}
async function retry() {
  retrying.value = true
  await load()
  retrying.value = false
}

// ---------------------------------------------------------------- unread count polling
let pollTimer: ReturnType<typeof setInterval> | undefined
let lastRefresh = 0
async function refreshCounts(force = false) {
  if (boot.value !== 'ready') return
  if (!force && Date.now() - lastRefresh < 15_000) return
  lastRefresh = Date.now()
  try {
    await library.refreshCounts()
  } catch {
    /* transient — next poll will retry */
  }
}
function onFocus() {
  refreshCounts()
}
function onVisibility() {
  if (document.visibilityState === 'visible') refreshCounts()
}

// ---------------------------------------------------------------- sidebar state
ui.sidebarCollapsed = sidebarCollapsedPref.value
watch(
  () => ui.sidebarCollapsed,
  (v) => (sidebarCollapsedPref.value = v),
)
const showFullSidebar = computed(() => isDesktop.value && !ui.sidebarCollapsed)
const showRail = computed(() => isTablet.value || (isDesktop.value && ui.sidebarCollapsed))
const drawerOpen = computed(() => ui.sidebarOpen && !showFullSidebar.value)

function expandSidebar() {
  if (isDesktop.value) ui.sidebarCollapsed = false
  else ui.sidebarOpen = true
}
function toggleSidebar() {
  if (isDesktop.value) ui.sidebarCollapsed = !ui.sidebarCollapsed
  else ui.sidebarOpen = !ui.sidebarOpen
}
function railSearch() {
  if (isDesktop.value) ui.sidebarCollapsed = false
  else ui.sidebarOpen = true
  setTimeout(requestSearchFocus, 60)
}
watch(() => route.fullPath, () => (ui.sidebarOpen = false))
watch(isDesktop, (d) => d && (ui.sidebarOpen = false))

// ---------------------------------------------------------------- layout variables on :root
// (on :root so teleported/fixed elements like the mini player and toasts can use them)
const RAIL = 72
// While reading an article on a phone, drop the tab bar: the reader has its own action bar and the
// mini player, and three stacked floating layers crowd the text.
const showTabBar = computed(() => isMobile.value && route.name !== 'item')
watchEffect(() => {
  const r = document.documentElement.style
  const left = showFullSidebar.value ? 'var(--sidebar-width)' : showRail.value ? `${RAIL}px` : '0px'
  const nav = showTabBar.value ? 'calc(var(--mobile-nav-height) + var(--safe-bottom))' : 'var(--safe-bottom)'
  r.setProperty('--app-left-offset', left)
  r.setProperty('--player-left', left)
  r.setProperty('--app-top-offset', isMobile.value ? 'calc(var(--header-height) + var(--safe-top))' : '0px')
  r.setProperty('--app-nav-offset', nav)
  r.setProperty('--app-bottom-offset', player.hasMedia ? `calc(${nav} + var(--player-height))` : nav)
})

// ---------------------------------------------------------------- document title
const title = useRouteTitle()
watchEffect(() => {
  const t = title.value
  const unread = library.counts.unread
  const prefix = unread > 0 ? `(${unread > 999 ? '999+' : unread}) ` : ''
  document.title = t && t !== 'BloomScroll' ? `${prefix}${t} · BloomScroll` : `${prefix}BloomScroll`
})

// ---------------------------------------------------------------- navigation progress bar
const navigating = ref(false)
let navTimer: ReturnType<typeof setTimeout> | undefined
const offBefore = router.beforeEach(() => {
  clearTimeout(navTimer)
  navTimer = setTimeout(() => (navigating.value = true), 120)
})
const offAfter = router.afterEach(() => {
  clearTimeout(navTimer)
  navigating.value = false
})
// After a redeploy the old index's lazy chunks no longer exist ("Failed to fetch dynamically imported
// module"). Reload once into the target route instead of leaving the user on a dead click.
router.onError((err, to) => {
  clearTimeout(navTimer)
  navigating.value = false
  const msg = String((err as Error)?.message ?? err)
  if (!/dynamically imported module|Importing a module script failed|error loading dynamically imported/i.test(msg)) return
  const key = 'bs:chunk-reload'
  try {
    if (sessionStorage.getItem(key) === to.fullPath) return
    sessionStorage.setItem(key, to.fullPath)
  } catch {
    /* storage unavailable — still try once */
  }
  window.location.assign(router.resolve(to.fullPath).href)
})

// ---------------------------------------------------------------- global keys
function isTyping(t: EventTarget | null) {
  const el = t as HTMLElement | null
  if (!el) return false
  return el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)
}
function onKey(e: KeyboardEvent) {
  if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || boot.value !== 'ready') return
  if (isTyping(e.target)) return
  if (document.querySelector('[aria-modal="true"]') && e.key !== 'Escape') return
  if (e.key === '?') {
    e.preventDefault()
    ui.shortcutsOpen = !ui.shortcutsOpen
  } else if (e.key === '/') {
    e.preventDefault()
    if (isTablet.value || (isDesktop.value && ui.sidebarCollapsed)) railSearch()
    else requestSearchFocus()
  } else if (e.key === '[') {
    e.preventDefault()
    toggleSidebar()
  }
}

onMounted(() => {
  load()
  pollTimer = setInterval(() => document.visibilityState === 'visible' && refreshCounts(true), 60_000)
  window.addEventListener('focus', onFocus)
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  clearInterval(pollTimer)
  window.removeEventListener('focus', onFocus)
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('keydown', onKey)
  offBefore()
  offAfter()
})
</script>

<template>
  <Transition mode="out-in" :css="false" @enter="onBootEnter" @leave="onBootLeave">
    <BootSplash v-if="boot === 'loading'" key="splash" />
    <BootError v-else-if="boot === 'error'" key="error" :error="bootError" :retrying="retrying" @retry="retry" />
    <div
      v-else
      key="shell"
      class="shell"
      :class="{ 'is-mobile': isMobile, 'is-tablet': isTablet, 'is-desktop': isDesktop, 'has-sidebar': showFullSidebar, 'has-rail': showRail, 'has-media': player.hasMedia }"
    >
      <div class="nav-progress" :class="{ on: navigating }" aria-hidden="true" />

      <a class="skip-link" href="#main">Skip to content</a>

      <aside v-if="showFullSidebar" class="side side-full">
        <AppSidebar />
      </aside>
      <aside v-else-if="showRail" class="side side-rail">
        <SidebarRail @expand="expandSidebar" @search="railSearch" />
      </aside>

      <MobileTopBar />

      <main id="main" class="main" tabindex="-1">
        <RouterView v-slot="{ Component, route: r }">
          <Transition :css="false" @enter="routeEnter" @leave="swapLeave">
            <component :is="Component" :key="r.path" />
          </Transition>
        </RouterView>
      </main>

      <MobileTabBar v-if="showTabBar" />

      <MobileDrawer :open="drawerOpen" @close="ui.sidebarOpen = false">
        <AppSidebar in-drawer @close="ui.sidebarOpen = false" />
      </MobileDrawer>
    </div>
  </Transition>

  <template v-if="boot === 'ready'">
    <MiniPlayer />
    <FullPlayer />
    <AddFeedDialog />
    <ShortcutsOverlay />
  </template>
  <ToastHost />
</template>

<style scoped>
.shell { min-height: 100vh; min-height: 100dvh; }

.side {
  position: fixed; top: 0; bottom: 0; left: 0; z-index: 30;
  border-right: 1px solid var(--border);
  background: var(--bg-elevated);
}
.side-full { width: var(--sidebar-width); }
.side-rail { width: 72px; }

.main {
  position: relative;
  min-height: 100vh; min-height: 100dvh;
  margin-left: var(--app-left-offset);
  padding-top: var(--app-top-offset);
  padding-bottom: var(--app-bottom-offset);
  padding-left: var(--safe-left);
  padding-right: var(--safe-right);
  outline: none;
  transition: margin-left var(--dur) var(--ease);
}
.is-mobile .main { padding-left: var(--safe-left); }

/* route transition: JS-driven (routeEnter / swapLeave) — instant leave, opacity-only fade-in */


.nav-progress {
  position: fixed; top: 0; left: 0; right: 0; z-index: 300; height: 2px; pointer-events: none;
  background: linear-gradient(90deg, transparent, var(--accent) 40%, var(--accent));
  transform-origin: left; transform: scaleX(0); opacity: 0;
}
.nav-progress.on { opacity: 1; animation: nav-grow 8s cubic-bezier(0.1, 0.8, 0.2, 1) forwards; }
@keyframes nav-grow { from { transform: scaleX(0.05); } to { transform: scaleX(0.92); } }

.skip-link {
  position: fixed; top: 8px; left: 8px; z-index: 400; padding: 8px 14px; border-radius: var(--radius-md);
  background: var(--accent); color: var(--accent-contrast); font-weight: 600; transform: translateY(-200%);
  transition: transform var(--dur) var(--ease);
}
.skip-link:focus { transform: none; text-decoration: none; }
</style>
