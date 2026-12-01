<script setup lang="ts">
// AI summary callout, optionally with a "Summarize" button. OWNED BY FE-READ.
import { ref } from 'vue'
import { Sparkles } from 'lucide-vue-next'
import Spinner from '@/components/ui/Spinner.vue'

defineProps<{ summary: string | null; model?: string | null; canGenerate?: boolean; loading?: boolean }>()
const emit = defineEmits<{ generate: [] }>()
const open = ref(true)
</script>

<template>
  <aside v-if="summary" class="ai" :class="{ collapsed: !open }">
    <button class="ai-head" :aria-expanded="open" @click="open = !open">
      <Sparkles :size="14" />
      <span>Summary</span>
      <span v-if="model" class="model">{{ model }}</span>
    </button>
    <p v-show="open" class="ai-text">{{ summary }}</p>
  </aside>
  <button v-else-if="canGenerate" class="ai-gen" :disabled="loading" @click="emit('generate')">
    <Spinner v-if="loading" :size="14" />
    <Sparkles v-else :size="14" />
    <span>{{ loading ? 'Summarizing…' : 'Summarize with AI' }}</span>
  </button>
</template>

<style scoped>
.ai {
  position: relative; margin: 0; padding: var(--space-3) var(--space-4) var(--space-4);
  border-radius: var(--radius-lg);
  background:
    linear-gradient(135deg, var(--accent-softer), transparent 70%),
    var(--surface-2);
  border: 1px solid color-mix(in oklab, var(--accent) 18%, var(--border));
}
.ai.collapsed { padding-bottom: var(--space-3); }
.ai-head {
  display: inline-flex; align-items: center; gap: 6px; padding: 0; border: 0; background: none; cursor: pointer;
  font-family: var(--font-ui); font-size: var(--fs-xs); font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase; color: var(--accent);
}
.model { font-weight: 500; letter-spacing: 0; text-transform: none; color: var(--text-3); margin-left: 4px; }
.ai-text { margin: var(--space-2) 0 0; font-family: var(--font-reading); font-size: calc(var(--fs-reading) * 0.92); line-height: 1.55; color: var(--text-2); white-space: pre-line; }
.ai-gen {
  display: inline-flex; align-items: center; gap: 8px; min-height: 36px; padding: 0 14px;
  border: 1px dashed color-mix(in oklab, var(--accent) 40%, var(--border-strong)); border-radius: 999px;
  background: transparent; color: var(--text-2); font-family: var(--font-ui); font-size: var(--fs-sm); font-weight: 550; cursor: pointer;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.ai-gen:hover:not(:disabled) { background: var(--accent-softer); color: var(--accent); }
.ai-gen:disabled { cursor: progress; }
.ai-gen :deep(svg) { color: var(--accent); }
</style>
