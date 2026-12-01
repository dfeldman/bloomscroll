<script setup lang="ts">
import { computed } from 'vue'
import { CheckCheck, Gauge, Rewind } from 'lucide-vue-next'
import RangeSlider from '@/components/ui/RangeSlider.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import type { PodcastSettings } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import SettingRow from './SettingRow.vue'
import SettingsCard from './SettingsCard.vue'
import { saveSettings, saveSettingsDebounced } from './save'

const session = useSessionStore()
const p = computed(() => session.podcast)
const patch = (x: Partial<PodcastSettings>) => saveSettings({ podcast: x })

const backOptions = [5, 10, 15, 30].map((v) => ({ value: v, label: `${v}s` }))
const fwdOptions = [10, 15, 30, 45, 60].map((v) => ({ value: v, label: `${v}s` }))
const presets = [0.8, 1, 1.2, 1.5, 1.75, 2]
const fmtRate = (v: number) => `${+v.toFixed(2)}×`
</script>

<template>
  <div class="stack-lg">
    <SettingsCard :icon="Gauge" title="Playback speed" description="Default speed for new episodes. You can change it any time from the player.">
      <RangeSlider
        :model-value="p.playback_rate"
        :min="0.5"
        :max="3"
        :step="0.05"
        label="Speed"
        :ticks="[1, 1.5, 2]"
        :format="fmtRate"
        @update:model-value="saveSettingsDebounced('podcast.rate', { podcast: { playback_rate: Math.round($event * 100) / 100 } })"
      />
      <div class="presets">
        <button
          v-for="r in presets"
          :key="r"
          type="button"
          class="chip"
          :class="{ 'chip-active': Math.abs(p.playback_rate - r) < 0.001 }"
          @click="patch({ playback_rate: r })"
        >
          {{ fmtRate(r) }}
        </button>
      </div>
    </SettingsCard>

    <SettingsCard :icon="Rewind" title="Skip buttons">
      <SettingRow label="Skip back">
        <SegmentedControl :model-value="p.skip_back_seconds" :options="backOptions" size="sm" aria-label="Skip back seconds" @update:model-value="patch({ skip_back_seconds: $event })" />
      </SettingRow>
      <SettingRow label="Skip forward">
        <SegmentedControl :model-value="p.skip_forward_seconds" :options="fwdOptions" size="sm" aria-label="Skip forward seconds" @update:model-value="patch({ skip_forward_seconds: $event })" />
      </SettingRow>
    </SettingsCard>

    <SettingsCard :icon="CheckCheck" title="Finishing episodes">
      <SettingRow label="Mark played automatically" description="Episodes are marked played when they finish.">
        <ToggleSwitch :model-value="p.auto_mark_played" aria-label="Mark played automatically" @update:model-value="patch({ auto_mark_played: $event })" />
      </SettingRow>
    </SettingsCard>
  </div>
</template>

<style scoped>
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); }
.presets { display: flex; flex-wrap: wrap; gap: 6px; margin-top: var(--space-3); }
.presets .chip { font-variant-numeric: tabular-nums; height: 34px; min-width: 52px; justify-content: center; }
</style>
