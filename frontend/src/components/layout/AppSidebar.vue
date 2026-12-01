<script setup lang="ts">
/**
 * AppSidebar — the full navigation sidebar. OWNED BY FE-SHELL.
 * Used persistently on desktop, and inside the drawer on tablet/mobile.
 * Props: inDrawer? (adds a close button instead of the collapse button)
 * Emits: close (drawer close button)
 */
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Inbox, Sun, Star, Podcast, Plus, Search, ChevronDown, PanelLeftClose, X, Settings, LibraryBig, FolderPlus, Command,
} from 'lucide-vue-next'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import LogoMark from '@/components/ui/LogoMark.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import SidebarNavItem from './SidebarNavItem.vue'
import SidebarCollection from './SidebarCollection.vue'
import UserSwitcher from './UserSwitcher.vue'
import { searchFocusTick, sectionsOpen } from './shell'
import type { Subscription } from '@/api/types'

const props = defineProps<{ inDrawer?: boolean }>()
const emit = defineEmits<{ close: [] }>()

const library = useLibraryStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

const collections = computed(() => [...library.collections].sort((a, b) => a.position - b.position || a.name.localeCompare(b.name)))
const loose = computed(() => [...library.uncollected].sort((a, b) => a.position - b.position || a.title.localeCompare(b.title)))
const isEmpty = computed(() => library.loaded && library.subscriptions.length === 0)

// ---- search ----
const q = ref(typeof route.query.q === 'string' ? route.query.q : '')
const searchEl = ref<HTMLInputElement | null>(null)
watch(
  () => route.query.q,
  (v) => {
    if (route.name === 'search') q.value = typeof v === 'string' ? v : ''
  },
)
function submitSearch() {
  const term = q.value.trim()
  if (!term) return
  router.push({ name: 'search', query: { q: term } })
  searchEl.value?.blur()
}
function onSearchKey(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    q.value = ''
    searchEl.value?.blur()
  }
}
watch(searchFocusTick, async () => {
  await nextTick()
  // only the visible instance takes focus
  if (searchEl.value && searchEl.value.offsetParent !== null) {
    searchEl.value.focus()
    searchEl.value.select()
  }
})

function feedRoute(s: Subscription) {
  return s.kind === 'podcast' ? { name: 'podcast', params: { id: s.id } } : { name: 'feed', params: { id: s.id } }
}
function feedActive(s: Subscription) {
  return (route.name === 'feed' || route.name === 'podcast') && Number(route.params.id) === s.id
}
const podcastsActive = computed(() => route.name === 'podcasts')
const isMac = typeof navigator !== 'undefined' && /Mac|iP(hone|ad|od)/.test(navigator.platform)

function collapse() {
  if (props.inDrawer) emit('close')
  else ui.sidebarCollapsed = true
}
</script>

