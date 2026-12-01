<script setup lang="ts">
// Feed/podcast artwork with monogram fallback. Props are a CONTRACT. FE-SHELL may restyle.
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{ src?: string | null; title: string; color?: string | null; size?: number; rounded?: 'sm' | 'md' | 'lg' | 'full' }>(),
  { size: 40, rounded: 'md' },
)
const failed = ref(false)
watch(() => props.src, () => (failed.value = false))

const initials = computed(() => {
  const words = (props.title || '?').replace(/^(the|a)\s+/i, '').split(/\s+/).filter(Boolean)
  return ((words[0]?.[0] ?? '?') + (words[1]?.[0] ?? '')).toUpperCase()
})
const hue = computed(() => {
  let h = 0
  for (const c of props.title || '') h = (h * 31 + c.charCodeAt(0)) % 360
  return h
})
const bg = computed(() => props.color || `hsl(${hue.value} 55% 52%)`)
</script>

<template>
  <span
    class="feed-art"
    :class="`r-${rounded}`"
    :style="{ width: size + 'px', height: size + 'px', '--art-bg': bg, fontSize: Math.max(10, size * 0.38) + 'px' }"
  >
    <img v-if="src && !failed" :src="src" :alt="''" loading="lazy" @error="failed = true" />
    <span v-else class="mono" aria-hidden="true">{{ initials }}</span>
  </span>
</template>

<style scoped>
.feed-art {
  display: inline-grid; place-items: center; flex: none; overflow: hidden;
  background: linear-gradient(135deg, color-mix(in oklab, var(--art-bg) 85%, white), color-mix(in oklab, var(--art-bg) 80%, black));
  color: white; box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.06);
}
.feed-art img { width: 100%; height: 100%; object-fit: cover; display: block; background: var(--surface-2); }
.mono { font-weight: 700; letter-spacing: -0.02em; font-family: var(--font-ui); }
.r-sm { border-radius: var(--radius-sm); }
.r-md { border-radius: var(--radius-md); }
.r-lg { border-radius: var(--radius-lg); }
.r-full { border-radius: 999px; }
</style>
