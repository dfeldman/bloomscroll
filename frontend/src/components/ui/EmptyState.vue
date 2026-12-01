<script setup lang="ts">
// Props are a CONTRACT. FE-SHELL may restyle.
import type { Component } from 'vue'
defineProps<{ icon?: Component; title: string; message?: string }>()
</script>

<template>
  <div class="empty">
    <div v-if="icon" class="empty-icon"><component :is="icon" :size="28" /></div>
    <h3>{{ title }}</h3>
    <p v-if="message">{{ message }}</p>
    <div v-if="$slots.default" class="empty-actions"><slot /></div>
  </div>
</template>

<style scoped>
.empty { display: flex; flex-direction: column; align-items: center; text-align: center; padding: var(--space-8) var(--space-5); color: var(--text-2); }
.empty-icon { width: 64px; height: 64px; display: grid; place-items: center; border-radius: 50%; background: var(--accent-soft); color: var(--accent); margin-bottom: var(--space-4); }
h3 { margin: 0 0 var(--space-2); font-size: var(--fs-lg); color: var(--text); font-family: var(--font-reading); font-weight: 600; }
p { margin: 0; max-width: 42ch; }
.empty-actions { margin-top: var(--space-5); display: flex; gap: var(--space-2); flex-wrap: wrap; justify-content: center; }
</style>
