<script setup lang="ts">
// Manage library: Feeds · Collections · Import · Export. Route: /manage?tab=feeds|collections|import|export
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CloudOff, Download, Layers, Plus, RotateCcw, Rss, Upload } from 'lucide-vue-next'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import { useBreakpoints } from '@/composables/useBreakpoints'
import EmptyState from '@/components/ui/EmptyState.vue'
import FeedsTab from '@/components/feeds/FeedsTab.vue'
import CollectionsTab from '@/components/feeds/CollectionsTab.vue'
import ImportPanel from '@/components/export/ImportPanel.vue'
import ExportPanel from '@/components/export/ExportPanel.vue'
import { errorMessage } from '@/components/feeds/util'

type Tab = 'feeds' | 'collections' | 'import' | 'export'
const TABS: Tab[] = ['feeds', 'collections', 'import', 'export']

const route = useRoute()
const router = useRouter()
const library = useLibraryStore()
const ui = useUiStore()
const { isMobile } = useBreakpoints()

const tab = computed<Tab>(() => {
  const t = String(route.query.tab ?? 'feeds') as Tab
  return TABS.includes(t) ? t : 'feeds'
})
function go(t: string) {
  if (!TABS.includes(t as Tab) || t === tab.value) return
  router.replace({ query: { ...route.query, tab: t === 'feeds' ? undefined : t } })
}

const tabs = computed(() => [
  { id: 'feeds' as const, label: 'Feeds', icon: Rss, count: library.subscriptions.length },
  { id: 'collections' as const, label: 'Collections', icon: Layers, count: library.collections.length },
  { id: 'import' as const, label: 'Import', icon: Upload, count: null },
  { id: 'export' as const, label: 'Export', icon: Download, count: null },
])

const loading = ref(false)
const loadError = ref<string | null>(null)
async function ensureLoaded(force = false) {
  if (library.loaded && !force) return
  loading.value = true
  loadError.value = null
  try {
    await library.load()
  } catch (e) {
    loadError.value = errorMessage(e, 'Could not load your library')
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  // App shell normally loads the library; give it a moment before loading ourselves.
  setTimeout(() => ensureLoaded(), library.loaded ? 0 : 400)
})
watch(
  () => library.loaded,
  (l) => l && (loadError.value = null),
)

const stats = computed(() => {
  const s = library.subscriptions
  const pods = library.podcasts.length
  const arts = s.length - pods
  const parts = [`${arts} ${arts === 1 ? 'feed' : 'feeds'}`]
  if (pods) parts.push(`${pods} ${pods === 1 ? 'podcast' : 'podcasts'}`)
  parts.push(`${library.collections.length} ${library.collections.length === 1 ? 'collection' : 'collections'}`)
  return parts.join(' · ')
})
const needsData = computed(() => tab.value === 'feeds' || tab.value === 'collections' || tab.value === 'export')

function onTabKey(e: KeyboardEvent) {
  const i = TABS.indexOf(tab.value)
  if (e.key === 'ArrowRight') go(TABS[(i + 1) % TABS.length]!)
  else if (e.key === 'ArrowLeft') go(TABS[(i + TABS.length - 1) % TABS.length]!)
  else return
  e.preventDefault()
  requestAnimationFrame(() => document.getElementById(`manage-tab-${tab.value}`)?.focus())
}
</script>

<template>
  <div class="manage">
    <header class="mhead">
      <div class="mhead-copy">
        <span class="eyebrow">Library</span>
        <h1>Manage</h1>
        <p class="muted stats">
          <template v-if="library.loaded">{{ stats }}</template>
          <span v-else class="sk sk-stats" />
        </p>
      </div>
      <button v-if="!isMobile" class="btn btn-primary add-btn" @click="ui.openAddFeed()"><Plus :size="17" /> Add feed</button>
      <Teleport defer to="#topbar-actions" :disabled="!isMobile">
        <button v-if="isMobile" class="btn btn-primary bar-add" aria-label="Add feed" title="Add feed" @click="ui.openAddFeed()"><Plus :size="18" /></button>
      </Teleport>
    </header>

    <nav class="tabs" role="tablist" aria-label="Manage sections" @keydown="onTabKey">
      <button
        v-for="t in tabs"
        :id="`manage-tab-${t.id}`"
        :key="t.id"
        type="button"
        role="tab"
        class="tab"
        :class="{ active: tab === t.id }"
        :aria-selected="tab === t.id"
        :tabindex="tab === t.id ? 0 : -1"
        aria-controls="manage-panel"
        @click="go(t.id)"
      >
        <component :is="t.icon" :size="16" />
        <span>{{ t.label }}</span>
        <span v-if="t.count != null && library.loaded" class="tcount">{{ t.count }}</span>
      </button>
    </nav>

    <div id="manage-panel" class="panel" role="tabpanel" :aria-labelledby="`manage-tab-${tab}`">
      <!-- loading / error -->
      <template v-if="needsData && !library.loaded">
        <EmptyState
          v-if="loadError"
          :icon="CloudOff"
          title="Can’t reach your library"
          :message="`${loadError}. Check that the BloomScroll server is running, then try again.`"
        >
          <button class="btn btn-primary" :disabled="loading" @click="ensureLoaded(true)"><RotateCcw :size="15" /> Try again</button>
        </EmptyState>
        <div v-else class="skeleton" aria-busy="true" aria-label="Loading">
          <div class="sk-toolbar"><span class="sk sk-search" /><span class="sk sk-btn" /><span class="sk sk-btn" /></div>
          <div class="sk-chips"><span v-for="n in 5" :key="n" class="sk sk-chip" /></div>
          <div class="sk-list">
            <div v-for="n in 6" :key="n" class="sk-row">
              <span class="sk sk-art" />
              <span class="sk-lines"><span class="sk sk-l1" :style="{ width: 30 + ((n * 17) % 40) + '%' }" /><span class="sk sk-l2" /></span>
              <span class="sk sk-n" />
            </div>
          </div>
        </div>
      </template>

      <Transition v-else name="tabfade" mode="out-in">
        <FeedsTab v-if="tab === 'feeds'" key="feeds" />
        <CollectionsTab v-else-if="tab === 'collections'" key="collections" />
        <ImportPanel v-else-if="tab === 'import'" key="import" @goto="go" />
        <ExportPanel v-else key="export" />
      </Transition>
    </div>
  </div>
