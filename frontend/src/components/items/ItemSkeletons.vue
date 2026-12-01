<script setup lang="ts">
// Shimmering placeholders shaped like each view mode. OWNED BY FE-READ.
import type { ViewMode } from '@/api/types'
withDefaults(defineProps<{ view: ViewMode; count?: number }>(), { count: 6 })
</script>

<template>
  <div class="sk" :class="`sk-${view}`" aria-busy="true" aria-label="Loading articles">
    <template v-if="view === 'list'">
      <div v-for="n in count * 2" :key="n" class="row">
        <span class="b dot" /><span class="b fav" />
        <div class="lines"><span class="b l1" :style="{ width: 40 + ((n * 37) % 45) + '%' }" /><span class="b l2" /></div>
        <span class="b time" />
      </div>
    </template>
    <div v-else-if="view === 'cards'" class="grid">
      <div v-for="n in count" :key="n" class="card">
        <span class="b img" />
        <div class="pad">
          <span class="b meta" />
          <span class="b t1" /><span class="b t2" :style="{ width: 50 + ((n * 29) % 40) + '%' }" />
          <span class="b ex" /><span class="b ex short" />
        </div>
      </div>
    </div>
    <template v-else-if="view === 'magazine'">
      <div class="lead">
        <span class="b img" />
        <div class="pad"><span class="b meta" /><span class="b big" /><span class="b big short" /><span class="b ex" /><span class="b ex" /></div>
      </div>
      <div class="mag-grid">
        <div v-for="n in 4" :key="n" class="mag-item">
          <div class="pad"><span class="b meta" /><span class="b t1" /><span class="b t2" /></div>
          <span class="b thumb" />
        </div>
      </div>
    </template>
    <template v-else>
      <div v-for="n in 2" :key="n" class="article">
        <div class="ahead"><span class="b fav lg" /><span class="b meta" /></div>
        <span class="b big" /><span class="b big short" />
        <span class="b hero" />
        <span v-for="p in 7" :key="p" class="b para" :style="{ width: p % 3 === 0 ? '72%' : '100%' }" />
      </div>
    </template>
  </div>
</template>

<style scoped>
.b {
  display: block; border-radius: var(--radius-sm);
  background: linear-gradient(90deg, var(--skeleton) 0%, color-mix(in oklab, var(--skeleton) 40%, transparent) 50%, var(--skeleton) 100%);
  background-size: 200% 100%;
  animation: shimmer 1.4s var(--ease) infinite;
}
@keyframes shimmer { from { background-position: 100% 0; } to { background-position: -100% 0; } }
:root[data-reduce-motion] .b { animation: none; }
@media (prefers-reduced-motion: reduce) { .b { animation: none; } }

/* list */
.row { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) var(--space-4); border-bottom: 1px solid var(--border); }
.dot { width: 8px; height: 8px; border-radius: 50%; }
.fav { width: 20px; height: 20px; border-radius: var(--radius-sm); flex: none; }
.fav.lg { width: 32px; height: 32px; border-radius: var(--radius-md); }
.lines { flex: 1; display: flex; flex-direction: column; gap: 8px; }
.l1 { height: 14px; }
.l2 { height: 10px; width: 85%; opacity: 0.6; }
.time { width: 28px; height: 10px; }

/* cards */
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 290px), 1fr)); gap: var(--space-4); padding: var(--space-4); }
.card { border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; background: var(--surface); }
.card .img { aspect-ratio: 16 / 9; border-radius: 0; }
.pad { padding: var(--space-4); display: flex; flex-direction: column; gap: 9px; flex: 1; }
.meta { height: 10px; width: 40%; }
.t1 { height: 18px; }
.t2 { height: 18px; }
.ex { height: 10px; opacity: 0.6; }
.ex.short { width: 60%; }

/* magazine */
.lead { display: grid; gap: var(--space-4); padding: var(--space-4); }
.lead .img { aspect-ratio: 16 / 9; border-radius: var(--radius-lg); }
.big { height: 30px; }
.big.short { width: 65%; }
.mag-grid { display: grid; gap: var(--space-2) var(--space-5); padding: 0 var(--space-4); }
.mag-item { display: flex; gap: var(--space-3); border-top: 1px solid var(--border); padding: var(--space-3) 0; }
.mag-item .pad { padding: 0; }
.thumb { width: 96px; height: 96px; border-radius: var(--radius-md); flex: none; }
@container (min-width: 720px) {
  .lead { grid-template-columns: 1.4fr 1fr; align-items: center; }
  .mag-grid { grid-template-columns: 1fr 1fr; }
}

/* continuous */
.article { max-width: calc(var(--reading-width) + 2 * var(--space-5)); margin: 0 auto; padding: var(--space-6) var(--space-5); display: flex; flex-direction: column; gap: 12px; }
.ahead { display: flex; align-items: center; gap: var(--space-3); margin-bottom: 6px; }
.ahead .meta { width: 30%; }
.hero { aspect-ratio: 16 / 9; border-radius: var(--radius-lg); margin: 12px 0; }
.para { height: 13px; opacity: 0.7; }
</style>
