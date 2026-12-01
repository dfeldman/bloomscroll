<script setup lang="ts">
/** Boot splash shown while session + library load. Fades in after a short delay to avoid flashing on fast loads. */
import LogoMark from '@/components/ui/LogoMark.vue'
</script>

<template>
  <div class="splash" role="status" aria-label="Loading BloomScroll">
    <div class="splash-inner">
      <div class="halo"><LogoMark :size="64" animated /></div>
      <div class="word">Bloom<em>Scroll</em></div>
      <div class="bar"><span /></div>
    </div>
  </div>
</template>

<style scoped>
.splash {
  position: fixed; inset: 0; z-index: 500; display: grid; place-items: center;
  background:
    radial-gradient(60% 50% at 50% 42%, var(--accent-softer), transparent 70%),
    var(--bg);
}
.splash-inner { display: flex; flex-direction: column; align-items: center; gap: 18px; opacity: 0; animation: in 500ms var(--ease) 180ms forwards; }
.halo {
  width: 112px; height: 112px; display: grid; place-items: center; border-radius: 34%;
  background: radial-gradient(120% 120% at 30% 15%, color-mix(in oklab, var(--accent) 16%, var(--surface)), var(--surface));
  box-shadow: var(--shadow-md), inset 0 0 0 1px var(--border);
}
.word { font-family: var(--font-reading); font-size: 28px; font-weight: 620; letter-spacing: -0.02em; color: var(--text); }
.word em { font-style: italic; font-weight: 500; color: var(--accent); }
.bar { width: 120px; height: 3px; border-radius: 999px; background: var(--skeleton); overflow: hidden; }
.bar span { display: block; width: 40%; height: 100%; border-radius: inherit; background: var(--accent); animation: slide 1.3s var(--ease) infinite; }
@keyframes in { from { opacity: 0; transform: translateY(6px) scale(0.98); } to { opacity: 1; transform: none; } }
@keyframes slide { from { transform: translateX(-110%); } to { transform: translateX(260%); } }
</style>
