<script setup lang="ts">
// One subscription in the Manage → Feeds list (list row or grid card).
import { computed } from 'vue'
import { Check, CheckCheck, CircleAlert, Pencil, Podcast, RefreshCw, Rss, Trash2 } from 'lucide-vue-next'
import type { Collection, Subscription } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import Spinner from '@/components/ui/Spinner.vue'
import ActionMenu, { type MenuItem } from './ui/ActionMenu.vue'
import CollectionChip from './ui/CollectionChip.vue'
import { formatLabel, hostOf, relativeTime } from './util'

const props = defineProps<{
  sub: Subscription
  collections: Collection[]
  unread: number
  layout: 'list' | 'grid'
  selected: boolean
  selecting: boolean
  refreshing: boolean
  now: number
}>()
const emit = defineEmits<{
  toggle: []
  edit: []
  refresh: []
  markRead: []
  unsubscribe: []
}>()

const host = computed(() => hostOf(props.sub.site_url || props.sub.url))
const menu = computed<MenuItem[]>(() => [
  { label: 'Edit…', icon: Pencil, run: () => emit('edit') },
  { label: 'Refresh now', icon: RefreshCw, run: () => emit('refresh'), disabled: props.refreshing },
  { label: 'Mark all as read', icon: CheckCheck, run: () => emit('markRead'), disabled: props.unread === 0 },
  { label: 'Unsubscribe…', icon: Trash2, danger: true, run: () => emit('unsubscribe') },
])
const hasError = computed(() => !!props.sub.last_error)

function onRowClick() {
  if (props.selecting) emit('toggle')
  else emit('edit')
}
</script>

<template>
  <article
    class="fi"
    :class="[layout, { selected, err: hasError, selecting }]"
    :style="{ '--tint': sub.image_color || 'var(--text-3)' }"
    @click="onRowClick"
  >
    <button
      type="button"
      class="check"
      role="checkbox"
      :aria-checked="selected"
      :aria-label="`Select ${sub.title}`"
      @click.stop="emit('toggle')"
    >
      <Check v-if="selected" :size="13" :stroke-width="3" />
    </button>

    <div class="art">
      <FeedArt :src="sub.image_url" :title="sub.title" :color="sub.image_color" :size="layout === 'grid' ? 64 : 48" :rounded="sub.kind === 'podcast' ? 'md' : 'md'" />
      <span v-if="hasError" class="err-dot" title="Fetch error"><CircleAlert :size="12" :stroke-width="2.6" /></span>
    </div>

    <div class="main">
      <div class="title-row">
        <h3 class="title">{{ sub.title }}</h3>
      </div>
      <div class="meta">
        <span class="kind" :title="sub.kind === 'podcast' ? 'Podcast' : 'Articles'">
          <component :is="sub.kind === 'podcast' ? Podcast : Rss" :size="12" />
        </span>
        <span class="host">{{ host }}</span>
        <span v-if="formatLabel(sub.format)" class="dot">·</span>
        <span v-if="formatLabel(sub.format)" class="fmt">{{ formatLabel(sub.format) }}</span>
      </div>
      <p v-if="hasError" class="err-msg" :title="sub.last_error ?? ''">{{ sub.last_error }}</p>
      <div v-if="collections.length" class="chips">
        <CollectionChip v-for="c in collections" :key="c.id" :collection="c" />
      </div>
    </div>

    <div class="stats">
      <span class="unread" :class="{ zero: unread === 0 }">
        <span v-if="unread > 0" class="udot" />{{ unread.toLocaleString() }}<span class="of"> / {{ sub.total_count.toLocaleString() }}</span>
      </span>
      <span class="updated" :title="sub.last_success_at ?? ''">{{ relativeTime(sub.last_success_at || sub.last_fetched_at, now) }}</span>
    </div>

    <div class="actions" @click.stop>
      <button type="button" class="icon-btn quick" :aria-label="`Refresh ${sub.title}`" :disabled="refreshing" title="Refresh" @click="emit('refresh')">
        <Spinner v-if="refreshing" :size="16" />
        <RefreshCw v-else :size="17" />
      </button>
      <button type="button" class="icon-btn quick" :aria-label="`Mark ${sub.title} read`" :disabled="unread === 0" title="Mark all as read" @click="emit('markRead')">
        <CheckCheck :size="17" />
      </button>
      <button type="button" class="icon-btn quick" :aria-label="`Edit ${sub.title}`" title="Edit" @click="emit('edit')">
        <Pencil :size="16" />
      </button>
      <ActionMenu :items="menu" :label="`More actions for ${sub.title}`" :title="sub.title" />
    </div>
  </article>
</template>

<style scoped>
.fi {
  position: relative; display: grid; align-items: center; cursor: pointer;
  background: var(--surface); transition: background var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);
}

