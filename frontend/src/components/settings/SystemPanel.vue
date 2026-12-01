<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Activity, Archive, Database, HardDrive, Newspaper, RefreshCw, Rss, ServerCrash, Timer, Trash2, Users } from 'lucide-vue-next'
import EmptyState from '@/components/ui/EmptyState.vue'
import RangeSlider from '@/components/ui/RangeSlider.vue'
import Spinner from '@/components/ui/Spinner.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { api } from '@/api/client'
import type { SystemStatus } from '@/api/types'
import { useUiStore } from '@/stores/ui'
import SettingRow from './SettingRow.vue'
import SettingsCard from './SettingsCard.vue'
import { formatNumber, humanBytes, relativeTime } from './save'
import { loadSystemSettings, patchSystem, patchSystemDebounced, systemError, systemLoading, systemSettings } from './systemSettings'

const ui = useUiStore()
const status = ref<SystemStatus | null>(null)
const statusError = ref<string | null>(null)
const statusLoading = ref(false)
const refreshing = ref(false)
const expiring = ref(false)

async function loadStatus() {
  statusLoading.value = true
  statusError.value = null
  try {
    status.value = await api.system.status()
  } catch (e) {
    statusError.value = (e as Error).message || 'Server unreachable'
  } finally {
    statusLoading.value = false
  }
}

onMounted(() => {
  void loadSystemSettings(true)
  void loadStatus()
})

const s = computed(() => systemSettings.value)

const intervals = [
  { v: 15, l: 'Every 15 minutes' },
  { v: 30, l: 'Every 30 minutes' },
  { v: 60, l: 'Every hour' },
  { v: 120, l: 'Every 2 hours' },
  { v: 240, l: 'Every 4 hours' },
  { v: 360, l: 'Every 6 hours' },
  { v: 720, l: 'Every 12 hours' },
  { v: 1440, l: 'Once a day' },
]
const intervalOptions = computed(() => {
  const cur = s.value?.default_fetch_interval_minutes
  if (cur && !intervals.some((i) => i.v === cur)) return [...intervals, { v: cur, l: `Every ${cur} minutes` }].sort((a, b) => a.v - b.v)
  return intervals
})

function commitNumber(key: 'retention_days' | 'min_items_per_feed', e: Event) {
  const el = e.target as HTMLInputElement
  const n = Math.max(0, Math.round(Number(el.value)))
  if (!Number.isFinite(n)) {
    el.value = String(s.value?.[key] ?? 0)
    return
  }
  el.value = String(n)
  if (n !== s.value?.[key]) void patchSystem({ [key]: n })
}

async function refreshAll() {
  refreshing.value = true
  try {
    const r = await api.system.refreshAll()
    ui.toast(`Refreshing ${r.queued} feed${r.queued === 1 ? '' : 's'} in the background`, 'success')
    setTimeout(loadStatus, 4000)
  } catch (e) {
    ui.toast((e as Error).message || 'Could not start refresh', 'error')
  } finally {
    refreshing.value = false
  }
}

async function runExpiry() {
  expiring.value = true
  try {
    const r = await api.system.expire()
    ui.toast(r.deleted ? `Expired ${formatNumber(r.deleted)} old item${r.deleted === 1 ? '' : 's'}` : 'Nothing to expire — all tidy', 'success')
    void loadStatus()
  } catch (e) {
    ui.toast((e as Error).message || 'Expiry failed', 'error')
  } finally {
    expiring.value = false
  }
}
</script>

