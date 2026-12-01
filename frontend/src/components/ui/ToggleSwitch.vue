<script setup lang="ts">
/**
 * ToggleSwitch — accessible on/off switch. OWNED BY FE-SHELL.
 *   <ToggleSwitch v-model="enabled" label="Hide read items" description="Only show unread" />
 * Props:
 *   modelValue: boolean        (v-model)
 *   label?: string             visible label to the left (omit and pass aria-label for a bare switch)
 *   description?: string       secondary line under the label
 *   disabled?: boolean
 *   size?: 'sm' | 'md'         (default 'md')
 * Emits: update:modelValue(boolean)
 */
withDefaults(defineProps<{ modelValue: boolean; label?: string; description?: string; disabled?: boolean; size?: 'sm' | 'md' }>(), {
  size: 'md',
})
const emit = defineEmits<{ 'update:modelValue': [value: boolean] }>()
defineOptions({ inheritAttrs: false }) // aria-label etc. go to the switch button
</script>

<template>
  <label class="toggle" :class="[`s-${size}`, { disabled, bare: !label }]">
    <span v-if="label" class="t-text">
      <span class="t-label">{{ label }}</span>
      <span v-if="description" class="t-desc">{{ description }}</span>
    </span>
    <button
      type="button"
      role="switch"
      class="track"
      :class="{ on: modelValue }"
      :aria-checked="modelValue"
      :disabled="disabled"
      v-bind="$attrs"
      @click="emit('update:modelValue', !modelValue)"
    >
      <span class="thumb" />
    </button>
  </label>
</template>

<style scoped>
.toggle { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); cursor: pointer; min-height: 40px; }
.toggle.bare { display: inline-flex; min-height: 0; }
.toggle.disabled { opacity: 0.5; cursor: default; }
.t-text { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.t-label { font-size: var(--fs-md); font-weight: 540; color: var(--text); }
.t-desc { font-size: var(--fs-sm); color: var(--text-3); line-height: 1.4; }
.track {
  --w: 44px; --h: 26px; --p: 3px;
  position: relative; flex: none; width: var(--w); height: var(--h); padding: 0; border: 0; border-radius: 999px; cursor: inherit;
  background: color-mix(in oklab, var(--text) 18%, transparent);
  box-shadow: inset 0 1px 2px color-mix(in oklab, var(--text) 12%, transparent);
  transition: background var(--dur) var(--ease);
}
.s-sm .track { --w: 36px; --h: 22px; }
.track.on { background: var(--accent); box-shadow: inset 0 1px 2px color-mix(in oklab, black 15%, transparent); }
.thumb {
  position: absolute; top: var(--p); left: var(--p);
  width: calc(var(--h) - 2 * var(--p)); height: calc(var(--h) - 2 * var(--p)); border-radius: 50%;
  background: var(--surface); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.22), 0 0 0 0.5px rgba(0, 0, 0, 0.06);
  transition: transform var(--dur) var(--ease-spring), width var(--dur-fast) var(--ease);
}
:root[data-dark='true'] .thumb { background: var(--text); }
:root[data-dark='true'] .track.on .thumb { background: var(--accent-contrast); }
.track.on .thumb { transform: translateX(calc(var(--w) - var(--h))); }
.track:active .thumb { width: calc(var(--h) - 2 * var(--p) + 4px); }
.track.on:active .thumb { transform: translateX(calc(var(--w) - var(--h) - 4px)); }
.track:focus-visible { box-shadow: var(--focus-ring); }
</style>