<template>
  <nav class="sidebar" :class="{ 'in-drawer': inDrawer }" aria-label="Main navigation">
    <!-- brand -->
    <header class="brand">
      <RouterLink to="/" class="wordmark" aria-label="BloomScroll — home">
        <LogoMark :size="30" tile />
        <span class="name">Bloom<em>Scroll</em></span>
      </RouterLink>
      <button class="icon-btn icon-btn-sm head-btn" :aria-label="inDrawer ? 'Close menu' : 'Collapse sidebar'" :title="inDrawer ? undefined : 'Collapse sidebar  ['" @click="collapse">
        <X v-if="inDrawer" :size="18" />
        <PanelLeftClose v-else :size="17" />
      </button>
    </header>

    <div class="actions">
      <button class="btn btn-primary add" @click="ui.openAddFeed()">
        <Plus :size="17" :stroke-width="2.4" />
        Add feed
      </button>
      <form class="search" role="search" @submit.prevent="submitSearch">
        <Search class="search-ico" :size="15" :stroke-width="2.2" />
        <input
          ref="searchEl"
          v-model="q"
          class="search-input"
          type="search"
          placeholder="Search articles"
          aria-label="Search articles"
          enterkeyhint="search"
          @keydown="onSearchKey"
        />
        <kbd v-if="!q" class="search-kbd" aria-hidden="true">/</kbd>
      </form>
    </div>

    <div class="scroll scroll-y">
      <!-- smart views -->
      <div class="group">
        <SidebarNavItem to="/" label="All articles" :icon="Inbox" :count="library.counts.unread" />
        <SidebarNavItem to="/today" label="Today" :icon="Sun" />
        <SidebarNavItem to="/starred" label="Starred" :icon="Star" :count="library.counts.starred" />
        <SidebarNavItem to="/podcasts" label="Podcasts" :icon="Podcast" :count="library.counts.podcasts_unread" :active="podcastsActive" />
      </div>

      <!-- empty library nudge -->
      <div v-if="isEmpty" class="nudge">
        <div class="nudge-art"><LogoMark :size="26" /></div>
        <p class="nudge-title">Plant your first feed</p>
        <p class="nudge-text">Paste a site or feed URL — BloomScroll finds the feed for you. Or import an OPML file.</p>
        <div class="nudge-actions">
          <button class="btn btn-sm btn-primary" @click="ui.openAddFeed()">Add feed</button>
          <RouterLink class="btn btn-sm" :to="{ name: 'manage', query: { tab: 'import' } }">Import</RouterLink>
        </div>
      </div>

      <!-- collections -->
      <section v-if="collections.length" class="section">
        <div class="section-head">
          <button class="section-toggle" :aria-expanded="sectionsOpen.collections" @click="sectionsOpen.collections = !sectionsOpen.collections">
            <span class="eyebrow">Collections</span>
            <ChevronDown class="section-chev" :class="{ closed: !sectionsOpen.collections }" :size="13" :stroke-width="2.4" />
          </button>
          <RouterLink class="icon-btn icon-btn-sm section-add" :to="{ name: 'manage', query: { tab: 'collections' } }" aria-label="New collection" title="New collection">
            <FolderPlus :size="15" />
          </RouterLink>
        </div>
        <div class="section-body" :class="{ open: sectionsOpen.collections }">
          <div class="section-inner">
            <SidebarCollection v-for="c in collections" :key="c.id" :collection="c" />
          </div>
        </div>
      </section>

      <!-- loose feeds -->
      <section v-if="loose.length" class="section">
        <div class="section-head">
          <button class="section-toggle" :aria-expanded="sectionsOpen.feeds" @click="sectionsOpen.feeds = !sectionsOpen.feeds">
            <span class="eyebrow">Feeds</span>
            <ChevronDown class="section-chev" :class="{ closed: !sectionsOpen.feeds }" :size="13" :stroke-width="2.4" />
          </button>
        </div>
        <div class="section-body" :class="{ open: sectionsOpen.feeds }">
          <div class="section-inner">
            <SidebarNavItem
              v-for="s in loose"
              :key="s.id"
              :to="feedRoute(s)"
              :label="s.title"
              :count="library.unreadForSub(s.id)"
              :active="feedActive(s)"
              :warning="s.last_error"
              muted
            >
              <template #leading>
                <FeedArt :src="s.favicon_url || s.image_url" :title="s.title" :color="s.image_color" :size="18" rounded="sm" />
              </template>
            </SidebarNavItem>
          </div>
        </div>
      </section>
    </div>

    <footer class="foot">
      <UserSwitcher />
      <div class="foot-links">
        <RouterLink class="icon-btn icon-btn-sm" to="/manage" aria-label="Manage library" title="Manage library" active-class="on">
          <LibraryBig :size="17" />
        </RouterLink>
        <button class="icon-btn icon-btn-sm" aria-label="Keyboard shortcuts" :title="`Keyboard shortcuts  ?`" @click="ui.shortcutsOpen = true">
          <Command v-if="isMac" :size="16" />
          <span v-else class="qmark">?</span>
        </button>
        <RouterLink class="icon-btn icon-btn-sm" to="/settings" aria-label="Settings" title="Settings" active-class="on">
          <Settings :size="17" />
        </RouterLink>
      </div>
    </footer>
  </nav>
</template>

<style scoped>
.sidebar {
  display: flex; flex-direction: column; height: 100%; min-height: 0;
  background: var(--bg-elevated);
  padding-top: var(--safe-top);
}
.brand { display: flex; align-items: center; justify-content: space-between; gap: var(--space-2); padding: 14px 12px 10px 16px; }
.wordmark { display: flex; align-items: center; gap: 10px; color: var(--text); text-decoration: none; border-radius: var(--radius-md); }
.wordmark:hover { text-decoration: none; }
.name { font-family: var(--font-reading); font-size: 21px; font-weight: 620; letter-spacing: -0.02em; line-height: 1; }
.name em { font-style: italic; font-weight: 500; color: var(--accent); margin-left: 1px; }
.head-btn { color: var(--text-3); }