<template>
  <div class="stack-lg">
    <SettingsCard :icon="Activity" title="Status" description="How this BloomScroll server is doing.">
      <template #actions>
        <button type="button" class="icon-btn" aria-label="Reload status" title="Reload" @click="loadStatus">
          <RefreshCw :size="16" :class="{ spin: statusLoading }" />
        </button>
      </template>
      <div v-if="statusLoading && !status" class="center"><Spinner :size="22" /></div>
      <EmptyState v-else-if="statusError && !status" :icon="ServerCrash" title="Server unreachable" :message="statusError">
        <button type="button" class="btn btn-sm" @click="loadStatus"><RefreshCw :size="14" /> Try again</button>
      </EmptyState>
      <template v-else-if="status">
        <div class="sched" :class="{ on: status.scheduler_running }">
          <span class="pulse" />
          <span class="sched-text">
            <strong>{{ status.scheduler_running ? 'Scheduler running' : 'Scheduler stopped' }}</strong>
            <span class="muted">
              Next refresh {{ status.next_refresh_at ? relativeTime(status.next_refresh_at).toLowerCase() : '—' }} · v{{ status.version }}
            </span>
          </span>
        </div>
        <div class="stats">
          <div class="stat"><Rss :size="16" /><span class="num">{{ formatNumber(status.feeds_total) }}</span><span class="lbl">Feeds</span></div>
          <div class="stat"><Newspaper :size="16" /><span class="num">{{ formatNumber(status.items_total) }}</span><span class="lbl">Items</span></div>
          <div class="stat"><Users :size="16" /><span class="num">{{ formatNumber(status.users_total) }}</span><span class="lbl">People</span></div>
          <div class="stat"><Database :size="16" /><span class="num">{{ humanBytes(status.db_bytes) }}</span><span class="lbl">Database</span></div>
          <div class="stat"><HardDrive :size="16" /><span class="num">{{ humanBytes(status.media_bytes) }}</span><span class="lbl">Media cache</span></div>
          <div class="stat"><Timer :size="16" /><span class="num sm">{{ relativeTime(status.last_refresh_at) }}</span><span class="lbl">Last refresh</span></div>
          <div class="stat"><Archive :size="16" /><span class="num sm">{{ relativeTime(status.last_expiry_at) }}</span><span class="lbl">Last expiry</span></div>
        </div>
      </template>
      <div class="ops">
        <button type="button" class="btn" :disabled="refreshing" @click="refreshAll">
          <Spinner v-if="refreshing" :size="14" /><RefreshCw v-else :size="16" /> Refresh all now
        </button>
        <button type="button" class="btn" :disabled="expiring" @click="runExpiry">
          <Spinner v-if="expiring" :size="14" /><Trash2 v-else :size="16" /> Run expiry now
        </button>
      </div>
    </SettingsCard>

    <div v-if="systemLoading && !s" class="center card"><Spinner :size="22" /></div>
    <EmptyState v-else-if="systemError && !s" :icon="ServerCrash" title="Couldn’t load server settings" :message="systemError">
      <button type="button" class="btn btn-sm" @click="loadSystemSettings(true)"><RefreshCw :size="14" /> Try again</button>
    </EmptyState>

    <template v-else-if="s">
      <SettingsCard :icon="RefreshCw" title="Fetching" description="Applies to every feed unless a feed sets its own interval.">
        <SettingRow label="Check feeds" for-id="sys-interval">
          <select
            id="sys-interval"
            class="select compact"
            :value="s.default_fetch_interval_minutes"
            @change="patchSystem({ default_fetch_interval_minutes: Number(($event.target as HTMLSelectElement).value) })"
          >
            <option v-for="o in intervalOptions" :key="o.v" :value="o.v">{{ o.l }}</option>
          </select>
        </SettingRow>
        <SettingRow label="Parallel fetches" description="How many feeds are downloaded at the same time." stacked>
          <RangeSlider
            :model-value="s.max_concurrent_fetches"
            :min="1"
            :max="16"
            :step="1"
            :ticks="[4]"
            :format="(v: number) => `${v} at once`"
            @update:model-value="patchSystemDebounced('max_concurrent_fetches', $event)"
          />
        </SettingRow>
      </SettingsCard>

      <SettingsCard :icon="Archive" title="Retention" description="Old items are cleaned up automatically. Starred items and episodes in progress are always kept.">
        <SettingRow label="Keep items for" description="0 keeps everything forever." for-id="sys-retention">
          <div class="num-field">
            <input
              id="sys-retention"
              class="input"
              type="number"
              min="0"
              inputmode="numeric"
              :value="s.retention_days"
              @change="commitNumber('retention_days', $event)"
            />
            <span class="suffix">{{ s.retention_days === 0 ? 'forever' : 'days' }}</span>
          </div>
        </SettingRow>
        <SettingRow label="Always keep per feed" description="The newest items of each feed are never expired." for-id="sys-min">
          <div class="num-field">
            <input
              id="sys-min"
              class="input"
              type="number"
              min="0"
              inputmode="numeric"
              :value="s.min_items_per_feed"
              @change="commitNumber('min_items_per_feed', $event)"
            />
            <span class="suffix">items</span>
          </div>
        </SettingRow>
        <SettingRow label="Expire unread items" description="When off, unread items are kept until someone reads them.">
          <ToggleSwitch :model-value="s.expire_unread" aria-label="Expire unread items" @update:model-value="patchSystem({ expire_unread: $event })" />
        </SettingRow>
      </SettingsCard>
    </template>
  </div>
</template>

<style scoped>
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); }
.center { display: grid; place-items: center; padding: var(--space-6); }
.sched {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px solid var(--border);
}
.sched-text { display: flex; flex-direction: column; font-size: var(--fs-sm); }
.sched-text .muted { font-size: var(--fs-xs); }
.pulse { position: relative; width: 10px; height: 10px; border-radius: 50%; background: var(--text-3); flex: none; margin: 0 4px; }
.sched.on .pulse { background: var(--success); }
.sched.on .pulse::after {
  content: '';
  position: absolute;
  inset: -4px;
  border-radius: 50%;
  border: 2px solid var(--success);
  opacity: 0;
  animation: ping 2s var(--ease) infinite;
}
:root[data-reduce-motion] .sched.on .pulse::after { animation: none; }
@keyframes ping {
  0% { transform: scale(0.6); opacity: 0.7; }
  100% { transform: scale(1.6); opacity: 0; }
}
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
  gap: var(--space-2);
  margin-top: var(--space-3);
}
.stat {
  display: grid;
  grid-template-columns: auto 1fr;
  grid-template-rows: auto auto;
  column-gap: var(--space-2);
  align-items: center;
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px solid var(--border);
}
.stat svg { grid-row: span 2; color: var(--text-3); }
.num { font-size: var(--fs-lg); font-weight: 650; font-variant-numeric: tabular-nums; letter-spacing: -0.01em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.num.sm { font-size: var(--fs-md); }
.lbl { font-size: var(--fs-xs); color: var(--text-3); }
.ops { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-4); }
.select.compact { width: auto; min-width: 190px; }
.num-field { display: flex; align-items: center; gap: var(--space-2); }
.num-field .input { width: 96px; font-variant-numeric: tabular-nums; }
.suffix { font-size: var(--fs-sm); color: var(--text-3); min-width: 48px; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
