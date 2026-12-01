<script setup lang="ts">
import { Check, Moon, Sun, SunMoon } from 'lucide-vue-next'
import type { ThemePalette } from '@/api/types'
import ThemeMini from './ThemeMini.vue'

defineProps<{
  name: string
  description?: string
  palette: ThemePalette
  /** when set, renders a diagonal light/dark split (the "Auto" card) */
  splitPalette?: ThemePalette
  dark?: boolean
  selected?: boolean
  readingFont?: string
  badge?: string
}>()
defineEmits<{ select: [] }>()
</script>

<template>
  <button
    type="button"
    class="theme-card"
    :class="{ selected }"
    role="radio"
    :aria-checked="!!selected"
    :aria-label="`${name} theme`"
    @click="$emit('select')"
  >
    <div class="frame">
      <ThemeMini :palette="palette" :reading-font="readingFont" />
      <div v-if="splitPalette" class="split">
        <ThemeMini :palette="splitPalette" :reading-font="readingFont" />
      </div>
      <span v-if="selected" class="check"><Check :size="14" :stroke-width="3" /></span>
      <span v-if="badge" class="badge">{{ badge }}</span>
    </div>
    <div class="caption">
      <span class="name">
        <SunMoon v-if="splitPalette" :size="14" class="mode" />
        <Moon v-else-if="dark" :size="14" class="mode" />
        <Sun v-else :size="14" class="mode" />
        {{ name }}
      </span>
      <span v-if="description" class="desc">{{ description }}</span>
    </div>
  </button>
</template>

<style scoped>
.theme-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: 0;
  border: none;
  background: none;
  text-align: left;
  cursor: pointer;
  min-width: 0;
}
.frame {
  position: relative;
  border-radius: var(--radius-md);
  overflow: hidden;
  box-shadow: 0 0 0 1px var(--border-strong), var(--shadow-sm);
  transition: box-shadow var(--dur) var(--ease), transform var(--dur) var(--ease);
}
.theme-card:hover .frame { transform: translateY(-2px); box-shadow: 0 0 0 1px var(--border-strong), var(--shadow-md); }
.theme-card.selected .frame { box-shadow: 0 0 0 2px var(--accent), 0 0 0 5px var(--accent-soft), var(--shadow-md); }
.theme-card:focus-visible { box-shadow: none; }
.theme-card:focus-visible .frame { box-shadow: 0 0 0 2px var(--accent), var(--focus-ring); }
.split {
  position: absolute;
  inset: 0;
  clip-path: polygon(62% 0, 100% 0, 100% 100%, 38% 100%);
}
.check {
  position: absolute;
  top: 6px;
  right: 6px;
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--accent-contrast);
  box-shadow: var(--shadow-md);
  animation: pop var(--dur) var(--ease-spring);
}
.badge {
  position: absolute;
  left: 6px;
  bottom: 6px;
  padding: 1px 7px;
  border-radius: 99px;
  background: color-mix(in oklab, var(--surface) 88%, transparent);
  backdrop-filter: blur(6px);
  color: var(--text-2);
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  border: 1px solid var(--border);
}
.caption { display: flex; flex-direction: column; gap: 1px; padding: 0 2px; min-width: 0; }
.name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--fs-sm);
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.mode { flex: none; color: var(--text-3); }
.selected .mode { color: var(--accent); }
.desc { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@keyframes pop {
  from { transform: scale(0.4); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
</style>
