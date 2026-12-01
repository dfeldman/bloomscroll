<script setup lang="ts">
// Read-only collection badge: colour dot/icon + name.
import { computed } from 'vue'
import type { Collection } from '@/api/types'
import { collectionIcon } from '../icons'

const props = defineProps<{ collection: Collection; size?: 'xs' | 'sm' }>()
const icon = computed(() => collectionIcon(props.collection.icon))
</script>

<template>
  <span class="cchip" :class="size ?? 'xs'" :style="{ '--c': collection.color || 'var(--text-3)' }">
    <component :is="icon" :size="12" />
    <span class="name">{{ collection.name }}</span>
  </span>
</template>

<style scoped>
.cchip {
  display: inline-flex; align-items: center; gap: 5px; max-width: 160px; height: 22px; padding: 0 8px;
  border-radius: 999px; font-size: var(--fs-xs); font-weight: 550; white-space: nowrap;
  color: color-mix(in oklab, var(--c) 75%, var(--text));
  background: color-mix(in oklab, var(--c) 13%, transparent);
}
.cchip.sm { height: 26px; padding: 0 10px; }
.cchip svg { flex: none; color: var(--c); }
.name { overflow: hidden; text-overflow: ellipsis; }
</style>