.actions { display: flex; flex-direction: column; gap: 10px; padding: 6px 12px 12px; }
.add { width: 100%; min-height: 38px; border-radius: var(--radius-md); }
.search { position: relative; display: flex; align-items: center; }
.search-ico { position: absolute; left: 11px; color: var(--text-3); pointer-events: none; }
.search-input {
  width: 100%; height: 36px; padding: 0 34px 0 33px;
  border: 1px solid transparent; border-radius: var(--radius-md);
  background: color-mix(in oklab, var(--text) 5.5%, transparent); color: var(--text); font-size: var(--fs-sm);
  transition: background var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
  -webkit-appearance: none; appearance: none;
}
.search-input::-webkit-search-cancel-button { -webkit-appearance: none; }
.search-input:hover { background: color-mix(in oklab, var(--text) 8%, transparent); }
.search-input:focus { outline: none; background: var(--surface); border-color: var(--accent); box-shadow: var(--focus-ring); }
.search-kbd {
  position: absolute; right: 8px; display: grid; place-items: center; width: 20px; height: 20px;
  border: 1px solid var(--border-strong); border-radius: 5px; color: var(--text-3); font: 600 11px/1 var(--font-mono); pointer-events: none;
}
@media (pointer: coarse) { .search-kbd { display: none; } .search-input { height: 42px; font-size: 16px; } }

.scroll { flex: 1 1 auto; min-height: 0; padding: 2px 10px 16px; mask-image: linear-gradient(to bottom, transparent 0, black 10px, black calc(100% - 16px), transparent); }
.group { display: flex; flex-direction: column; gap: 1px; }
.section { margin-top: 18px; }
.section-head { display: flex; align-items: center; justify-content: space-between; padding: 0 4px 4px 10px; min-height: 28px; }
.section-toggle { display: inline-flex; align-items: center; gap: 4px; padding: 4px 0; border: 0; background: none; cursor: pointer; }
.section-toggle:hover .eyebrow { color: var(--text-2); }
.section-chev { color: var(--text-3); opacity: 0; transition: transform var(--dur) var(--ease), opacity var(--dur-fast) var(--ease); }
.section-head:hover .section-chev, .section-chev.closed, .section-toggle:focus-visible .section-chev { opacity: 1; }
.section-chev.closed { transform: rotate(-90deg); }
.section-add { color: var(--text-3); opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
.section-head:hover .section-add, .section-add:focus-visible { opacity: 1; }
@media (hover: none) { .section-add, .section-chev { opacity: 1; } }
.section-body { display: grid; grid-template-rows: 0fr; transition: grid-template-rows var(--dur) var(--ease); }
.section-body.open { grid-template-rows: 1fr; }
.section-inner { min-height: 0; overflow: hidden; display: flex; flex-direction: column; gap: 1px; }
.section-body:not(.open) .section-inner { visibility: hidden; transition: visibility 0s linear var(--dur); }

.nudge {
  margin: 16px 2px 0; padding: 16px; border-radius: var(--radius-lg); text-align: left;
  background: linear-gradient(160deg, var(--accent-soft), var(--accent-softer) 60%, transparent);
  border: 1px solid color-mix(in oklab, var(--accent) 16%, transparent);
}
.nudge-art { margin-bottom: 8px; }
.nudge-title { margin: 0 0 4px; font-family: var(--font-reading); font-size: var(--fs-lg); font-weight: 620; color: var(--text); }
.nudge-text { margin: 0 0 12px; font-size: var(--fs-xs); line-height: 1.5; color: var(--text-2); }
.nudge-actions { display: flex; gap: 6px; }

.foot {
  display: flex; align-items: center; gap: 4px; padding: 8px 8px calc(8px + var(--safe-bottom));
  border-top: 1px solid var(--border);
}
.foot > :first-child { flex: 1; min-width: 0; }
.foot :deep(.dd-anchor) { flex: 1; min-width: 0; }
.foot-links { display: flex; align-items: center; gap: 2px; }
.foot-links .icon-btn { color: var(--text-3); }
.foot-links .icon-btn:hover, .foot-links .icon-btn.on { color: var(--text); }
.foot-links .icon-btn.on { background: var(--surface); box-shadow: var(--shadow-sm), 0 0 0 1px var(--border); }
.qmark { font-weight: 700; font-size: 14px; }
</style>
