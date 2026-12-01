<script setup lang="ts">
/**
 * LogoMark — BloomScroll's mark: a five-petal bloom rising out of a rolling wave/scroll. OWNED BY FE-SHELL.
 * Drawn with currentColor (layered opacities give depth), so set `color` on a parent (accent by default).
 * Props:
 *   size?: number         px (default 28)
 *   animated?: boolean    petals unfurl gently in a loop (used by the boot splash)
 *   tile?: boolean        sit the mark on a soft rounded tile
 */
withDefaults(defineProps<{ size?: number; animated?: boolean; tile?: boolean }>(), { size: 28 })
</script>

<template>
  <span class="logo-mark" :class="{ animated, tile }" :style="{ width: size + 'px', height: size + 'px' }" aria-hidden="true">
    <svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
      <g class="petals">
        <path class="p p-ol" d="M16 20.5C11.6 17.4 11.4 11 16 6.5C20.6 11 20.4 17.4 16 20.5Z" transform="rotate(-62 16 20.5)" />
        <path class="p p-or" d="M16 20.5C11.6 17.4 11.4 11 16 6.5C20.6 11 20.4 17.4 16 20.5Z" transform="rotate(62 16 20.5)" />
        <path class="p p-ml" d="M16 20.5C11.6 17.4 11.4 11 16 6.5C20.6 11 20.4 17.4 16 20.5Z" transform="rotate(-31 16 20.5)" />
        <path class="p p-mr" d="M16 20.5C11.6 17.4 11.4 11 16 6.5C20.6 11 20.4 17.4 16 20.5Z" transform="rotate(31 16 20.5)" />
        <path class="p p-c" d="M16 20.5C11.6 17.4 11.4 11 16 6.5C20.6 11 20.4 17.4 16 20.5Z" />
      </g>
      <path class="wave" d="M3.5 25.2C6.4 22.7 9.2 22.7 12 25.2C14.8 27.7 17.2 27.7 20 25.2C22.8 22.7 25.4 22.9 27.2 24.6C28.6 25.9 28.3 28 26.6 28.3C25.2 28.6 24.4 27.2 25.3 26.3" />
    </svg>
  </span>
</template>

<style scoped>
.logo-mark { display: inline-grid; place-items: center; flex: none; color: var(--accent); }
.logo-mark.tile {
  border-radius: 28%;
  background: radial-gradient(120% 120% at 30% 15%, color-mix(in oklab, var(--accent) 22%, var(--surface)), var(--accent-soft));
  box-shadow: inset 0 0 0 1px color-mix(in oklab, var(--accent) 18%, transparent), 0 6px 16px -8px color-mix(in oklab, var(--accent) 60%, transparent);
}
.logo-mark.tile svg { width: 72%; height: 72%; }
svg { width: 100%; height: 100%; display: block; overflow: visible; }
.p { fill: currentColor; transform-box: view-box; }
.p-ol, .p-or { opacity: 0.32; }
.p-ml, .p-mr { opacity: 0.55; }
.p-c { opacity: 0.95; }
.wave { stroke: currentColor; stroke-width: 2.1; stroke-linecap: round; stroke-linejoin: round; opacity: 0.9; }

@media (prefers-reduced-motion: no-preference) {
  .animated .petals { transform-origin: 16px 20.5px; animation: breathe 2.4s var(--ease) infinite; }
  .animated .wave { stroke-dasharray: 40; animation: wave 2.4s var(--ease) infinite; }
}
:root[data-reduce-motion] .animated .petals, :root[data-reduce-motion] .animated .wave { animation: none; }
@keyframes breathe {
  0%, 100% { transform: scale(0.88); opacity: 0.85; }
  50% { transform: scale(1.04); opacity: 1; }
}
@keyframes wave {
  0% { stroke-dashoffset: 40; }
  60%, 100% { stroke-dashoffset: 0; }
}
</style>
