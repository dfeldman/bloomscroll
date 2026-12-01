<script setup lang="ts">
/**
 * RangeSlider — styled range input with filled track and value read-out. OWNED BY FE-SHELL.
 *   <RangeSlider v-model="scale" :min="0.85" :max="1.4" :step="0.05" label="Text size" :format="v => Math.round(v*100)+'%'" />
 * Props:
 *   modelValue: number          (v-model)
 *   min?: number = 0   max?: number = 100   step?: number = 1
 *   label?: string              shown above-left
 *   format?: (v: number) => string   value formatter for the read-out (default: the number)
 *   showValue?: boolean = true
 *   disabled?: boolean
 *   ticks?: number[]            optional tick marks (values) under the track
 * Emits: update:modelValue(number)  (fires continuously while dragging), change(number) (on release)
 */
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: number
    min?: number
    max?: number
    step?: number
    label?: string
    format?: (v: number) => string
    showValue?: boolean
    disabled?: boolean
    ticks?: number[]
  }>(),
  { min: 0, max: 100, step: 1, showValue: true },
)
const emit = defineEmits<{ 'update:modelValue': [value: number]; change: [value: number] }>()
const id = useId()
const pct = computed(() => {
  const span = props.max - props.min || 1
  return Math.min(100, Math.max(0, ((props.modelValue - props.min) / span) * 100))
})
const display = computed(() => (props.format ? props.format(props.modelValue) : String(props.modelValue)))
const tickPct = (v: number) => ((v - props.min) / (props.max - props.min || 1)) * 100
</script>

<template>
  <div class="range" :class="{ disabled }">
    <div v-if="label || showValue" class="r-head">
      <label v-if="label" :for="id" class="r-label">{{ label }}</label>
      <output v-if="showValue" :for="id" class="r-value tabular">{{ display }}</output>
    </div>
    <div class="r-track-wrap" :style="{ '--pct': pct + '%' }">
      <input
        :id="id"
        type="range"
        :min="min"
        :max="max"
        :step="step"
        :value="modelValue"
        :disabled="disabled"
        :aria-valuetext="display"
        @input="emit('update:modelValue', Number(($event.target as HTMLInputElement).value))"
        @change="emit('change', Number(($event.target as HTMLInputElement).value))"
      />
      <div v-if="ticks?.length" class="r-ticks" aria-hidden="true">
        <span v-for="t in ticks" :key="t" class="r-tick" :style="{ left: tickPct(t) + '%' }" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.range { display: flex; flex-direction: column; gap: var(--space-2); }
.range.disabled { opacity: 0.5; }
.r-head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-3); }
.r-label { font-size: var(--fs-md); font-weight: 540; color: var(--text); }
.r-value {
  font-size: var(--fs-sm); font-weight: 600; color: var(--text-2);
  padding: 2px 8px; border-radius: 999px; background: color-mix(in oklab, var(--text) 6%, transparent);
}
.r-track-wrap { position: relative; padding: 6px 0; }
input[type='range'] {
  -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 24px; margin: 0; background: transparent; cursor: pointer;
}
input[type='range']:disabled { cursor: default; }
input[type='range']::-webkit-slider-runnable-track {
  height: 6px; border-radius: 999px;
  background: linear-gradient(to right, var(--accent) 0 var(--pct), color-mix(in oklab, var(--text) 13%, transparent) var(--pct) 100%);
}
input[type='range']::-moz-range-track { height: 6px; border-radius: 999px; background: color-mix(in oklab, var(--text) 13%, transparent); }
input[type='range']::-moz-range-progress { height: 6px; border-radius: 999px; background: var(--accent); }
input[type='range']::-webkit-slider-thumb {
  -webkit-appearance: none; appearance: none; width: 22px; height: 22px; margin-top: -8px; border-radius: 50%;
  background: var(--surface); border: 0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25), 0 0 0 0.5px rgba(0, 0, 0, 0.1);
  transition: transform var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
}
input[type='range']::-moz-range-thumb {
  width: 22px; height: 22px; border-radius: 50%; background: var(--surface); border: 0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25), 0 0 0 0.5px rgba(0, 0, 0, 0.1);
}
input[type='range']:active::-webkit-slider-thumb { transform: scale(1.12); }
input[type='range']:focus-visible { box-shadow: none; }
input[type='range']:focus-visible::-webkit-slider-thumb { box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25), var(--focus-ring); }
input[type='range']:focus-visible::-moz-range-thumb { box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25), var(--focus-ring); }
.r-ticks { position: relative; height: 6px; margin: 2px 11px 0; }
.r-tick { position: absolute; top: 0; width: 1px; height: 6px; background: var(--border-strong); transform: translateX(-50%); }
</style>
