<script setup lang="ts" generic="T extends string | number">
/**
 * SegmentedControl — pill group with a sliding indicator (radio semantics). OWNED BY FE-SHELL.
 *   <SegmentedControl v-model="view" :options="[{ value: 'list', label: 'List', icon: List }, …]" aria-label="View" />
 * Props:
 *   modelValue: T                                    (v-model; string | number)
 *   options: { value: T; label: string; icon?: Component; title?: string }[]
 *   size?: 'sm' | 'md'                               (default 'md')
 *   iconOnly?: boolean                               hide labels (labels still used for a11y/tooltip)
 *   block?: boolean                                  stretch to full width, equal segments
 *   ariaLabel?: string
 * Emits: update:modelValue(T)
 * Keyboard: ←/→ move selection.
 */
import { computed, nextTick, onMounted, ref, watch, type Component } from 'vue'
import { useResizeObserver } from '@vueuse/core'

const props = withDefaults(
  defineProps<{
    modelValue: T
    options: { value: T; label: string; icon?: Component; title?: string }[]
    size?: 'sm' | 'md'
    iconOnly?: boolean
    block?: boolean
    ariaLabel?: string
  }>(),
  { size: 'md' },
)
const emit = defineEmits<{ 'update:modelValue': [value: T] }>()

const root = ref<HTMLElement | null>(null)
const indicator = ref({ left: 0, width: 0, ready: false })
const activeIndex = computed(() => props.options.findIndex((o) => o.value === props.modelValue))

function measure() {
  const el = root.value?.querySelectorAll<HTMLElement>('.seg')[activeIndex.value]
  if (!el) {
    indicator.value = { left: 0, width: 0, ready: false }
    return
  }
  indicator.value = { left: el.offsetLeft, width: el.offsetWidth, ready: true }
}
onMounted(() => nextTick(measure))
watch(() => [props.modelValue, props.options.length, props.iconOnly], () => nextTick(measure))
useResizeObserver(root, measure)

function select(v: T) {
  if (v !== props.modelValue) emit('update:modelValue', v)
}
function onKey(e: KeyboardEvent) {
  if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
  e.preventDefault()
  const n = props.options.length
  const i = (Math.max(0, activeIndex.value) + (e.key === 'ArrowRight' ? 1 : -1) + n) % n
  select(props.options[i]!.value)
  nextTick(() => root.value?.querySelectorAll<HTMLElement>('.seg')[i]?.focus())
}
</script>

<template>
  <div ref="root" class="segmented" :class="[`s-${size}`, { block, 'icon-only': iconOnly }]" role="radiogroup" :aria-label="ariaLabel" @keydown="onKey">
    <span
      class="indicator"
      :class="{ ready: indicator.ready }"
      :style="{ transform: `translateX(${indicator.left}px)`, width: indicator.width + 'px' }"
      aria-hidden="true"
    />
    <button
      v-for="o in options"
      :key="String(o.value)"
      type="button"
      role="radio"
      class="seg"
      :class="{ active: o.value === modelValue }"
      :aria-checked="o.value === modelValue"
      :aria-label="iconOnly ? o.label : undefined"
      :title="o.title ?? (iconOnly ? o.label : undefined)"
      :tabindex="o.value === modelValue || (activeIndex < 0 && o === options[0]) ? 0 : -1"
      @click="select(o.value)"
    >
      <component :is="o.icon" v-if="o.icon" :size="size === 'sm' ? 14 : 16" :stroke-width="2" />
      <span v-if="!iconOnly">{{ o.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.segmented {
  position: relative; display: inline-flex; align-items: stretch; gap: 2px; padding: 3px;
  background: color-mix(in oklab, var(--text) 6%, transparent);
  border-radius: calc(var(--radius-md) + 2px);
  box-shadow: inset 0 0 0 1px var(--border);
  max-width: 100%; overflow-x: auto; scrollbar-width: none;
}
.segmented::-webkit-scrollbar { display: none; }
.segmented.block { display: flex; width: 100%; }
.block .seg { flex: 1 1 0; }
.indicator {
  position: absolute; top: 3px; bottom: 3px; left: 0; border-radius: var(--radius-md);
  background: var(--surface); box-shadow: var(--shadow-sm), 0 0 0 1px var(--border);
  opacity: 0;
  transition: transform var(--dur) var(--ease), width var(--dur) var(--ease), opacity var(--dur-fast);
}
.indicator.ready { opacity: 1; }
/* dark themes: lift the thumb clearly off the track (surface-hover alone was nearly invisible) */
:root[data-dark='true'] .indicator { background: color-mix(in oklab, var(--text) 13%, var(--surface)); box-shadow: var(--shadow-sm), inset 0 0 0 1px color-mix(in oklab, var(--text) 8%, transparent); }
.seg {
  position: relative; z-index: 1; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-height: 34px; padding: 0 var(--space-3); border: 0; border-radius: var(--radius-md); background: transparent;
  color: var(--text-2); font-size: var(--fs-sm); font-weight: 560; white-space: nowrap; cursor: pointer;
  transition: color var(--dur-fast) var(--ease);
}
.icon-only .seg { padding: 0; width: 36px; }
.seg:hover { color: var(--text); }
.seg.active { color: var(--text); }
.s-sm .seg { min-height: 28px; font-size: var(--fs-xs); padding: 0 10px; }
.s-sm.icon-only .seg { width: 30px; padding: 0; }
.seg:focus-visible { box-shadow: var(--focus-ring); }
</style>
