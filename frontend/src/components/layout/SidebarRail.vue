<script setup lang="ts">
/**
 * SidebarRail — slim icon rail (tablet, and desktop when the sidebar is collapsed). OWNED BY FE-SHELL.
 * Emits: expand — open the full sidebar (App decides: un-collapse on desktop, drawer on tablet)
 */
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Inbox, Sun, Star, Podcast, Plus, Search, PanelLeftOpen, Settings, LibraryBig } from 'lucide-vue-next'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import { resolveIcon } from '@/components/ui/icons'
import LogoMark from '@/components/ui/LogoMark.vue'
import UserSwitcher from './UserSwitcher.vue'

const emit = defineEmits<{ expand: []; search: [] }>()
const library = useLibraryStore()
const ui = useUiStore()
const route = useRoute()

const views = computed(() => [
  { to: '/', name: 'all', label: 'All articles', icon: Inbox, count: library.counts.unread },
  { to: '/today', name: 'today', label: 'Today', icon: Sun, count: 0 },
  { to: '/starred', name: 'starred', label: 'Starred', icon: Star, count: 0 },
  { to: '/podcasts', name: 'podcasts', label: 'Podcasts', icon: Podcast, count: library.counts.podcasts_unread },
])
const collections = computed(() => [...library.collections].sort((a, b) => a.position - b.position))
const isColl = (id: number) => route.name === 'collection' && Number(route.params.id) === id
</script>

<template>
  <nav class="rail" aria-label="Main navigation">
    <button class="rail-btn logo" aria-label="Expand sidebar" title="Expand sidebar  [" @click="emit('expand')">
      <LogoMark :size="30" tile class="logo-mark" />
      <PanelLeftOpen class="logo-hover" :size="19" />
    </button>
    <button class="rail-btn add" aria-label="Add feed" title="Add feed" @click="ui.openAddFeed()"><Plus :size="20" :stroke-width="2.4" /></button>
    <button class="rail-btn" aria-label="Search" title="Search  /" @click="emit('search')"><Search :size="19" /></button>
    <div class="rail-sep" />
    <div class="rail-scroll scroll-y">
      <RouterLink
        v-for="v in views"
        :key="v.to"
        :to="v.to"
        class="rail-btn"
        :class="{ active: route.name === v.name }"
        :aria-label="v.label"
        :title="v.label"
      >
        <component :is="v.icon" :size="19" />
        <span v-if="v.count > 0" class="rail-dot" />
      </RouterLink>
      <div v-if="collections.length" class="rail-sep" />
      <RouterLink
        v-for="c in collections"
        :key="c.id"
        :to="{ name: 'collection', params: { id: c.id } }"
        class="rail-btn"
        :class="{ active: isColl(c.id) }"
        :aria-label="c.name"
        :title="c.name"
        :style="c.color ? { '--coll': c.color } : undefined"
      >
        <component :is="resolveIcon(c.icon)" v-if="c.icon" :size="18" :class="{ tinted: !!c.color }" />
        <span v-else class="rail-initial">{{ c.name.slice(0, 1).toUpperCase() }}</span>
        <span v-if="library.unreadForCollection(c.id) > 0" class="rail-dot" />
      </RouterLink>
    </div>
    <div class="rail-foot">
      <RouterLink to="/manage" class="rail-btn" :class="{ active: route.name === 'manage' }" aria-label="Manage library" title="Manage library"><LibraryBig :size="19" /></RouterLink>
      <RouterLink to="/settings" class="rail-btn" :class="{ active: route.name === 'settings' }" aria-label="Settings" title="Settings"><Settings :size="19" /></RouterLink>
      <UserSwitcher compact />
    </div>
  </nav>
</template>

<style scoped>
.rail {
  display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%;
  padding: calc(12px + var(--safe-top)) 0 calc(10px + var(--safe-bottom));
  background: var(--bg-elevated);
}
.rail-btn {
  position: relative; display: grid; place-items: center; width: 44px; height: 44px; flex: none;
  border: 0; border-radius: var(--radius-md); background: transparent; color: var(--text-3); cursor: pointer; text-decoration: none;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.rail-btn:hover { background: var(--surface-hover); color: var(--text); text-decoration: none; }
.rail-btn.active { background: var(--surface); color: var(--accent); box-shadow: var(--shadow-sm), 0 0 0 1px var(--border); }
.logo { margin-bottom: 6px; }
.logo:hover { background: transparent; }
.logo-hover { position: absolute; opacity: 0; transition: opacity var(--dur-fast) var(--ease); color: var(--text-2); }
.logo-mark { transition: opacity var(--dur-fast) var(--ease); }
@media (hover: hover) {
  .logo:hover .logo-mark { opacity: 0; }
  .logo:hover .logo-hover { opacity: 1; }
}
.add { background: var(--accent); color: var(--accent-contrast); border-radius: 50%; width: 40px; height: 40px; box-shadow: 0 4px 12px -4px color-mix(in oklab, var(--accent) 60%, transparent); }
.add:hover { background: color-mix(in oklab, var(--accent) 90%, black); color: var(--accent-contrast); }
.rail-sep { width: 24px; height: 1px; background: var(--border); margin: 6px 0; flex: none; }
.rail-scroll { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 2px 10px; scrollbar-width: none; }
.rail-scroll::-webkit-scrollbar { display: none; }
.rail-dot { position: absolute; top: 9px; right: 9px; width: 7px; height: 7px; border-radius: 50%; background: var(--unread); box-shadow: 0 0 0 2px var(--bg-elevated); }
.rail-btn.active .rail-dot { box-shadow: 0 0 0 2px var(--surface); }
.tinted { color: var(--coll); }
.rail-initial {
  display: grid; place-items: center; width: 24px; height: 24px; border-radius: 7px; font-size: 12px; font-weight: 700;
  background: color-mix(in oklab, var(--coll, var(--text-3)) 18%, transparent); color: var(--coll, var(--text-2));
}
.rail-foot { display: flex; flex-direction: column; align-items: center; gap: 4px; padding-top: 8px; border-top: 1px solid var(--border); width: 48px; }
</style>
