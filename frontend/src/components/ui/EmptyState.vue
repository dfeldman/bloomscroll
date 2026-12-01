<script setup lang="ts">
/**
 * EmptyState — designed placeholder for empty/error states. Props are a CONTRACT. OWNED BY FE-SHELL.
 * Props:
 *   icon?: Component   lucide icon component shown in a soft accent halo
 *   title: string      short serif headline
 *   message?: string   one or two sentences of help text
 *   tone?: 'default' | 'danger'   (optional) tint the halo red for error states
 *   compact?: boolean  less vertical padding (for use inside panels)
 * Slots: default — action buttons (e.g. <button class="btn btn-primary">Add feed</button>)
 */
import type { Component } from 'vue'
withDefaults(defineProps<{ icon?: Component; title: string; message?: string; tone?: 'default' | 'danger'; compact?: boolean }>(), {
  tone: 'default',
})
</script>

<template>
  <div class="empty" :class="{ compact, danger: tone === 'danger' }">
    <div v-if="icon" class="empty-icon">
      <span class="ring" aria-hidden="true" />
      <component :is="icon" :size="26" :stroke-width="1.75" />
    </div>
    <h3>{{ title }}</h3>
    <p v-if="message">{{ message }}</p>
    <div v-if="$slots.default" class="empty-actions"><slot /></div>
  </div>
</template>

<style scoped>
.empty {
  display: flex; flex-direction: column; align-items: center; text-align: center;
  padding: var(--space-8) var(--space-5); color: var(--text-2);
  animation: empty-in var(--dur-slow) var(--ease) both;
}
.empty.compact { padding: var(--space-6) var(--space-4); }
.empty-icon {
  position: relative; width: 68px; height: 68px; display: grid; place-items: center; border-radius: 50%;
  background: radial-gradient(circle at 30% 25%, color-mix(in oklab, var(--accent) 22%, var(--surface)), var(--accent-soft) 70%);
  color: var(--accent); margin-bottom: var(--space-5);
  box-shadow: 0 8px 24px -10px color-mix(in oklab, var(--accent) 45%, transparent);
}
.ring { position: absolute; inset: -8px; border-radius: 50%; border: 1px dashed color-mix(in oklab, var(--accent) 30%, transparent); }
.danger .empty-icon { color: var(--danger); background: color-mix(in oklab, var(--danger) 13%, var(--surface)); box-shadow: none; }
.danger .ring { border-color: color-mix(in oklab, var(--danger) 30%, transparent); }
h3 { margin: 0 0 var(--space-2); font-size: var(--fs-xl); line-height: 1.25; color: var(--text); font-family: var(--font-reading); font-weight: 600; letter-spacing: -0.01em; }
p { margin: 0; max-width: 42ch; line-height: 1.55; }
.empty-actions { margin-top: var(--space-5); display: flex; gap: var(--space-2); flex-wrap: wrap; justify-content: center; }
@keyframes empty-in { from { opacity: 0; transform: translateY(6px); } }
</style>
