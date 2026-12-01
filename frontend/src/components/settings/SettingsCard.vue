<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{ title: string; description?: string; icon?: Component; flush?: boolean }>()
</script>

<template>
  <section class="s-card">
    <header class="s-card-head">
      <span v-if="icon" class="s-card-icon"><component :is="icon" :size="18" /></span>
      <div class="s-card-titles">
        <h2>{{ title }}</h2>
        <p v-if="description">{{ description }}</p>
      </div>
      <div v-if="$slots.actions" class="s-card-actions"><slot name="actions" /></div>
    </header>
    <div class="s-card-body" :class="{ flush }"><slot /></div>
  </section>
</template>

<style scoped>
.s-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}
.s-card-head {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-4) var(--space-2);
}
.s-card-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: var(--radius-md);
  background: var(--accent-softer);
  color: var(--accent);
}
.s-card-titles { flex: 1; min-width: 0; }
.s-card-titles h2 {
  margin: 0;
  font-size: var(--fs-lg);
  font-weight: 650;
  letter-spacing: -0.01em;
  line-height: 1.3;
}
.s-card-titles p { margin: 2px 0 0; color: var(--text-3); font-size: var(--fs-sm); line-height: 1.45; }
.s-card-actions { display: flex; gap: var(--space-2); flex-wrap: wrap; justify-content: flex-end; }
.s-card-body { padding: var(--space-2) var(--space-4) var(--space-4); }
/* Phones: labelled header buttons drop below the copy (aligned with it) instead of squeezing it into a
   narrow column. Icon-only actions (e.g. reload) are small enough to stay inline. */
@container settings (max-width: 560px) {
  .s-card-head:has(.s-card-actions .btn) { flex-wrap: wrap; row-gap: var(--space-3); }
  .s-card-head:has(.s-card-actions .btn) .s-card-actions { flex-basis: 100%; justify-content: flex-start; padding-left: calc(34px + var(--space-3)); }
  .s-card-head:not(:has(.s-card-icon)) .s-card-actions { padding-left: 0; }
}
.s-card-body.flush { padding: 0; }
@container settings (min-width: 700px) {
  .s-card-head { padding: var(--space-5) var(--space-5) var(--space-3); }
  .s-card-body { padding: var(--space-2) var(--space-5) var(--space-5); }
  .s-card-body.flush { padding: 0; }
}
</style>
