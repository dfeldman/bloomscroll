<script setup lang="ts">
// A tiny, fully rendered fake BloomScroll window painted with a given palette.
import { computed } from 'vue'
import type { ThemePalette } from '@/api/types'
import { scopedThemeStyle } from '@/theme'

const props = withDefaults(
  defineProps<{ palette: ThemePalette; readingFont?: string; uiFont?: string; headline?: string; large?: boolean }>(),
  { headline: 'The slow art of reading' },
)
const style = computed(() => scopedThemeStyle(props.palette, { ui: props.uiFont, reading: props.readingFont }))
</script>

<template>
  <div class="mini" :class="{ large }" :style="style" aria-hidden="true">
    <div class="m-side">
      <span class="m-logo" />
      <i class="m-nav active" />
      <i class="m-nav" />
      <i class="m-nav short" />
      <i class="m-nav" />
    </div>
    <div class="m-main">
      <div class="m-top"><i class="m-search" /><span class="m-avatar" /></div>
      <div class="m-card">
        <div class="m-thumb" />
        <div class="m-body">
          <div class="m-meta"><span class="m-dot" /><i class="m-line meta" /></div>
          <div class="m-title">{{ headline }}</div>
          <i class="m-line" />
          <i class="m-line short" />
          <div class="m-actions">
            <span class="m-pill">Read</span>
            <span class="m-link">Save</span>
          </div>
        </div>
      </div>
      <div class="m-card ghost">
        <div class="m-meta"><span class="m-dot read" /><i class="m-line meta" /></div>
        <i class="m-line t2" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.mini {
  --u: 1px;
  position: relative;
  display: flex;
  aspect-ratio: 16 / 10.5;
  width: 100%;
  overflow: hidden;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-ui);
  border-radius: inherit;
  container-type: inline-size;
}
.m-side {
  flex: 0 0 24%;
  display: flex;
  flex-direction: column;
  gap: 6%;
  padding: 7% 4.5%;
  background: var(--bg-elevated);
  border-right: 1px solid var(--border);
}
.m-logo {
  width: 32%;
  aspect-ratio: 1;
  border-radius: 30%;
  background: var(--accent);
  margin-bottom: 8%;
}
.m-nav {
  display: block;
  height: 5cqi;
  max-height: 9px;
  border-radius: 99px;
  background: color-mix(in oklab, var(--text-3) 45%, transparent);
}
.m-nav.active { background: var(--accent-soft); box-shadow: inset 2cqi 0 0 var(--accent); }
.m-nav.short { width: 65%; }
.m-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5%;
  padding: 5% 6%;
}
.m-top { display: flex; align-items: center; gap: 6%; }
.m-search {
  flex: 1;
  height: 7cqi;
  border-radius: 99px;
  background: var(--surface-2);
  border: 1px solid var(--border);
}
.m-avatar { width: 7cqi; height: 7cqi; border-radius: 50%; background: var(--unread); opacity: 0.85; }
.m-card {
  display: flex;
  gap: 5%;
  padding: 5%;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 6cqi;
  box-shadow: 0 1px 2px color-mix(in oklab, var(--text) 8%, transparent);
}
.m-card.ghost { flex-direction: column; gap: 2cqi; padding: 4% 5%; opacity: 0.9; }
.m-thumb {
  flex: 0 0 26%;
  border-radius: 4cqi;
  background:
    radial-gradient(circle at 30% 30%, color-mix(in oklab, var(--accent) 55%, var(--surface)) 0 22%, transparent 23%),
    linear-gradient(160deg, color-mix(in oklab, var(--accent) 30%, var(--surface-2)), color-mix(in oklab, var(--unread) 25%, var(--bg-elevated)));
}
.m-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2.6cqi; }
.m-meta { display: flex; align-items: center; gap: 2.5cqi; }
.m-dot { flex: none; width: 3.2cqi; height: 3.2cqi; border-radius: 50%; background: var(--unread); }
.m-dot.read { background: transparent; border: 1px solid var(--border-strong); }
.m-line {
  display: block;
  height: 2.6cqi;
  border-radius: 99px;
  background: color-mix(in oklab, var(--text-2) 40%, transparent);
}
.m-line.meta { width: 40%; background: color-mix(in oklab, var(--text-3) 50%, transparent); }
.m-line.short { width: 60%; }
.m-line.t2 { width: 80%; }
.m-title {
  font-family: var(--font-reading);
  font-size: 7.4cqi;
  font-weight: 600;
  line-height: 1.08;
  letter-spacing: -0.01em;
  color: var(--text);
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.m-actions { display: flex; align-items: center; gap: 4cqi; margin-top: 1cqi; }
.m-pill {
  padding: 1cqi 3.6cqi;
  border-radius: 99px;
  background: var(--accent);
  color: var(--accent-contrast);
  font-size: 4.2cqi;
  font-weight: 650;
  line-height: 1.3;
}
.m-link { font-size: 4.2cqi; font-weight: 600; color: var(--link); }
</style>
