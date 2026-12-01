<script setup lang="ts">
// Round play/pause button with optional progress ring and buffering spinner. OWNED BY FE-POD.
import { computed } from 'vue'
import { Pause, Play } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    playing?: boolean
    loading?: boolean
    size?: number
    /** 0..1 — draws a progress ring around the button when > 0 */
    progress?: number
    variant?: 'solid' | 'soft' | 'contrast'
    label?: string
  }>(),
  { playing: false, loading: false, size: 44, progress: 0, variant: 'solid', label: '' },
)
defineEmits<{ click: [e: MouseEvent] }>()

const stroke = computed(() => Math.max(2, Math.round(props.size / 16)))
const r = computed(() => props.size / 2 - stroke.value / 2)
const circ = computed(() => 2 * Math.PI * r.value)
const iconSize = computed(() => Math.round(props.size * 0.42))
const showRing = computed(() => props.progress > 0 && props.progress < 1)
const aria = computed(() => props.label || (props.playing ? 'Pause' : 'Play'))
</script>

<template>
  <button
    type="button"
    class="play-btn"
    :class="[`v-${variant}`, { ring: showRing || loading, playing }]"
    :style="{ width: size + 'px', height: size + 'px' }"
    :aria-label="aria"
    :title="aria"
    @click="$emit('click', $event)"
  >
    <svg v-if="showRing || loading" class="ring-svg" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <circle class="ring-bg" :cx="size / 2" :cy="size / 2" :r="r" :stroke-width="stroke" />
      <circle
        v-if="!loading"
        class="ring-fg"
        :cx="size / 2"
        :cy="size / 2"
        :r="r"
        :stroke-width="stroke"
        :stroke-dasharray="circ"
        :stroke-dashoffset="circ * (1 - progress)"
      />
      <circle
        v-else
        class="ring-spin"
        :cx="size / 2"
        :cy="size / 2"
        :r="r"
        :stroke-width="stroke"
        :stroke-dasharray="`${circ * 0.28} ${circ}`"
      />
    </svg>
    <span class="face">
      <Pause v-if="playing" :size="iconSize" fill="currentColor" :stroke-width="0" />
      <Play v-else :size="iconSize" fill="currentColor" :stroke-width="0" class="play-ico" />
    </span>
  </button>
</template>

<style scoped>
.play-btn {
  position: relative; display: inline-grid; place-items: center; flex: none; padding: 0; border: none;
  border-radius: 50%; background: transparent; cursor: pointer; color: var(--accent-contrast);
  transition: transform var(--dur-fast) var(--ease);
  -webkit-tap-highlight-color: transparent;
}
.play-btn:active { transform: scale(0.92); }
.face {
  position: absolute; inset: 0; display: grid; place-items: center; border-radius: 50%;
  background: var(--accent); box-shadow: 0 2px 10px color-mix(in oklab, var(--accent) 35%, transparent);
  transition: background var(--dur-fast) var(--ease), inset var(--dur) var(--ease);
}
.play-btn:hover .face { background: color-mix(in oklab, var(--accent) 88%, black); }
.ring .face { inset: 4px; }
.v-soft { color: var(--accent); }
.v-soft .face { background: var(--accent-soft); box-shadow: none; }
.v-soft:hover .face { background: color-mix(in oklab, var(--accent) 22%, transparent); }
.v-contrast { color: var(--bg); }
.v-contrast .face { background: var(--text); box-shadow: var(--shadow-md); }
.v-contrast:hover .face { background: color-mix(in oklab, var(--text) 85%, var(--bg)); }
.play-ico { margin-left: 8%; }
.ring-svg { position: absolute; inset: 0; width: 100%; height: 100%; transform: rotate(-90deg); }
.ring-bg { fill: none; stroke: color-mix(in oklab, var(--text) 12%, transparent); }
.ring-fg { fill: none; stroke: var(--accent); stroke-linecap: round; transition: stroke-dashoffset var(--dur) var(--ease); }
.ring-spin { fill: none; stroke: var(--accent); stroke-linecap: round; transform-origin: center; animation: ring-spin 0.9s linear infinite; }
.v-contrast .ring-fg, .v-contrast .ring-spin { stroke: var(--text); }
@keyframes ring-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .ring-spin { animation-duration: 2.5s; } }
</style>
