<script setup lang="ts" generic="T extends string | number">
// Segmented control (local to FE-MANAGE). Horizontally scrollable on narrow screens.
import type { Component } from 'vue'

const model = defineModel<T>({ required: true })
defineProps<{ options: { value: T; label: string; icon?: Component }[]; label?: string; size?: 'sm' | 'md'; block?: boolean }>()
</script>

<template>
  <div class="m-seg" :class="[size === 'sm' ? 'sm' : '', block ? 'block' : '']" role="radiogroup" :aria-label="label">
    <button
      v-for="o in options"
      :key="String(o.value)"
      type="button"
      role="radio"
      :aria-checked="model === o.value"
      :class="{ active: model === o.value }"
      @click="model = o.value"
    >
      <component :is="o.icon" v-if="o.icon" :size="15" />
      <span>{{ o.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.m-seg {
  display: inline-flex; gap: 2px; padding: 3px; max-width: 100%; overflow-x: auto; scrollbar-width: none;
  background: var(--surface-2); border: 1px solid var(--border); border-radius: calc(var(--radius-md) + 3px);
}
.m-seg::-webkit-scrollbar { display: none; }
.m-seg:not(.block) { align-self: flex-start; }
.m-seg.block { display: flex; width: 100%; }
.m-seg.block button { flex: 1; }
button {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px; flex: none;
  min-height: 34px; padding: 0 var(--space-3); border: none; border-radius: var(--radius-md);
  background: transparent; color: var(--text-2); font-size: var(--fs-sm); font-weight: 550; cursor: pointer; white-space: nowrap;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
}
button:hover { color: var(--text); }
button.active { background: var(--surface); color: var(--text); box-shadow: var(--shadow-sm); }
:root[data-dark='true'] button.active { background: color-mix(in oklab, var(--text) 13%, var(--surface)); }
.sm button { min-height: 28px; font-size: var(--fs-xs); padding: 0 var(--space-2); }
</style>
