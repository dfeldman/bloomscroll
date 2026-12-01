<script setup lang="ts">
// One labelled setting: label + optional hint on the left, control on the right (stacks on narrow screens).
defineProps<{ label: string; description?: string; stacked?: boolean; forId?: string }>()
</script>

<template>
  <div class="s-row" :class="{ stacked }">
    <div class="s-row-text">
      <label v-if="forId" :for="forId" class="s-row-label">{{ label }}</label>
      <span v-else class="s-row-label">{{ label }}</span>
      <span v-if="description" class="s-row-desc">{{ description }}</span>
    </div>
    <div class="s-row-control"><slot /></div>
  </div>
</template>

<style scoped>
.s-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2) var(--space-4);
  padding: var(--space-3) 0;
  border-top: 1px solid var(--border);
}
.s-row:first-child { border-top: none; }
.s-row-text { display: flex; flex-direction: column; gap: 2px; flex: 1 1 220px; min-width: 0; }
.s-row-label { font-weight: 560; font-size: var(--fs-md); color: var(--text); }
.s-row-desc { font-size: var(--fs-sm); color: var(--text-3); line-height: 1.45; }
.s-row-control { display: flex; align-items: center; gap: var(--space-2); flex: 0 1 auto; max-width: 100%; }
.s-row.stacked { flex-direction: column; align-items: stretch; }
.s-row.stacked .s-row-text { flex: none; }
.s-row.stacked .s-row-control { flex: none; width: 100%; }
</style>