/* ---------- list ---------- */
.fi.list {
  grid-template-columns: auto auto minmax(0, 1fr) auto auto; gap: var(--space-3);
  padding: var(--space-3) var(--space-3) var(--space-3) var(--space-2);
  border-bottom: 1px solid var(--border);
}
.fi.list:hover { background: var(--surface-hover); }
.fi.list.selected { background: var(--accent-softer); }

/* ---------- grid ---------- */
.fi.grid {
  grid-template-columns: 1fr auto; grid-template-rows: auto 1fr auto; grid-template-areas: 'art actions' 'main main' 'stats stats';
  gap: var(--space-3); padding: var(--space-4); border: 1px solid var(--border); border-radius: var(--radius-lg);
  background: linear-gradient(180deg, color-mix(in oklab, var(--tint) 14%, var(--surface)) 0%, var(--surface) 46%);
  box-shadow: var(--shadow-sm); align-items: start;
}
.fi.grid:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); }
.fi.grid.selected { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent), var(--shadow-md); }
.fi.grid .art { grid-area: art; justify-self: start; }
.fi.grid .main { grid-area: main; }
.fi.grid .stats { grid-area: stats; flex-direction: row; justify-content: space-between; align-items: center; padding-top: var(--space-3); border-top: 1px solid var(--border); }
.fi.grid .actions { grid-area: actions; }
.fi.grid .check { position: absolute; top: 10px; left: 10px; z-index: 2; }
.fi.grid .title { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; font-size: var(--fs-lg); }
.fi.grid .quick { display: none; }

/* ---------- shared ---------- */
.check {
  width: 22px; height: 22px; flex: none; display: grid; place-items: center; padding: 0; cursor: pointer;
  border: 1.5px solid var(--border-strong); border-radius: 7px; background: var(--surface); color: var(--accent-contrast);
  opacity: 0; transition: opacity var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.fi:hover .check, .fi.selecting .check, .check:focus-visible { opacity: 1; }
.fi.selected .check { background: var(--accent); border-color: var(--accent); opacity: 1; }
.art { position: relative; line-height: 0; }
.err-dot { position: absolute; right: -5px; bottom: -5px; width: 20px; height: 20px; border-radius: 50%; display: grid; place-items: center; background: var(--danger); color: var(--accent-contrast); border: 2px solid var(--surface); }
.main { min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.title { margin: 0; font-size: var(--fs-md); font-weight: 620; line-height: 1.3; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.meta { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: var(--fs-xs); color: var(--text-3); }
.kind { display: inline-grid; place-items: center; width: 18px; height: 18px; border-radius: 5px; background: var(--surface-2); color: var(--text-2); flex: none; }
.host { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fmt { font-weight: 600; letter-spacing: 0.02em; }
.err-msg { margin: 2px 0 0; font-size: var(--fs-xs); color: var(--danger); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chips { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.stats { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; font-variant-numeric: tabular-nums; }
.unread { display: inline-flex; align-items: center; gap: 6px; font-size: var(--fs-sm); font-weight: 650; color: var(--text); }
.unread.zero { color: var(--text-3); font-weight: 500; }
.udot { width: 7px; height: 7px; border-radius: 50%; background: var(--unread); }
.of { color: var(--text-3); font-weight: 450; }
.updated { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; }
.actions { display: flex; align-items: center; gap: 0; }
.quick { opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
.fi:hover .quick, .quick:focus-visible { opacity: 1; }
.quick:disabled { opacity: 0 !important; pointer-events: none; }
.fi:hover .quick:disabled { opacity: 0.35 !important; }

@media (hover: none) {
  /* touch: checkboxes only in explicit selection mode (they'd otherwise sit on top of the artwork) */
  .fi.selecting .check { opacity: 1; }
  .fi:not(.selecting) .check { display: none; }
  .quick { display: none; }
}
/* phones: compact two-up grid cards */
@media (max-width: 640px) {
  .fi.grid { padding: var(--space-3); gap: var(--space-2); }
  .fi.grid .title { font-size: var(--fs-md); }
  .fi.grid .art :deep(.feed-art) { width: 52px !important; height: 52px !important; }
  .fi.grid .meta .dot, .fi.grid .meta .fmt { display: none; }
  .fi.grid .stats { padding-top: var(--space-2); flex-wrap: wrap; gap: 2px var(--space-2); }
  .fi.grid .actions { margin: -6px -6px 0 0; }
}
@media (max-width: 720px) {
  .fi.list { grid-template-columns: auto auto minmax(0, 1fr) auto; grid-template-areas: 'check art main actions' 'check art stats actions'; row-gap: 2px; }
  .fi.list .check { grid-area: check; }
  .fi.list .art { grid-area: art; align-self: start; }
  .fi.list .main { grid-area: main; }
  .fi.list .stats { grid-area: stats; flex-direction: row; justify-content: flex-start; gap: var(--space-3); }
  .fi.list .actions { grid-area: actions; }
  .fi.list .quick { display: none; }
  .fi.list:not(.selecting) .check { display: none; }
  .fi.list:not(.selecting) { grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: 'art main actions' 'art stats actions'; }
}
</style>
