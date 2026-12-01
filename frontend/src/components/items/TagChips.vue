<script setup lang="ts">
// Item tag chips linking to /tag/:name. AI tags are rendered more subtly. OWNED BY FE-READ.
import { computed } from 'vue'
import { Sparkles } from 'lucide-vue-next'
import type { ItemTag } from '@/api/types'

const props = withDefaults(defineProps<{ tags: ItemTag[]; max?: number; size?: 'sm' | 'md' }>(), { max: 6, size: 'md' })
const shown = computed(() => {
  // feed tags first, then AI
  const sorted = [...props.tags].sort((a, b) => (a.source === b.source ? 0 : a.source === 'feed' ? -1 : 1))
  return sorted.slice(0, props.max)
})
const extra = computed(() => Math.max(0, props.tags.length - props.max))
</script>

<template>
  <ul v-if="tags.length" class="tags" :class="size">
    <li v-for="t in shown" :key="t.source + t.name">
      <RouterLink
        :to="`/tag/${encodeURIComponent(t.name)}`"
        class="tag"
        :class="{ ai: t.source === 'ai' }"
        :title="t.source === 'ai' ? 'Tagged by AI' : 'Tag from feed'"
        @click.stop
      >
        <Sparkles v-if="t.source === 'ai'" :size="size === 'sm' ? 10 : 11" aria-hidden="true" />
        <span v-else class="hash" aria-hidden="true">#</span>{{ t.name }}
      </RouterLink>
    </li>
    <li v-if="extra" class="more">+{{ extra }}</li>
  </ul>
</template>

<style scoped>
.tags { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.tag {
  display: inline-flex; align-items: center; gap: 3px; height: 26px; padding: 0 10px;
  border-radius: 999px; border: 1px solid var(--border); background: var(--surface);
  color: var(--text-2); font-family: var(--font-ui); font-size: var(--fs-xs); font-weight: 550;
  text-decoration: none; white-space: nowrap;
  transition: border-color var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.tag:hover { border-color: var(--border-strong); color: var(--text); text-decoration: none; }
.hash { color: var(--text-3); font-weight: 500; }
.tag.ai { border-style: dashed; background: transparent; color: var(--text-3); }
.tag.ai:hover { color: var(--text-2); }
.tag.ai :deep(svg) { color: var(--accent); opacity: 0.7; }
.sm .tag { height: 22px; padding: 0 8px; font-size: calc(var(--fs-xs) * 0.95); }
.more { align-self: center; font-size: var(--fs-xs); color: var(--text-3); padding: 0 4px; }
</style>