</template>

<style scoped>
.manage { width: 100%; max-width: 1180px; margin: 0 auto; padding: var(--space-6) var(--space-6) var(--space-8); display: flex; flex-direction: column; gap: var(--space-5); }
.mhead { display: flex; align-items: flex-end; justify-content: space-between; gap: var(--space-4); }
.mhead-copy { min-width: 0; }
.mhead h1 { margin: 2px 0 4px; font-family: var(--font-reading); font-size: var(--fs-3xl); font-weight: 600; letter-spacing: -0.02em; line-height: 1.05; }
.stats { margin: 0; font-size: var(--fs-sm); font-variant-numeric: tabular-nums; min-height: 1.5em; }
.bar-add { width: 36px; height: 36px; min-height: 36px; padding: 0; border-radius: 50%; justify-content: center; }
.add-btn { min-height: 44px; padding: 0 var(--space-5); border-radius: 999px; box-shadow: 0 6px 18px color-mix(in oklab, var(--accent) 30%, transparent); }

.tabs { display: flex; gap: var(--space-1); border-bottom: 1px solid var(--border); overflow-x: auto; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab {
  position: relative; display: inline-flex; align-items: center; gap: 8px; flex: none; min-height: 46px; padding: 0 var(--space-4);
  border: none; background: transparent; color: var(--text-2); font-size: var(--fs-md); font-weight: 560; cursor: pointer; white-space: nowrap;
  border-radius: var(--radius-md) var(--radius-md) 0 0; transition: color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.tab:hover { color: var(--text); background: var(--surface-hover); }
.tab::after { content: ''; position: absolute; left: var(--space-3); right: var(--space-3); bottom: -1px; height: 2px; border-radius: 2px; background: var(--accent); transform: scaleX(0); transition: transform var(--dur) var(--ease); }
.tab.active { color: var(--text); }
.tab.active::after { transform: scaleX(1); }
.tab.active svg { color: var(--accent); }
.tcount { min-width: 22px; height: 20px; padding: 0 6px; border-radius: 999px; display: inline-grid; place-items: center; background: var(--surface-2); border: 1px solid var(--border); font-size: 11px; font-weight: 650; color: var(--text-3); font-variant-numeric: tabular-nums; }

.panel { min-width: 0; }
.tabfade-enter-active, .tabfade-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.tabfade-enter-from { opacity: 0; transform: translateY(6px); }
.tabfade-leave-to { opacity: 0; }

/* skeleton */
.sk { display: block; border-radius: var(--radius-sm); background: var(--skeleton); animation: shimmer 1.4s ease-in-out infinite; }
@keyframes shimmer { 50% { opacity: 0.45; } }
.sk-stats { width: 220px; height: 14px; margin-top: 4px; }
.skeleton { display: flex; flex-direction: column; gap: var(--space-4); }
.sk-toolbar { display: flex; gap: var(--space-3); }
.sk-search { flex: 1; height: 42px; border-radius: 999px; }
.sk-btn { width: 96px; height: 40px; border-radius: var(--radius-md); }
.sk-chips { display: flex; gap: var(--space-2); }
.sk-chip { width: 84px; height: 34px; border-radius: 999px; }
.sk-list { border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--surface); overflow: hidden; }
.sk-row { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) var(--space-4); border-bottom: 1px solid var(--border); }
.sk-row:last-child { border-bottom: none; }
.sk-art { width: 48px; height: 48px; border-radius: var(--radius-md); flex: none; }
.sk-lines { flex: 1; display: flex; flex-direction: column; gap: 8px; }
.sk-l1 { height: 13px; }
.sk-l2 { height: 10px; width: 22%; }
.sk-n { width: 48px; height: 14px; }

@media (max-width: 1023px) {
  .manage { padding: var(--space-5) var(--space-4) var(--space-8); }
}
@media (max-width: 640px) {
  .manage { padding-top: var(--space-4); gap: var(--space-4); }
  .mhead h1 { font-size: var(--fs-2xl); }
  .add-btn { padding: 0 var(--space-4); }
  /* segmented, scrollable tabs on mobile */
  .tabs { border-bottom: none; padding: 3px; gap: 2px; background: var(--surface-2); border: 1px solid var(--border); border-radius: calc(var(--radius-md) + 4px); }
  .tab { flex: 1 0 auto; min-height: 40px; padding: 0 var(--space-3); justify-content: center; border-radius: var(--radius-md); font-size: var(--fs-sm); }
  .tab::after { display: none; }
  .tab.active { background: var(--surface); box-shadow: var(--shadow-sm); }
  .tab:hover:not(.active) { background: transparent; }
  .tcount { display: none; }
}
@media (max-width: 440px) {
  .tab { padding: 0 var(--space-2); }
  .tab svg { display: none; }
}
</style>
