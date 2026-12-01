<script setup lang="ts">
// Sticky day heading between timeline groups. OWNED BY FE-READ.
defineProps<{ label: string; count?: number; sticky?: boolean }>()
</script>

<template>
  <div class="day" :class="{ sticky }" role="heading" aria-level="2">
    <span class="label">{{ label }}</span>
    <span class="rule" aria-hidden="true" />
    <span v-if="count" class="count">{{ count }}</span>
  </div>
</template>

<style scoped>
.day {
  display: flex; align-items: center; gap: var(--space-3);
  padding: var(--space-3) var(--space-4) var(--space-2);
  font-size: var(--fs-xs); font-weight: 650; letter-spacing: 0.07em; text-transform: uppercase;
  color: var(--text-3);
}
.day.sticky {
  position: sticky; top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 0px)); z-index: 4;
  /* frosted band that reads as part of the sticky timeline header — no half-transparent fade for
     scrolled headlines to show through behind the label */
  background: color-mix(in oklab, var(--bg) 90%, transparent);
  -webkit-backdrop-filter: saturate(1.6) blur(18px); backdrop-filter: saturate(1.6) blur(18px);
}
/* short feather under the band so it doesn't end on a hard edge */
.day.sticky::after {
  content: ''; position: absolute; left: 0; right: 0; top: 100%; height: 8px; pointer-events: none;
  background: linear-gradient(to bottom, color-mix(in oklab, var(--bg) 70%, transparent), transparent);
}
.label { color: var(--text-2); white-space: nowrap; }
.rule { flex: 1; height: 1px; background: var(--border); }
.count { font-variant-numeric: tabular-nums; font-weight: 600; letter-spacing: 0; }
</style>
