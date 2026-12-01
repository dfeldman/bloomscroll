<script setup lang="ts">
// Scrubbable progress bar with buffered range, hover preview and keyboard support. OWNED BY FE-POD.
import { computed, ref } from 'vue'
import { formatClock } from './format'

const props = withDefaults(
  defineProps<{ position: number; duration: number; buffered?: number; variant?: 'line' | 'full'; label?: string }>(),
  { buffered: 0, variant: 'full', label: 'Seek' },
)
const emit = defineEmits<{ seek: [seconds: number] }>()

const track = ref<HTMLElement | null>(null)
const dragging = ref(false)
const dragFrac = ref(0)
const hoverFrac = ref<number | null>(null)

const hasDuration = computed(() => props.duration > 0 && Number.isFinite(props.duration))
const frac = computed(() => {
  if (dragging.value) return dragFrac.value
  return hasDuration.value ? Math.min(1, Math.max(0, props.position / props.duration)) : 0
})
const bufFrac = computed(() => (hasDuration.value ? Math.min(1, props.buffered / props.duration) : 0))
const previewFrac = computed(() => (dragging.value ? dragFrac.value : hoverFrac.value))

function fracFromEvent(e: PointerEvent): number {
  const el = track.value
  if (!el) return 0
  const r = el.getBoundingClientRect()
  return Math.min(1, Math.max(0, (e.clientX - r.left) / r.width))
}

function onDown(e: PointerEvent) {
  if (!hasDuration.value || e.button > 0) return
  dragging.value = true
  dragFrac.value = fracFromEvent(e)
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  e.preventDefault()
}
function onMove(e: PointerEvent) {
  if (!hasDuration.value) return
  const f = fracFromEvent(e)
  if (dragging.value) dragFrac.value = f
  else if (e.pointerType === 'mouse') hoverFrac.value = f
}
function onUp(e: PointerEvent) {
  if (!dragging.value) return
  dragFrac.value = fracFromEvent(e)
  dragging.value = false
  emit('seek', dragFrac.value * props.duration)
}
function onCancel() {
  dragging.value = false
}
function onKey(e: KeyboardEvent) {
  if (!hasDuration.value) return
  const step = e.shiftKey ? 30 : 5
  let t: number | null = null
  if (e.key === 'ArrowRight' || e.key === 'ArrowUp') t = props.position + step
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') t = props.position - step
  else if (e.key === 'Home') t = 0
  else if (e.key === 'End') t = props.duration - 1
  else if (e.key === 'PageUp') t = props.position + 60
  else if (e.key === 'PageDown') t = props.position - 60
  if (t == null) return
  e.preventDefault()
  emit('seek', Math.max(0, Math.min(props.duration, t)))
}
</script>

<template>
  <div
    ref="track"
    class="scrubber"
    :class="[`v-${variant}`, { dragging, disabled: !hasDuration }]"
    role="slider"
    tabindex="0"
    :aria-label="label"
    :aria-valuemin="0"
    :aria-valuemax="Math.round(duration) || 0"
    :aria-valuenow="Math.round(position)"
    :aria-valuetext="`${formatClock(position)} of ${formatClock(duration)}`"
    @pointerdown="onDown"
    @pointermove="onMove"
    @pointerup="onUp"
    @pointercancel="onCancel"
    @pointerleave="hoverFrac = null"
    @keydown="onKey"
  >
    <div class="rail">
      <div class="buf" :style="{ transform: `scaleX(${bufFrac})` }" />
      <div v-if="hoverFrac != null && !dragging" class="hover" :style="{ transform: `scaleX(${hoverFrac})` }" />
      <div class="fill" :style="{ transform: `scaleX(${frac})` }" />
    </div>
    <div v-if="variant === 'full'" class="thumb" :style="{ left: `${frac * 100}%` }" />
    <div v-if="previewFrac != null && hasDuration" class="tip" :style="{ left: `${previewFrac * 100}%` }">
      {{ formatClock(previewFrac * duration) }}
    </div>
  </div>
</template>

<style scoped>
.scrubber {
  position: relative; cursor: pointer; touch-action: none; user-select: none; -webkit-user-select: none;
  --rail-h: 6px; --fill: var(--accent);
}
.scrubber.disabled { cursor: default; }
.v-full { height: 28px; display: flex; align-items: center; }
.v-line { height: 14px; display: flex; align-items: flex-start; --rail-h: 3px; }
.rail {
  position: relative; width: 100%; height: var(--rail-h); border-radius: 999px; overflow: hidden;
  background: color-mix(in oklab, var(--text) 12%, transparent);
  transition: height var(--dur-fast) var(--ease);
}
.v-line .rail { border-radius: 0; background: color-mix(in oklab, var(--text) 8%, transparent); }
.v-line:hover .rail, .v-line.dragging .rail { height: 6px; }
.v-full:hover .rail, .v-full.dragging .rail { height: 8px; }
.buf, .fill, .hover { position: absolute; inset: 0; transform-origin: left center; }
.buf { background: color-mix(in oklab, var(--text) 12%, transparent); transition: transform var(--dur) linear; }
.hover { background: color-mix(in oklab, var(--text) 14%, transparent); }
.fill { background: var(--fill); border-radius: inherit; }
.thumb {
  position: absolute; top: 50%; width: 16px; height: 16px; margin: -8px 0 0 -8px; border-radius: 50%;
  background: var(--surface); border: 2px solid var(--fill); box-shadow: var(--shadow-md);
  transform: scale(0.75); transition: transform var(--dur-fast) var(--ease);
  pointer-events: none;
}
.v-full:hover .thumb, .v-full:focus-visible .thumb, .v-full.dragging .thumb { transform: scale(1.1); }
.tip {
  position: absolute; bottom: calc(100% + 4px); transform: translateX(-50%);
  padding: 2px 8px; border-radius: var(--radius-sm); background: var(--text); color: var(--bg);
  font-size: var(--fs-xs); font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; pointer-events: none;
  box-shadow: var(--shadow-md);
}
.v-line .tip { bottom: auto; top: 12px; }
.scrubber:focus-visible { box-shadow: none; }
.scrubber:focus-visible .rail { box-shadow: var(--focus-ring); }
</style>
