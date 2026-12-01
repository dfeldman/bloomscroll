<script setup lang="ts">
/**
 * Spinner — small indeterminate loading indicator. OWNED BY FE-SHELL.
 * Props:
 *   size?: number   diameter in px (default 20). Colour follows the accent; stroke scales with size.
 *   label?: string  accessible label (default "Loading")
 */
withDefaults(defineProps<{ size?: number; label?: string }>(), { size: 20, label: 'Loading' })
</script>

<template>
  <span class="spinner" :style="{ width: size + 'px', height: size + 'px' }" role="status" :aria-label="label">
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle class="track" cx="12" cy="12" r="9.5" :stroke-width="size > 28 ? 2 : 2.6" />
      <circle class="arc" cx="12" cy="12" r="9.5" :stroke-width="size > 28 ? 2 : 2.6" stroke-linecap="round" />
    </svg>
  </span>
</template>

<style scoped>
.spinner { display: inline-block; flex: none; color: var(--accent); }
svg { width: 100%; height: 100%; display: block; animation: spin 0.9s linear infinite; }
.track { stroke: var(--border-strong); }
.arc { stroke: currentColor; stroke-dasharray: 60; stroke-dashoffset: 42; }
@keyframes spin { to { transform: rotate(360deg); } }
:root[data-reduce-motion] svg { animation-duration: 1.8s; }
</style>
