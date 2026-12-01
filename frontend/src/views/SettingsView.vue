<script setup lang="ts">
// OWNED BY FE-THEME — /settings?tab=appearance|reading|podcasts|users|system|ai
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlertCircle, BookOpen, Check, Headphones, Loader2, Palette, Server, Sparkles, Users } from 'lucide-vue-next'
import AiPanel from '@/components/settings/AiPanel.vue'
import AppearancePanel from '@/components/settings/AppearancePanel.vue'
import PodcastPanel from '@/components/settings/PodcastPanel.vue'
import ReadingPanel from '@/components/settings/ReadingPanel.vue'
import SystemPanel from '@/components/settings/SystemPanel.vue'
import UsersPanel from '@/components/settings/UsersPanel.vue'
import { flushPendingSaves, saveState } from '@/components/settings/save'

type TabId = 'appearance' | 'reading' | 'podcasts' | 'users' | 'system' | 'ai'
interface TabDef {
  id: TabId
  label: string
  desc: string
  icon: Component
  panel: Component
  group: 'personal' | 'server'
}

const TABS: TabDef[] = [
  { id: 'appearance', label: 'Appearance', desc: 'Themes, colour & type', icon: Palette, panel: AppearancePanel, group: 'personal' },
  { id: 'reading', label: 'Reading', desc: 'Views & read state', icon: BookOpen, panel: ReadingPanel, group: 'personal' },
  { id: 'podcasts', label: 'Podcasts', desc: 'Speed & skipping', icon: Headphones, panel: PodcastPanel, group: 'personal' },
  { id: 'users', label: 'People', desc: 'Profiles on this server', icon: Users, panel: UsersPanel, group: 'server' },
  { id: 'system', label: 'System', desc: 'Fetching & retention', icon: Server, panel: SystemPanel, group: 'server' },
  { id: 'ai', label: 'AI', desc: 'Tagging & summaries', icon: Sparkles, panel: AiPanel, group: 'server' },
]

const route = useRoute()
const router = useRouter()

const active = computed<TabDef>(() => TABS.find((t) => t.id === route.query.tab) ?? TABS[0]!)
const personal = TABS.filter((t) => t.group === 'personal')
const server = TABS.filter((t) => t.group === 'server')

function go(id: TabId) {
  if (id === active.value.id) return
  void router.replace({ query: { ...route.query, tab: id } })
}

// Keep the active mobile tab scrolled into view.
const strip = ref<HTMLElement | null>(null)
watch(
  () => active.value.id,
  async (id) => {
    await nextTick()
    strip.value?.querySelector<HTMLElement>(`[data-tab="${id}"]`)?.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' })
  },
  { immediate: true },
)

function onTabKey(e: KeyboardEvent, list: TabDef[]) {
  const keys = ['ArrowDown', 'ArrowRight', 'ArrowUp', 'ArrowLeft']
  if (!keys.includes(e.key)) return
  e.preventDefault()
  const i = list.findIndex((t) => t.id === active.value.id)
  const dir = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : -1
  const next = list[(Math.max(0, i) + dir + list.length) % list.length]!
  go(next.id)
  nextTick(() => (e.currentTarget as HTMLElement | null)?.querySelector<HTMLElement>(`[data-tab="${next.id}"]`)?.focus())
}

const onUnload = () => flushPendingSaves()
onMounted(() => window.addEventListener('beforeunload', onUnload))
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', onUnload)
  flushPendingSaves()
})
</script>

