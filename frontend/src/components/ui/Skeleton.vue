<script setup lang="ts">
/**
 * Skeleton — shimmering placeholder block for loading states. OWNED BY FE-SHELL.
 * Props:
 *   width?:  string | number   CSS width (number = px). Default '100%'.
 *   height?: string | number   CSS height (number = px). Default '1em'.
 *   radius?: string | number   CSS border-radius, or 'sm'|'md'|'lg'|'xl'|'full'. Default 'sm'.
 *   lines?:  number            render N text-like lines instead of one block (last line 60% wide).
 * Example:  <Skeleton :width="48" :height="48" radius="md" />  <Skeleton :lines="3" />
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ width?: string | number; height?: string | number; radius?: string | number; lines?: number }>(),
  { width: '100%', height: '1em', radius: 'sm', lines: 0 },
)
const px = (v: string | number) => (typeof v === 'number' ? `${v}px` : v)
const r = computed(() => {
  const v = props.radius
  if (v === 'full') return '999px'
  if (v === 'sm' || v === 'md' || v === 'lg' || v === 'xl') return `var(--radius-${v})`
  return px(v)
})
</script>

<template>
  <span v-if="lines > 0" class="sk-lines" :style="{ width: px(width) }" aria-hidden="true">
    <span
      v-for="i in lines"
      :key="i"
      class="sk"
      :style="{ width: i === lines && lines > 1 ? '60%' : '100%', height: px(height), borderRadius: r }"
    />
  </span>
  <span v-else class="sk" :style="{ width: px(width), height: px(height), borderRadius: r }" aria-hidden="true" />
</template>

<style scoped>
.sk-lines { display: flex; flex-direction: column; gap: 0.55em; }
.sk {
  display: block; flex: none; position: relative; overflow: hidden;
  background: var(--skeleton);
}
.sk::after {
  content: ''; position: absolute; inset: 0;
  background: linear-gradient(100deg, transparent 20%, color-mix(in oklab, var(--surface) 55%, transparent) 50%, transparent 80%);
  transform: translateX(-100%);
  animation: shimmer 1.6s var(--ease) infinite;
}
@keyframes shimmer { to { transform: translateX(100%); } }
@media (prefers-reduced-motion: reduce) { .sk::after { animation: none; display: none; } }
:root[data-reduce-motion] .sk::after { animation: none; display: none; }
</style>
