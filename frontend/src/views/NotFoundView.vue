<script setup lang="ts">
// 404 — OWNED BY FE-SHELL.
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Inbox, Search } from 'lucide-vue-next'
import { requestSearchFocus } from '@/components/layout/shell'

const route = useRoute()
const router = useRouter()
function back() {
  if (window.history.state?.back) router.back()
  else router.push('/')
}
</script>

<template>
  <div class="nf">
    <div class="nf-card">
      <svg class="illus" viewBox="0 0 240 180" fill="none" aria-hidden="true">
        <!-- soil / scroll baseline -->
        <path class="ground" d="M24 150c32-12 64-12 96 0s64 12 96 0" />
        <path class="ground faint" d="M54 164c22-7 44-7 66 0s44 7 66 0" />
        <!-- drooping stem -->
        <path class="stem" d="M120 150c0-26 2-48 14-62 10-12 24-14 30-6" />
        <path class="leaf" d="M121 122c-14 0-24-8-27-20 14-1 24 7 27 20Z" />
        <path class="leaf soft" d="M124 108c10-6 22-4 28 4-11 6-22 5-28-4Z" />
        <!-- wilted bloom, hanging -->
        <g class="bloom" transform="translate(164 83) rotate(152)">
          <path class="petal back" d="M0 0C-8-6-9-18 0-28 9-18 8-6 0 0Z" transform="rotate(-48)" />
          <path class="petal back" d="M0 0C-8-6-9-18 0-28 9-18 8-6 0 0Z" transform="rotate(48)" />
          <path class="petal" d="M0 0C-8-6-9-18 0-28 9-18 8-6 0 0Z" />
        </g>
        <!-- a fallen petal -->
        <path class="petal fallen" d="M190 146c-6-1-10-6-9-12 6 0 10 5 9 12Z" />
      </svg>

      <p class="eyebrow">Error 404</p>
      <h1>This page hasn’t bloomed</h1>
      <p class="lede">
        We looked everywhere in the garden, but nothing grows at
        <code>{{ route.fullPath }}</code>. It may have been pruned, or the link was mistyped.
      </p>
      <div class="actions">
        <RouterLink to="/" class="btn btn-primary"><Inbox :size="17" /> Back to your feeds</RouterLink>
        <button class="btn" @click="back"><ArrowLeft :size="17" /> Go back</button>
        <button class="btn btn-ghost" @click="requestSearchFocus()"><Search :size="17" /> Search</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.nf {
  min-height: calc(100vh - var(--app-top-offset) - var(--app-bottom-offset));
  min-height: calc(100dvh - var(--app-top-offset) - var(--app-bottom-offset));
  display: grid; place-items: center; padding: var(--space-6) var(--space-4);
  background: radial-gradient(50% 40% at 50% 35%, var(--accent-softer), transparent 70%);
}
.nf-card { max-width: 540px; text-align: center; display: flex; flex-direction: column; align-items: center; }
.illus { width: min(300px, 80vw); height: auto; margin-bottom: var(--space-4); color: var(--accent); overflow: visible; }
.ground { stroke: var(--border-strong); stroke-width: 2.2; stroke-linecap: round; }
.ground.faint { opacity: 0.5; }
.stem { stroke: var(--text-3); stroke-width: 3; stroke-linecap: round; }
.leaf { fill: color-mix(in oklab, var(--success) 55%, var(--text-3)); opacity: 0.55; }
.leaf.soft { opacity: 0.35; }
.petal { fill: currentColor; opacity: 0.9; }
.petal.back { opacity: 0.45; }
.petal.fallen { opacity: 0.55; }
@media (prefers-reduced-motion: no-preference) {
  .fallen { animation: drift 4s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }
}
:root[data-reduce-motion] .fallen { animation: none; }
@keyframes drift { 0%, 100% { translate: 0 0; rotate: 0deg; } 50% { translate: 2px -2px; rotate: 10deg; } }
.eyebrow { margin: 0 0 var(--space-2); color: var(--accent); }
h1 { margin: 0 0 var(--space-3); font-family: var(--font-reading); font-size: clamp(1.8rem, 5vw, var(--fs-3xl)); font-weight: 600; letter-spacing: -0.025em; line-height: 1.1; }
.lede { margin: 0; color: var(--text-2); line-height: 1.6; max-width: 44ch; }
code {
  font-family: var(--font-mono); font-size: 0.82em; padding: 0.12em 0.4em; border-radius: var(--radius-sm);
  background: color-mix(in oklab, var(--text) 7%, transparent); color: var(--text); word-break: break-all;
}
.actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--space-2); margin-top: var(--space-5); }
</style>