<template>
  <div class="settings">
    <header class="s-header">
      <div class="s-title-row">
        <div>
          <p class="eyebrow">Preferences</p>
          <h1>Settings</h1>
        </div>
        <Transition name="save" mode="out-in">
          <span v-if="saveState === 'saving'" key="saving" class="save-pill saving" role="status"><Loader2 :size="14" class="spin" /> Saving…</span>
          <span v-else-if="saveState === 'saved'" key="saved" class="save-pill saved" role="status"><Check :size="14" :stroke-width="3" /> Saved</span>
          <span v-else-if="saveState === 'error'" key="error" class="save-pill error" role="status"><AlertCircle :size="14" /> Not saved</span>
        </Transition>
      </div>

      <!-- Mobile: horizontally scrolling segmented header -->
      <nav ref="strip" class="tab-strip" role="tablist" aria-label="Settings sections" @keydown="onTabKey($event, TABS)">
        <button
          v-for="t in TABS"
          :key="t.id"
          type="button"
          role="tab"
          class="strip-tab"
          :class="{ active: t.id === active.id }"
          :aria-selected="t.id === active.id"
          :tabindex="t.id === active.id ? 0 : -1"
          :data-tab="t.id"
          @click="go(t.id)"
        >
          <component :is="t.icon" :size="16" />
          {{ t.label }}
        </button>
      </nav>
    </header>

    <div class="s-layout">
      <!-- Desktop: left tab rail -->
      <nav class="rail" role="tablist" aria-label="Settings sections" aria-orientation="vertical" @keydown="onTabKey($event, TABS)">
        <p class="rail-group">You</p>
        <button
          v-for="t in personal"
          :key="t.id"
          type="button"
          role="tab"
          class="rail-tab"
          :class="{ active: t.id === active.id }"
          :aria-selected="t.id === active.id"
          :tabindex="t.id === active.id ? 0 : -1"
          :data-tab="t.id"
          @click="go(t.id)"
        >
          <span class="rail-icon"><component :is="t.icon" :size="18" /></span>
          <span class="rail-text">
            <span class="rail-label">{{ t.label }}</span>
            <span class="rail-desc">{{ t.desc }}</span>
          </span>
        </button>
        <p class="rail-group">This server</p>
        <button
          v-for="t in server"
          :key="t.id"
          type="button"
          role="tab"
          class="rail-tab"
          :class="{ active: t.id === active.id }"
          :aria-selected="t.id === active.id"
          :tabindex="t.id === active.id ? 0 : -1"
          :data-tab="t.id"
          @click="go(t.id)"
        >
          <span class="rail-icon"><component :is="t.icon" :size="18" /></span>
          <span class="rail-text">
            <span class="rail-label">{{ t.label }}</span>
            <span class="rail-desc">{{ t.desc }}</span>
          </span>
        </button>
      </nav>

      <main class="s-content" role="tabpanel" :aria-label="active.label">
        <div class="panel-head">
          <h2>{{ active.label }}</h2>
          <p>{{ active.desc }}</p>
        </div>
        <div :key="active.id" class="panel-body">
          <component :is="active.panel" />
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.settings {
  container: settings / inline-size;
  --rail-width: 248px;
  max-width: 1320px;
  margin: 0 auto;
  padding: 0 var(--space-4) calc(var(--space-7) + var(--safe-bottom));
}
.s-header {
  margin: 0 calc(-1 * var(--space-4));
  padding: var(--space-4) var(--space-4) 0;
  border-bottom: 1px solid var(--border);
}
.s-title-row { display: flex; align-items: flex-end; justify-content: space-between; gap: var(--space-3); min-height: 52px; }
.s-title-row .eyebrow { margin: 0 0 2px; }
.s-title-row h1 {
  margin: 0;
  font-family: var(--font-reading);
  font-size: var(--fs-2xl);
  font-weight: 600;
  letter-spacing: -0.02em;
  line-height: 1.1;
}
.save-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px;
  margin-bottom: 4px;
  border-radius: 99px;
  font-size: var(--fs-xs);
  font-weight: 600;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-2);
  white-space: nowrap;
}
.save-pill.saved svg { color: var(--success); }
.save-pill.error { color: var(--danger); border-color: color-mix(in oklab, var(--danger) 35%, transparent); }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.save-enter-active, .save-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.save-enter-from { opacity: 0; transform: translateY(4px); }
.save-leave-to { opacity: 0; transform: translateY(-4px); }

.tab-strip {
  display: flex;
  gap: 4px;
  margin: var(--space-3) calc(-1 * var(--space-4)) 0;
  padding: 0 var(--space-4) var(--space-2);
  overflow-x: auto;
  scrollbar-width: none;
  scroll-snap-type: x proximity;
}
.tab-strip::-webkit-scrollbar { display: none; }
.strip-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex: none;
  height: 40px;
  padding: 0 14px;
  border: 1px solid transparent;
  border-radius: 99px;
  background: transparent;
  color: var(--text-2);
  font-size: var(--fs-sm);
  font-weight: 600;
  cursor: pointer;
  scroll-snap-align: center;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.strip-tab:hover { background: var(--surface-hover); color: var(--text); }
.strip-tab.active { background: var(--surface); color: var(--text); border-color: var(--border); box-shadow: var(--shadow-sm); }
.strip-tab.active svg { color: var(--accent); }

.s-layout { display: block; padding-top: var(--space-4); }
.rail { display: none; }
.panel-head { display: none; }
.s-content { min-width: 0; }

@media (min-width: 1024px) {
  .settings { padding: 0 var(--space-6) var(--space-8); }
}
@container settings (min-width: 860px) {
  .s-header { margin: 0; padding: var(--space-6) 0 var(--space-4); border-bottom: none; }
  .tab-strip { display: none; }
  .s-layout { display: grid; grid-template-columns: var(--rail-width) minmax(0, 1fr); gap: var(--space-6); padding-top: 0; align-items: start; }
  .rail {
    position: sticky;
    top: var(--space-4);
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .rail-group {
    margin: var(--space-4) 0 var(--space-1);
    padding: 0 var(--space-3);
    font-size: var(--fs-xs);
    font-weight: 650;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .rail-group:first-child { margin-top: 0; }
  .rail-tab {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-2) var(--space-3);
    min-height: 52px;
    border: 1px solid transparent;
    border-radius: var(--radius-md);
    background: transparent;
    text-align: left;
    cursor: pointer;
    color: var(--text);
    transition: background var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);
  }
  .rail-tab:hover { background: var(--surface-hover); }
  .rail-tab.active { background: var(--surface); border-color: var(--border); box-shadow: var(--shadow-sm); }
  .rail-icon {
    display: grid;
    place-items: center;
    flex: none;
    width: 34px;
    height: 34px;
    border-radius: var(--radius-sm);
    background: var(--surface-2);
    color: var(--text-2);
    border: 1px solid var(--border);
    transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
  }
  .rail-tab.active .rail-icon { background: var(--accent); color: var(--accent-contrast); border-color: transparent; }
  .rail-text { display: flex; flex-direction: column; min-width: 0; }
  .rail-label { font-weight: 600; font-size: var(--fs-md); }
  .rail-desc { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .panel-head { display: block; margin-bottom: var(--space-4); }
  .panel-head h2 { margin: 0; font-size: var(--fs-xl); font-weight: 650; letter-spacing: -0.015em; }
  .panel-head p { margin: 2px 0 0; color: var(--text-3); font-size: var(--fs-sm); }
}

.panel-body { animation: panel-in var(--dur-slow) var(--ease) both; }
@keyframes panel-in {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: none; }
}
</style>
