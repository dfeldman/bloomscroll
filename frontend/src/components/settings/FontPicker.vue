<script setup lang="ts">
import { Check } from 'lucide-vue-next'
import type { BuiltinFontId } from '@/api/types'
import { FONT_IDS, FONTS } from '@/theme'

defineProps<{ modelValue: BuiltinFontId; label: string; sample?: string }>()
const emit = defineEmits<{ 'update:modelValue': [BuiltinFontId] }>()

function onKey(e: KeyboardEvent, i: number) {
  const dir = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
  if (!dir) return
  e.preventDefault()
  const next = FONT_IDS[(i + dir + FONT_IDS.length) % FONT_IDS.length]!
  emit('update:modelValue', next)
  const parent = (e.currentTarget as HTMLElement).parentElement
  requestAnimationFrame(() => parent?.querySelector<HTMLElement>(`[data-font="${next}"]`)?.focus())
}
</script>

<template>
  <div class="font-grid" role="radiogroup" :aria-label="label">
    <button
      v-for="(id, i) in FONT_IDS"
      :key="id"
      type="button"
      role="radio"
      class="font-opt"
      :class="{ active: modelValue === id }"
      :aria-checked="modelValue === id"
      :tabindex="modelValue === id ? 0 : -1"
      :data-font="id"
      :style="{ fontFamily: FONTS[id].stack }"
      @click="emit('update:modelValue', id)"
      @keydown="onKey($event, i)"
    >
      <span class="specimen">Aa</span>
      <span class="meta">
        <span class="fname">{{ FONTS[id].name }}</span>
        <span class="blurb">{{ sample ?? FONTS[id].blurb }}</span>
      </span>
      <span v-if="modelValue === id" class="tick"><Check :size="12" :stroke-width="3" /></span>
    </button>
  </div>
</template>

<style scoped>
.font-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(176px, 1fr));
  gap: var(--space-2);
}
.font-opt {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 60px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: border-color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.font-opt:hover { border-color: var(--border-strong); background: var(--surface-hover); }
.font-opt.active { border-color: var(--accent); background: var(--accent-softer); box-shadow: inset 0 0 0 1px var(--accent); }
.specimen { font-size: 26px; line-height: 1; font-weight: 500; letter-spacing: -0.02em; flex: none; width: 38px; }
.meta { display: flex; flex-direction: column; min-width: 0; }
.fname { font-size: var(--fs-sm); padding-right: 16px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.blurb { font-size: var(--fs-xs); color: var(--text-3); line-height: 1.3; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; }
.tick {
  position: absolute;
  top: 6px;
  right: 6px;
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--accent-contrast);
}
</style>
