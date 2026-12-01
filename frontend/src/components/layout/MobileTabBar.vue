<script setup lang="ts">
/** MobileTabBar — bottom navigation for phones. OWNED BY FE-SHELL. */
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { House, Podcast, Star, LibraryBig, Settings } from 'lucide-vue-next'
import { useLibraryStore } from '@/stores/library'
import UnreadBadge from '@/components/ui/UnreadBadge.vue'

const route = useRoute()
const library = useLibraryStore()

const TIMELINE = new Set(['all', 'today', 'collection', 'feed', 'tag', 'search', 'item'])
const tabs = computed(() => [
  { key: 'home', to: '/', label: 'Home', icon: House, count: library.counts.unread, active: TIMELINE.has(String(route.name)) },
  { key: 'podcasts', to: '/podcasts', label: 'Podcasts', icon: Podcast, count: library.counts.podcasts_unread, active: route.name === 'podcasts' || route.name === 'podcast' },
  { key: 'starred', to: '/starred', label: 'Starred', icon: Star, count: 0, active: route.name === 'starred' },
  { key: 'library', to: '/manage', label: 'Library', icon: LibraryBig, count: 0, active: route.name === 'manage' },
  { key: 'settings', to: '/settings', label: 'Settings', icon: Settings, count: 0, active: route.name === 'settings' },
])
const activeIndex = computed(() => tabs.value.findIndex((t) => t.active))
</script>

<template>
  <nav class="tabbar frosted" aria-label="Primary">
    <div class="tabs" :style="{ '--n': tabs.length, '--i': activeIndex }">
      <span v-if="activeIndex >= 0" class="indicator" aria-hidden="true" />
      <RouterLink
        v-for="t in tabs"
        :key="t.key"
        :to="t.to"
        class="tab"
        :class="{ active: t.active }"
        :aria-current="t.active ? 'page' : undefined"
      >
        <span class="tab-icon">
          <component :is="t.icon" :size="22" :stroke-width="t.active ? 2.2 : 1.8" :fill="t.active && t.key === 'starred' ? 'currentColor' : 'none'" />
          <span class="tab-badge"><UnreadBadge :count="t.count" variant="solid" :max="99" /></span>
        </span>
        <span class="tab-label">{{ t.label }}</span>
      </RouterLink>
    </div>
  </nav>
</template>

<style scoped>
.tabbar {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 45;
  padding-bottom: var(--safe-bottom); padding-left: var(--safe-left); padding-right: var(--safe-right);
  border-top: 1px solid var(--border);
}
.tabs { position: relative; display: grid; grid-template-columns: repeat(var(--n), 1fr); height: var(--mobile-nav-height); }
.indicator {
  position: absolute; top: 7px; left: 0; width: calc(100% / var(--n)); height: 30px;
  display: flex; justify-content: center; pointer-events: none;
  transform: translateX(calc(var(--i) * 100%));
  transition: transform var(--dur-slow) var(--ease-spring);
}
.indicator::before { content: ''; width: 58px; height: 100%; border-radius: 999px; background: var(--accent-soft); }
.tab {
  position: relative; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; gap: 3px;
  padding-top: 10px; color: var(--text-3); text-decoration: none; -webkit-tap-highlight-color: transparent;
  transition: color var(--dur-fast) var(--ease);
}
.tab:hover { text-decoration: none; color: var(--text-2); }
.tab.active { color: var(--accent); }
.tab:active .tab-icon { transform: scale(0.88); }
.tab-icon { position: relative; display: grid; place-items: center; height: 24px; transition: transform var(--dur-fast) var(--ease); }
.tab-badge { position: absolute; top: -6px; left: calc(50% + 6px); }
.tab-badge :deep(.v-solid) { box-shadow: 0 0 0 2px var(--bg); }
.tab-label { font-size: 10.5px; font-weight: 600; letter-spacing: 0.01em; }
.tab.active .tab-label { color: var(--text); }
@media (min-width: 768px) { .tabbar { display: none; } }
</style>
