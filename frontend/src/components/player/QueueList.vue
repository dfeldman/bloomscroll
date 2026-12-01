<script setup lang="ts">
// "Up Next" queue: drag (pointer) or up/down buttons to reorder, remove, play. OWNED BY FE-POD.
import { computed, ref } from 'vue'
import { ArrowDown, ArrowUp, GripVertical, ListMusic, Play, X } from 'lucide-vue-next'
import FeedArt from '@/components/ui/FeedArt.vue'
import type { ItemSummary } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { episodeArt, episodeColor, formatDuration, formatRemaining } from './format'

const player = usePlayerStore()

const totalLeft = computed(() =>
  player.queue.reduce((acc, q) => {
    const d = q.enclosure?.duration_seconds ?? 0
    return acc + Math.max(0, d - player.positionOf(q))
  }, 0),
)

// ---- pointer drag reorder
const dragIndex = ref<number | null>(null)
const overIndex = ref<number | null>(null)
const dragDy = ref(0)
let startY = 0
let rowH = 64

function onGripDown(e: PointerEvent, i: number) {
  if (e.button > 0) return
  const row = (e.currentTarget as HTMLElement).closest('li')
  rowH = row?.getBoundingClientRect().height || 64
  dragIndex.value = i
  overIndex.value = i
  startY = e.clientY
  dragDy.value = 0
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  e.preventDefault()
}
function onGripMove(e: PointerEvent) {
  if (dragIndex.value == null) return
  dragDy.value = e.clientY - startY
  const target = dragIndex.value + Math.round(dragDy.value / rowH)
  overIndex.value = Math.max(0, Math.min(player.queue.length - 1, target))
}
function onGripUp() {
  if (dragIndex.value != null && overIndex.value != null) player.moveInQueue(dragIndex.value, overIndex.value)
  dragIndex.value = null
  overIndex.value = null
  dragDy.value = 0
}
function rowStyle(i: number) {
  const d = dragIndex.value
  const o = overIndex.value
  if (d == null || o == null) return undefined
  if (i === d) return { transform: `translateY(${dragDy.value}px)`, zIndex: 2, transition: 'none' }
  if (d < o && i > d && i <= o) return { transform: `translateY(-${rowH}px)` }
  if (d > o && i < d && i >= o) return { transform: `translateY(${rowH}px)` }
  return undefined
}
function playItem(q: ItemSummary) {
  player.play(q)
}
</script>

<template>
  <div class="queue">
    <div v-if="player.queue.length" class="q-head">
      <span class="q-meta">{{ player.queue.length }} episode{{ player.queue.length === 1 ? '' : 's' }}<template v-if="totalLeft"> · {{ formatDuration(totalLeft) }}</template></span>
      <button class="btn btn-ghost btn-sm" type="button" @click="player.clearQueue()">Clear</button>
    </div>
    <ol v-if="player.queue.length" class="q-list">
      <li
        v-for="(q, i) in player.queue"
        :key="q.id"
        class="q-row"
        :class="{ dragging: dragIndex === i }"
        :style="rowStyle(i)"
      >
        <button
          class="grip"
          type="button"
          aria-label="Drag to reorder"
          @pointerdown="onGripDown($event, i)"
          @pointermove="onGripMove"
          @pointerup="onGripUp"
          @pointercancel="onGripUp"
        >
          <GripVertical :size="16" />
        </button>
        <button class="q-main" type="button" :title="`Play ${q.title}`" @click="playItem(q as ItemSummary)">
          <span class="q-art">
            <FeedArt :src="episodeArt(q)" :title="q.feed_title" :color="episodeColor(q)" :size="44" rounded="sm" />
            <span class="q-play"><Play :size="16" fill="currentColor" :stroke-width="0" /></span>
          </span>
          <span class="q-text">
            <span class="q-title">{{ q.title || 'Untitled episode' }}</span>
            <span class="q-sub">
              {{ q.feed_title }}
              <template v-if="q.enclosure?.duration_seconds"> · {{ player.positionOf(q) > 0 ? formatRemaining(player.positionOf(q), q.enclosure.duration_seconds) : formatDuration(q.enclosure.duration_seconds) }}</template>
            </span>
          </span>
        </button>
        <div class="q-actions">
          <button class="icon-btn sm" type="button" aria-label="Move up" :disabled="i === 0" @click="player.moveInQueue(i, i - 1)"><ArrowUp :size="16" /></button>
          <button class="icon-btn sm" type="button" aria-label="Move down" :disabled="i === player.queue.length - 1" @click="player.moveInQueue(i, i + 1)"><ArrowDown :size="16" /></button>
          <button class="icon-btn sm" type="button" aria-label="Remove from Up Next" @click="player.removeFromQueue(q.id)"><X :size="16" /></button>
        </div>
      </li>
    </ol>
    <div v-else class="q-empty">
      <span class="q-empty-ico"><ListMusic :size="22" /></span>
      <p><strong>Your queue is empty</strong></p>
      <p class="muted">Add episodes with the “Up next” button and they’ll play here automatically.</p>
    </div>
  </div>
</template>

<style scoped>
.q-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--space-2); }
.q-meta { font-size: var(--fs-xs); color: var(--text-3); font-variant-numeric: tabular-nums; }
.q-list { list-style: none; margin: 0; padding: 0; position: relative; }
.q-row {
  position: relative; display: flex; align-items: center; gap: var(--space-1);
  padding: var(--space-1) 0; border-radius: var(--radius-md);
  transition: transform var(--dur) var(--ease), background var(--dur-fast) var(--ease);
}
.q-row:hover { background: color-mix(in oklab, var(--text) 4%, transparent); }
.q-row.dragging { background: var(--surface); box-shadow: var(--shadow-lg); }
.grip {
  display: grid; place-items: center; width: 28px; height: 44px; flex: none; padding: 0; border: none; background: none;
  color: var(--text-3); cursor: grab; touch-action: none; border-radius: var(--radius-sm);
}
.grip:active { cursor: grabbing; }
.q-main {
  flex: 1; min-width: 0; display: flex; align-items: center; gap: var(--space-3); padding: 0;
  border: none; background: none; color: inherit; text-align: left; cursor: pointer;
}
.q-art { position: relative; display: grid; flex: none; }
.q-play {
  position: absolute; inset: 0; display: grid; place-items: center; border-radius: var(--radius-sm);
  background: color-mix(in oklab, var(--bg) 55%, transparent); color: var(--text); opacity: 0;
  transition: opacity var(--dur-fast) var(--ease);
}
.q-main:hover .q-play, .q-main:focus-visible .q-play { opacity: 1; }
.q-text { min-width: 0; display: flex; flex-direction: column; }
.q-title { font-size: var(--fs-sm); font-weight: 600; color: var(--text); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; line-height: 1.3; }
.q-sub { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }
.q-actions { display: flex; flex: none; }
.icon-btn.sm { width: 32px; height: 40px; }
.icon-btn:disabled { opacity: 0.3; cursor: default; }
@media (max-width: 480px) {
  .q-actions .icon-btn.sm:not(:last-child) { display: none; }
}
.q-empty { display: flex; flex-direction: column; align-items: center; text-align: center; padding: var(--space-6) var(--space-4); gap: var(--space-1); }
.q-empty p { margin: 0; font-size: var(--fs-sm); max-width: 34ch; }
.q-empty-ico { width: 48px; height: 48px; border-radius: 50%; display: grid; place-items: center; background: var(--accent-soft); color: var(--accent); margin-bottom: var(--space-2); }
</style>
