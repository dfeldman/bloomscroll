<script setup lang="ts">
/**
 * MobileTopBar — frosted app bar for phones. OWNED BY FE-SHELL.
 * Contains the `#topbar-actions` Teleport target for view-specific actions (see App.vue header comment).
 * Always rendered (hidden ≥768px via CSS) so the Teleport target always exists.
 */
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Menu, ArrowLeft, Search, X } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'
import { useLibraryStore } from '@/stores/library'
import LogoMark from '@/components/ui/LogoMark.vue'
import { searchFocusTick, useRouteTitle } from './shell'

const ui = useUiStore()
const library = useLibraryStore()
const route = useRoute()
const router = useRouter()
const title = useRouteTitle()

const showBack = computed(() => route.name === 'item' || route.name === 'podcast')
const isHome = computed(() => route.name === 'all')
const unreadElsewhere = computed(() => library.counts.unread > 0)

function back() {
  if (window.history.state?.back) router.back()
  else router.push(route.name === 'podcast' ? '/podcasts' : '/')
}

// expanding search
const searching = ref(false)
const q = ref('')
const input = ref<HTMLInputElement | null>(null)
async function openSearch() {
  q.value = route.name === 'search' && typeof route.query.q === 'string' ? route.query.q : ''
  searching.value = true
  await nextTick()
  input.value?.focus()
}
function closeSearch() {
  searching.value = false
}
function submit() {
  const term = q.value.trim()
  if (!term) return
  router.push({ name: 'search', query: { q: term } })
  input.value?.blur()
  searching.value = false
}
watch(searchFocusTick, () => {
  if (window.matchMedia('(max-width: 767px)').matches) openSearch()
})
watch(() => route.fullPath, () => (searching.value = false))
</script>

<template>
  <header class="topbar frosted" :class="{ searching }">
    <div class="tb-inner">
      <button v-if="showBack" class="icon-btn" aria-label="Back" @click="back"><ArrowLeft :size="22" /></button>
      <button v-else class="icon-btn menu" aria-label="Open menu" @click="ui.sidebarOpen = true">
        <Menu :size="22" />
        <span v-if="!isHome && unreadElsewhere" class="menu-dot" />
      </button>

      <Transition name="tb-fade" mode="out-in">
        <form v-if="searching" key="s" class="tb-search" role="search" @submit.prevent="submit">
          <Search class="tb-search-ico" :size="16" />
          <input ref="input" v-model="q" type="search" placeholder="Search articles" aria-label="Search articles" enterkeyhint="search" @keydown.esc="closeSearch" />
        </form>
        <div v-else key="t" class="tb-title">
          <RouterLink v-if="isHome" to="/" class="tb-brand" aria-label="BloomScroll">
            <LogoMark :size="22" />
            <span>Bloom<em>Scroll</em></span>
          </RouterLink>
          <h1 v-else class="truncate">{{ title }}</h1>
        </div>
      </Transition>

      <div class="tb-actions">
        <div v-show="!searching" id="topbar-actions" class="tb-slot" />
        <button v-if="searching" class="icon-btn" aria-label="Close search" @click="closeSearch"><X :size="21" /></button>
        <button v-else class="icon-btn" aria-label="Search" @click="openSearch"><Search :size="21" /></button>
      </div>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  position: fixed; top: 0; left: 0; right: 0; z-index: 40;
  padding-top: var(--safe-top); padding-left: var(--safe-left); padding-right: var(--safe-right);
  border-bottom: 1px solid var(--border);
}
.tb-inner { display: flex; align-items: center; gap: 2px; height: var(--header-height); padding: 0 6px; }
.menu { position: relative; }
.menu-dot { position: absolute; top: 9px; right: 8px; width: 7px; height: 7px; border-radius: 50%; background: var(--unread); box-shadow: 0 0 0 2px var(--bg); }
.tb-title { flex: 1; min-width: 0; display: flex; align-items: center; padding: 0 6px; }
.tb-title h1 { margin: 0; font-size: var(--fs-lg); font-weight: 650; letter-spacing: -0.015em; color: var(--text); }
.tb-brand { display: flex; align-items: center; gap: 8px; color: var(--text); text-decoration: none; font-family: var(--font-reading); font-size: 20px; font-weight: 620; letter-spacing: -0.02em; }
.tb-brand em { font-style: italic; font-weight: 500; color: var(--accent); }
.tb-actions { display: flex; align-items: center; gap: 0; flex: none; }
.tb-slot { display: flex; align-items: center; gap: 0; }
.tb-slot:empty { display: none; }
.tb-search { flex: 1; min-width: 0; position: relative; display: flex; align-items: center; margin: 0 4px; }
.tb-search-ico { position: absolute; left: 11px; color: var(--text-3); pointer-events: none; }
.tb-search input {
  width: 100%; height: 40px; padding: 0 12px 0 34px; border: 1px solid var(--border); border-radius: 999px;
  background: var(--surface); color: var(--text); font-size: 16px; -webkit-appearance: none; appearance: none;
}
.tb-search input:focus { outline: none; border-color: var(--accent); box-shadow: var(--focus-ring); }
.tb-search input::-webkit-search-cancel-button { -webkit-appearance: none; }
.tb-fade-enter-active, .tb-fade-leave-active { transition: opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease); }
.tb-fade-enter-from, .tb-fade-leave-to { opacity: 0; transform: translateY(-3px); }
@media (min-width: 768px) { .topbar { display: none; } }
</style>
