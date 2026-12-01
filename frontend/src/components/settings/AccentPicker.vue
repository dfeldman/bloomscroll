<script setup lang="ts">
import { computed } from 'vue'
import { Check, Pipette, RotateCcw } from 'lucide-vue-next'
import { bestTextOn, hexOf } from '@/theme'

const props = defineProps<{ modelValue: string | null; themeAccent: string }>()
const emit = defineEmits<{ 'update:modelValue': [string | null]; input: [string] }>()

const SWATCHES: { name: string; color: string }[] = [
  { name: 'Coral', color: '#e8590c' },
  { name: 'Tomato', color: '#e03131' },
  { name: 'Rose', color: '#d6336c' },
  { name: 'Orchid', color: '#ae3ec9' },
  { name: 'Violet', color: '#7048e8' },
  { name: 'Indigo', color: '#4263eb' },
  { name: 'Ocean', color: '#1c7ed6' },
  { name: 'Teal', color: '#0c8599' },
  { name: 'Jade', color: '#2b8a3e' },
  { name: 'Olive', color: '#66a80f' },
  { name: 'Amber', color: '#f08c00' },
  { name: 'Graphite', color: '#495057' },
]

const current = computed(() => (props.modelValue ? hexOf(props.modelValue) : null))
const isCustom = computed(() => !!current.value && !SWATCHES.some((s) => s.color === current.value))
const pickerValue = computed(() => current.value ?? hexOf(props.themeAccent, '#e8590c'))
const checkColor = (c: string) => bestTextOn(c)
</script>

<template>
  <div class="accent-picker">
    <button
      type="button"
      class="sw default"
      :class="{ active: !modelValue }"
      :style="{ '--sw': themeAccent }"
      title="Theme default"
      aria-label="Use theme default accent"
      :aria-pressed="!modelValue"
      @click="emit('update:modelValue', null)"
    >
      <span class="sw-dot"><Check v-if="!modelValue" :size="14" :stroke-width="3" :color="checkColor(themeAccent)" /></span>
    </button>
    <span class="divider" />
    <button
      v-for="s in SWATCHES"
      :key="s.color"
      type="button"
      class="sw"
      :class="{ active: current === s.color }"
      :style="{ '--sw': s.color }"
      :title="s.name"
      :aria-label="`${s.name} accent`"
      :aria-pressed="current === s.color"
      @click="emit('update:modelValue', s.color)"
    >
      <span class="sw-dot"><Check v-if="current === s.color" :size="14" :stroke-width="3" :color="checkColor(s.color)" /></span>
    </button>
    <label class="sw custom" :class="{ active: isCustom }" :style="{ '--sw': pickerValue }" title="Custom colour">
      <span class="sw-dot"><Pipette :size="14" :color="checkColor(pickerValue)" /></span>
      <input
        type="color"
        class="sr-only"
        aria-label="Custom accent colour"
        :value="pickerValue"
        @input="emit('input', ($event.target as HTMLInputElement).value)"
        @change="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
      />
    </label>
    <button v-if="modelValue" type="button" class="btn btn-ghost btn-sm reset" @click="emit('update:modelValue', null)">
      <RotateCcw :size="14" /> Reset
    </button>
  </div>
</template>

<style scoped>
.accent-picker { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.sw {
  position: relative;
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: none;
  cursor: pointer;
}
.sw-dot {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--sw);
  box-shadow: inset 0 0 0 1px var(--border-strong);
  transition: transform var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
}
.sw:hover .sw-dot { transform: scale(1.08); }
.sw.active .sw-dot { box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--sw); }
.sw.default .sw-dot {
  background: conic-gradient(from 200deg, var(--sw) 0 50%, color-mix(in oklab, var(--sw) 55%, var(--surface)) 50% 100%);
}
.sw.custom .sw-dot {
  background: conic-gradient(#f03e3e, #f59f00, #fcc419, #37b24d, #1c7ed6, #7048e8, #d6336c, #f03e3e);
}
.sw.custom.active .sw-dot { background: var(--sw); }
.sw.custom:focus-within .sw-dot { box-shadow: var(--focus-ring); }
.divider { width: 1px; height: 24px; background: var(--border-strong); margin: 0 4px; }
.reset { margin-left: auto; }
</style>
