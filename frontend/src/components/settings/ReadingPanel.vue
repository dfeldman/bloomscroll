<script setup lang="ts">
import { computed } from 'vue'
import { ArrowDownWideNarrow, ArrowUpNarrowWide, BookOpen, CalendarDays, Check, LayoutGrid, MousePointerClick, Rows3, Rss } from 'lucide-vue-next'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import type { GroupBy, ReadingSettings, ViewMode } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import SettingRow from './SettingRow.vue'
import SettingsCard from './SettingsCard.vue'
import { saveSettings } from './save'

const session = useSessionStore()
const r = computed(() => session.reading)
const patch = (p: Partial<ReadingSettings>) => saveSettings({ reading: p })

const views: { value: ViewMode; label: string; desc: string }[] = [
  { value: 'list', label: 'List', desc: 'Dense headlines' },
  { value: 'cards', label: 'Cards', desc: 'Art, title & excerpt' },
  { value: 'magazine', label: 'Magazine', desc: 'Big, editorial grid' },
  { value: 'continuous', label: 'Continuous', desc: 'Read full articles inline' },
]
</script>

<template>
  <div class="stack-lg">
    <SettingsCard :icon="LayoutGrid" title="Default view" description="How timelines open. You can still switch per view, and feeds remember their own choice.">
      <div class="views" role="radiogroup" aria-label="Default view">
        <button
          v-for="v in views"
          :key="v.value"
          type="button"
          role="radio"
          class="view"
          :class="{ active: r.default_view === v.value }"
          :aria-checked="r.default_view === v.value"
          @click="patch({ default_view: v.value })"
        >
          <span class="illus" :class="`il-${v.value}`" aria-hidden="true">
            <template v-if="v.value === 'list'">
              <span v-for="n in 5" :key="n" class="l-row"><i class="dot" /><i class="ln" /><i class="ln sm" /></span>
            </template>
            <template v-else-if="v.value === 'cards'">
              <span v-for="n in 3" :key="n" class="c-row"><i class="th" /><span class="c-txt"><i class="ln" /><i class="ln sm" /></span></span>
            </template>
            <template v-else-if="v.value === 'magazine'">
              <span class="m-hero"><i class="th" /><i class="ln" /></span>
              <span class="m-grid"><span v-for="n in 2" :key="n" class="m-cell"><i class="th" /><i class="ln sm" /></span></span>
            </template>
            <template v-else>
              <span class="ct"><i class="ln head" /><i class="ln" /><i class="ln" /><i class="ln sm" /><i class="sep" /><i class="ln head" /><i class="ln" /></span>
            </template>
          </span>
          <span class="view-text">
            <span class="view-name">{{ v.label }}</span>
            <span class="view-desc">{{ v.desc }}</span>
          </span>
          <span v-if="r.default_view === v.value" class="tick"><Check :size="12" :stroke-width="3" /></span>
        </button>
      </div>
    </SettingsCard>

    <SettingsCard :icon="BookOpen" title="Timeline">
      <SettingRow label="Hide read items" description="Only show what you haven’t read yet.">
        <ToggleSwitch :model-value="r.hide_read" aria-label="Hide read items" @update:model-value="patch({ hide_read: $event })" />
      </SettingRow>
      <SettingRow label="Group items" description="Section timelines by day, by feed, or show one continuous list.">
        <SegmentedControl
          :model-value="r.group_by"
          size="sm"
          aria-label="Group items"
          :options="[
            { value: 'date', label: 'By date', icon: CalendarDays },
            { value: 'feed', label: 'By feed', icon: Rss },
            { value: 'none', label: 'None', icon: Rows3 },
          ]"
          @update:model-value="patch({ group_by: $event as GroupBy })"
        />
      </SettingRow>
      <SettingRow label="Sort order">
        <SegmentedControl
          :model-value="r.sort"
          size="sm"
          aria-label="Sort order"
          :options="[
            { value: 'newest', label: 'Newest first', icon: ArrowDownWideNarrow },
            { value: 'oldest', label: 'Oldest first', icon: ArrowUpNarrowWide },
          ]"
          @update:model-value="patch({ sort: $event as 'newest' | 'oldest' })"
        />
      </SettingRow>
    </SettingsCard>

    <SettingsCard :icon="MousePointerClick" title="Marking as read">
      <SettingRow label="Mark read when opened" description="Opening an article marks it read.">
        <ToggleSwitch :model-value="r.mark_read_on_open" aria-label="Mark read when opened" @update:model-value="patch({ mark_read_on_open: $event })" />
      </SettingRow>
      <SettingRow label="Mark read on scroll" description="In continuous mode, items are marked read as they scroll past.">
        <ToggleSwitch :model-value="r.mark_read_on_scroll" aria-label="Mark read on scroll" @update:model-value="patch({ mark_read_on_scroll: $event })" />
      </SettingRow>
      <SettingRow label="Open links in a new tab" description="Original articles and links inside posts open in a new tab.">
        <ToggleSwitch :model-value="r.open_links_in_new_tab" aria-label="Open links in a new tab" @update:model-value="patch({ open_links_in_new_tab: $event })" />
      </SettingRow>
    </SettingsCard>
  </div>
