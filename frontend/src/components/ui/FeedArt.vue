<script setup lang="ts">
/**
 * FeedArt — feed/podcast artwork with a tasteful monogram fallback. Props are a CONTRACT. OWNED BY FE-SHELL.
 * Props:
 *   src?: string | null      image URL (favicon or artwork). Falls back to monogram on null/error.
 *   title: string            used for the monogram initials and the deterministic fallback hue
 *   color?: string | null    artwork colour (#rrggbb from API image_color) — tints the fallback
 *   size?: number            px (default 40)
 *   rounded?: 'sm'|'md'|'lg'|'full'   (default 'md')
 */
import { computed, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{ src?: string | null; title: string; color?: string | null; size?: number; rounded?: 'sm' | 'md' | 'lg' | 'full' }>(),
  { size: 40, rounded: 'md' },
)
const failed = ref(false)
const loaded = ref(false)
watch(
  () => props.src,
  () => {
    failed.value = false
    loaded.value = false
  },
)

const initials = computed(() => {
  const words = (props.title || '?')
    .replace(/^(the|a|an)\s+/i, '')
    .replace(/[^\p{L}\p{N}\s]/gu, ' ')
    .split(/\s+/)
    .filter(Boolean)
  if (props.size < 28) return (words[0]?.[0] ?? '?').toUpperCase()
  return ((words[0]?.[0] ?? '?') + (words[1]?.[0] ?? '')).toUpperCase()
})
const hue = computed(() => {
  let h = 0
  for (const c of props.title || '') h = (h * 31 + c.charCodeAt(0)) % 360
  return h
})
// Artwork-derived colour is the documented exception to "tokens only".
const bg = computed(() => props.color || `hsl(${hue.value} 42% 50%)`)
const showImg = computed(() => !!props.src && !failed.value)
</script>

<template>
  <span
    class="feed-art"
    :class="[`r-${rounded}`, { 'has-img': showImg, loaded, small: size <= 26 }]"
    :style="{ width: size + 'px', height: size + 'px', '--art-bg': bg, fontSize: Math.max(9, size * 0.4) + 'px' }"
  >
    <img v-if="showImg" :src="src!" alt="" loading="lazy" decoding="async" @load="loaded = true" @error="failed = true" />
    <span v-else class="mono" aria-hidden="true">{{ initials }}</span>
  </span>
</template>

<style scoped>
.feed-art {
  position: relative; display: inline-grid; place-items: center; flex: none; overflow: hidden;
  background:
    radial-gradient(120% 90% at 20% 10%, color-mix(in oklab, var(--art-bg) 70%, white) 0%, transparent 60%),
    linear-gradient(150deg, color-mix(in oklab, var(--art-bg) 92%, white), color-mix(in oklab, var(--art-bg) 78%, black));
  color: white;
  isolation: isolate;
}
.feed-art::after {
  content: ''; position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
  box-shadow: inset 0 0 0 1px color-mix(in oklab, var(--text) 9%, transparent);
}
.feed-art.has-img { background: var(--surface-2); }
/* Favicons are often dark glyphs on transparency (GitHub, Medium…) and vanish on dark themes:
   give small artwork a soft light backing there. Opaque artwork is unaffected. */
:root[data-dark='true'] .feed-art.small.has-img.loaded { background: color-mix(in oklab, var(--text) 82%, var(--surface)); }
.feed-art img {
  width: 100%; height: 100%; object-fit: cover; display: block;
  opacity: 0; transition: opacity var(--dur) var(--ease);
}
.feed-art.loaded img { opacity: 1; }
.mono { font-weight: 680; letter-spacing: -0.03em; font-family: var(--font-ui); line-height: 1; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.18); }
.r-sm { border-radius: var(--radius-sm); }
.r-md { border-radius: var(--radius-md); }
.r-lg { border-radius: var(--radius-lg); }
.r-full { border-radius: 999px; }
</style>
