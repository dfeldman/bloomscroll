<script setup lang="ts">
// Live preview rendered with the *applied* global tokens — reflects every appearance change instantly.
import { computed } from 'vue'
import { Bookmark, Clock, Headphones, Play, Sparkles } from 'lucide-vue-next'
import { useSessionStore } from '@/stores/session'
import { activeThemeId, findTheme, FONTS } from '@/theme'

const session = useSessionStore()
const a = computed(() => session.appearance)
const themeName = computed(() => findTheme(activeThemeId.value, a.value)?.name ?? '—')
const readingName = computed(() => FONTS[a.value.reading_font]?.name ?? '')
</script>

<template>
  <aside class="preview" aria-label="Live preview">
    <div class="p-head">
      <span class="eyebrow">Live preview</span>
      <span class="p-theme">{{ themeName }} · {{ readingName }}</span>
    </div>

    <div class="p-stage">
      <article class="p-card">
        <div class="p-hero">
          <span class="p-hero-sun" />
          <span class="p-hero-hill one" />
          <span class="p-hero-hill two" />
        </div>
        <div class="p-body">
          <div class="p-meta">
            <span class="p-unread" aria-label="Unread" />
            <span class="p-feed-art">F</span>
            <span class="p-feed">Field Notes</span>
            <span class="p-dotsep">·</span>
            <span><Clock :size="12" /> 6 min</span>
          </div>
          <h3 class="p-title">The gardeners who plant forests for the next century</h3>
          <p class="p-excerpt">
            In a valley north of the city, a small group of volunteers is betting on patience — and on trees they will never see grow tall.
          </p>
          <div class="p-tags">
            <span class="chip">nature</span>
            <span class="chip chip-active"><Sparkles :size="12" /> climate</span>
          </div>
          <div class="p-actions">
            <button type="button" class="btn btn-primary btn-sm" tabindex="-1">Read article</button>
            <button type="button" class="btn btn-sm" tabindex="-1"><Bookmark :size="14" /> Save</button>
          </div>
        </div>
      </article>

      <div class="p-pod">
        <span class="p-pod-art"><Headphones :size="18" /></span>
        <div class="p-pod-text">
          <span class="p-pod-title">Ep. 42 — Listening to soil</span>
          <span class="p-pod-bar"><span /></span>
        </div>
        <span class="p-pod-play"><Play :size="14" /></span>
      </div>

      <div class="p-reading">
        <h4>Reading view</h4>
        <p>
          The first seedlings went in on a grey morning in March. Nobody spoke much; there was mud, and the slow rhythm of
          spade, sapling, heel. <a href="#" tabindex="-1" @click.prevent>Read the field journal</a> to follow a season of
          planting, row by careful row.
        </p>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.preview {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--bg-elevated);
}
.p-head { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-2); }
.p-theme { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.p-stage {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--bg);
  border: 1px solid var(--border);
}
.p-card {
  overflow: hidden;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}
.p-hero {
  position: relative;
  height: 96px;
  overflow: hidden;
  background: linear-gradient(170deg, var(--accent-soft), color-mix(in oklab, var(--unread) 22%, var(--surface-2)));
}
.p-hero-sun {
  position: absolute;
  top: 18px;
  right: 22%;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: color-mix(in oklab, var(--accent) 70%, var(--surface));
}
.p-hero-hill {
  position: absolute;
  bottom: -60px;
  width: 70%;
  height: 110px;
  border-radius: 50%;
}
.p-hero-hill.one { left: -10%; background: color-mix(in oklab, var(--accent) 35%, var(--surface-2)); }
.p-hero-hill.two { right: -15%; bottom: -70px; background: color-mix(in oklab, var(--text) 18%, var(--surface-2)); }
.p-body { display: flex; flex-direction: column; gap: var(--space-2); padding: var(--space-3) var(--space-4) var(--space-4); }
.p-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--fs-xs);
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}
.p-meta span { display: inline-flex; align-items: center; gap: 3px; }
.p-unread { width: 8px; height: 8px; border-radius: 50%; background: var(--unread); flex: none; }
.p-feed-art {
  width: 18px;
  height: 18px;
  border-radius: var(--radius-sm);
  justify-content: center;
  background: var(--accent);
  color: var(--accent-contrast);
  font-size: 10px;
  font-weight: 700;
}
.p-feed { color: var(--text-2); font-weight: 600; }
.p-title {
  margin: 0;
  font-family: var(--font-reading);
  font-size: calc(var(--fs-xl) * 0.95);
  font-weight: 600;
  line-height: 1.2;
  letter-spacing: -0.012em;
  color: var(--text);
}
.p-excerpt { margin: 0; color: var(--text-2); font-size: var(--fs-sm); line-height: 1.55; }
.p-tags { display: flex; gap: 6px; flex-wrap: wrap; }
.p-tags .chip { height: 26px; }
.p-actions { display: flex; gap: var(--space-2); margin-top: var(--space-1); }
.p-pod {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px solid var(--border);
}
.p-pod-art {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
  flex: none;
}
.p-pod-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.p-pod-title { font-size: var(--fs-sm); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.p-pod-bar { height: 4px; border-radius: 99px; background: var(--skeleton); overflow: hidden; }
.p-pod-bar span { display: block; width: 38%; height: 100%; background: var(--accent); border-radius: inherit; }
.p-pod-play {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--accent);
  color: var(--accent-contrast);
  flex: none;
}
.p-reading { padding: var(--space-2) var(--space-1) 0; }
.p-reading h4 { margin: 0 0 var(--space-1); font-size: var(--fs-xs); font-weight: 650; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-3); }
.p-reading p {
  margin: 0;
  max-width: var(--reading-width);
  font-family: var(--font-reading);
  font-size: var(--fs-reading);
  line-height: var(--reading-line-height);
  color: var(--text);
}
.p-reading a { color: var(--link); text-decoration: underline; text-decoration-color: color-mix(in oklab, var(--link) 40%, transparent); text-underline-offset: 3px; }
</style>