</template>

<style scoped>
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); }
.views { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-3); }
@container settings (min-width: 1000px) { .views { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.view {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  text-align: left;
  cursor: pointer;
  color: var(--text);
  transition: border-color var(--dur-fast) var(--ease), transform var(--dur) var(--ease);
}
.view:hover { border-color: var(--border-strong); transform: translateY(-1px); }
.view.active { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); background: var(--accent-softer); }
.view-text { display: flex; flex-direction: column; padding: 0 var(--space-1) var(--space-1); }
.view-name { font-weight: 600; font-size: var(--fs-sm); }
.view-desc { font-size: var(--fs-xs); color: var(--text-3); }
.tick { position: absolute; top: 8px; right: 8px; display: grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; background: var(--accent); color: var(--accent-contrast); }

.illus {
  display: flex;
  flex-direction: column;
  gap: 5px;
  aspect-ratio: 4 / 3;
  padding: 10px;
  border-radius: var(--radius-sm);
  background: var(--bg);
  border: 1px solid var(--border);
  overflow: hidden;
}
.illus i { display: block; border-radius: 99px; }
.ln { height: 5px; background: color-mix(in oklab, var(--text-2) 35%, transparent); flex: 1; }
.ln.sm { flex: 0 0 30%; background: color-mix(in oklab, var(--text-3) 35%, transparent); }
.ln.head { height: 7px; background: color-mix(in oklab, var(--text) 55%, transparent); flex: none; width: 70%; }
.th { background: linear-gradient(140deg, var(--accent-soft), color-mix(in oklab, var(--accent) 30%, var(--surface-2))); border-radius: 3px !important; }
.dot { width: 5px; height: 5px; flex: none; background: var(--unread); }
.l-row { display: flex; align-items: center; gap: 5px; padding: 3px 0; border-bottom: 1px solid var(--border); }
.c-row { display: flex; gap: 6px; flex: 1; padding: 4px; border-radius: 4px; background: var(--surface); border: 1px solid var(--border); }
.c-row .th { width: 30%; flex: none; }
.c-txt { display: flex; flex-direction: column; justify-content: center; gap: 4px; flex: 1; }
.c-txt .ln { flex: none; }
.c-txt .ln.sm { width: 50%; }
.m-hero { display: flex; flex-direction: column; gap: 4px; flex: 1.3; }
.m-hero .th { flex: 1; }
.m-hero .ln { flex: none; width: 80%; height: 6px; background: color-mix(in oklab, var(--text) 50%, transparent); }
.m-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; flex: 1; }
.m-cell { display: flex; flex-direction: column; gap: 3px; }
.m-cell .th { flex: 1; }
.m-cell .ln.sm { flex: none; width: 70%; }
.ct { display: flex; flex-direction: column; gap: 4px; padding: 2px 10%; }
.ct .ln { flex: none; }
.ct .ln.sm { width: 50%; }
.sep { height: 1px; background: var(--border-strong); margin: 3px 0; border-radius: 0 !important; }
</style>
