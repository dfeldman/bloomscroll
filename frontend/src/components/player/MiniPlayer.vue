<script setup lang="ts">
// Persistent mini player docked at the bottom. Prop-less; mounted globally by App.vue. OWNED BY FE-POD.
//
// Positioning (CSS only): uses the shell's --app-left-offset (sidebar/rail width) and --app-nav-offset
// (mobile tab bar + safe area). The shell reserves --app-bottom-offset for page content.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { AlertCircle, ChevronUp, ListMusic, RotateCcw, RotateCw } from 'lucide-vue-next'
import FeedArt from '@/components/ui/FeedArt.vue'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import PlayButton from './PlayButton.vue'
import Scrubber from './Scrubber.vue'
import { episodeArt, episodeColor, formatClock, formatRate, formatRemaining } from './format'

const player = usePlayerStore()
const session = useSessionStore()
const ui = useUiStore()

const item = computed(() => player.current)
const art = computed(() => episodeArt(item.value))
const tint = computed(() => (session.appearance.tint_with_artwork ? episodeColor(item.value) : null))
const styleVars = computed(() => (tint.value ? { '--art': tint.value } : {}))
const back = computed(() => session.podcast.skip_back_seconds || 15)
const fwd = computed(() => session.podcast.skip_forward_seconds || 30)

// --- marquee for long titles
const titleBox = ref<HTMLElement | null>(null)
const titleText = ref<HTMLElement | null>(null)
const overflow = ref(0)
function measure() {
  const box = titleBox.value
  const txt = titleText.value
  overflow.value = box && txt ? Math.max(0, txt.scrollWidth - box.clientWidth) : 0
}
const ro: ResizeObserver | null = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null
watch(titleBox, (el, old) => {
  if (old) ro?.unobserve(old)
  if (el) ro?.observe(el)
  nextTick(measure)
}, { flush: "post" })
watch(() => item.value?.id, () => nextTick(measure))
onBeforeUnmount(() => ro?.disconnect())

function expand() {
  ui.playerExpanded = true
}
</script>

<template>
  <Transition name="mini-up">
    <div v-if="item" class="mini-wrap" :class="{ tinted: !!tint }" :style="styleVars">
      <div class="mini" role="region" aria-label="Now playing">
        <Scrubber
          class="mini-scrub"
          variant="line"
          :position="player.position"
          :duration="player.duration"
          :buffered="player.buffered"
          label="Seek episode"
          @seek="player.seek"
        />
        <button class="info" type="button" aria-label="Open player" @click="expand">
          <span class="art">
            <FeedArt :src="art" :title="item.feed_title || item.title || ''" :color="episodeColor(item)" :size="48" rounded="md" />
            <span v-if="player.playing && !player.loading" class="eq" aria-hidden="true"><i /><i /><i /></span>
          </span>
          <span class="text">
            <span ref="titleBox" class="title-box" :class="{ marquee: overflow > 0 && player.playing }" :style="{ '--shift': `-${overflow + 24}px` }">
              <span ref="titleText" class="title">{{ item.title || 'Untitled episode' }}</span>
            </span>
            <span class="sub">
              <template v-if="player.error"><AlertCircle :size="12" class="err-ico" /> <span class="err">{{ player.error }}</span></template>
              <template v-else>
                <span class="feed">{{ item.feed_title }}</span>
                <span class="dot" aria-hidden="true">·</span>
                <span class="time">{{ formatRemaining(player.position, player.duration) || formatClock(player.position) }}</span>
              </template>
            </span>
          </span>
        </button>

        <div class="controls">
          <button class="icon-btn ctl skip hide-xs" type="button" :aria-label="`Back ${back} seconds`" :title="`Back ${back}s`" @click="player.skipBack()">
            <RotateCcw :size="20" /><span class="skip-n">{{ back }}</span>
          </button>
          <PlayButton
            :playing="player.playing"
            :loading="player.loading"
            :size="44"
            @click="player.error ? player.retry() : player.toggle()"
          />
          <button class="icon-btn ctl skip" type="button" :aria-label="`Forward ${fwd} seconds`" :title="`Forward ${fwd}s`" @click="player.skipForward()">
            <RotateCw :size="20" /><span class="skip-n">{{ fwd }}</span>
          </button>
        </div>

        <div class="extras">
          <button class="rate chip" type="button" title="Playback speed" @click="expand">{{ formatRate(player.rate) }}</button>
          <button class="icon-btn queue-btn" type="button" :aria-label="`Up next (${player.queue.length})`" title="Up next" @click="expand">
            <ListMusic :size="20" />
            <span v-if="player.queue.length" class="badge">{{ player.queue.length }}</span>
          </button>
        </div>
        <button class="icon-btn expand" type="button" aria-label="Expand player" title="Expand player" @click="expand">
          <ChevronUp :size="22" />
        </button>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.mini-wrap {
  --art: var(--accent);
  position: fixed; z-index: 40; right: 0;
  left: var(--app-left-offset, 0px);
  bottom: var(--app-nav-offset, var(--safe-bottom));
  height: var(--player-height);
  padding: 0 var(--space-2) var(--space-2);
  pointer-events: none;
}
.mini {
  pointer-events: auto; position: relative; height: 100%;
  display: flex; align-items: center; gap: var(--space-2);
  padding: 0 var(--space-2) 0 var(--space-2);
  border-radius: var(--radius-lg); overflow: hidden;
  border: 1px solid var(--border);
  background:
    linear-gradient(100deg, color-mix(in oklab, var(--art) 9%, transparent), color-mix(in oklab, var(--art) 3%, transparent) 60%),
    color-mix(in oklab, var(--surface) 82%, transparent);
  -webkit-backdrop-filter: blur(22px) saturate(1.6);
  backdrop-filter: blur(22px) saturate(1.6);
  box-shadow: var(--shadow-lg);
}
.tinted .mini {
  background:
    linear-gradient(100deg, color-mix(in oklab, var(--art) 22%, transparent), color-mix(in oklab, var(--art) 7%, transparent) 70%),
    color-mix(in oklab, var(--surface) 76%, transparent);
}
.mini-scrub { position: absolute; left: 0; right: 0; top: 0; z-index: 2; }

.info {
  flex: 1; min-width: 0; display: flex; align-items: center; gap: var(--space-3);
  height: 100%; padding: 0; border: none; background: none; cursor: pointer; text-align: left; color: inherit;
}
.art { position: relative; display: grid; flex: none; border-radius: var(--radius-md); box-shadow: var(--shadow-sm); }
.eq {
  position: absolute; right: 4px; bottom: 4px; display: flex; align-items: flex-end; gap: 2px; height: 12px;
  padding: 2px 3px; border-radius: 4px; background: color-mix(in oklab, var(--bg) 70%, transparent);
  backdrop-filter: blur(6px);
}
.eq i { display: block; width: 2px; height: 100%; background: var(--accent); border-radius: 1px; animation: eq 1s var(--ease) infinite; transform-origin: bottom; }
.eq i:nth-child(2) { animation-delay: -0.35s; }
.eq i:nth-child(3) { animation-delay: -0.7s; }
@keyframes eq { 0%, 100% { transform: scaleY(0.3); } 50% { transform: scaleY(1); } }
:root[data-reduce-motion] .eq i { animation: none; transform: scaleY(0.7); }
@media (prefers-reduced-motion: reduce) { .eq i { animation: none; transform: scaleY(0.7); } }

.text { min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.title-box { overflow: hidden; white-space: nowrap; mask-image: linear-gradient(90deg, #000 85%, transparent); -webkit-mask-image: linear-gradient(90deg, #000 85%, transparent); }
.title-box:not(.marquee) { mask-image: none; -webkit-mask-image: none; }
.title { display: inline-block; font-size: var(--fs-md); font-weight: 600; color: var(--text); letter-spacing: -0.005em; }
.title-box:not(.marquee) .title { display: block; overflow: hidden; text-overflow: ellipsis; }
.marquee .title { animation: marquee 14s linear infinite; padding-right: 24px; }
@keyframes marquee { 0%, 18% { transform: translateX(0); } 82%, 100% { transform: translateX(var(--shift)); } }
:root[data-reduce-motion] .marquee .title { animation: none; }
@media (prefers-reduced-motion: reduce) { .marquee .title { animation: none; } }
.sub { display: flex; align-items: center; gap: 5px; min-width: 0; font-size: var(--fs-xs); color: var(--text-2); white-space: nowrap; }
.feed { overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.dot { color: var(--text-3); }
.time { color: var(--text-3); font-variant-numeric: tabular-nums; flex: none; }
.err { color: var(--danger); overflow: hidden; text-overflow: ellipsis; }
.err-ico { color: var(--danger); flex: none; }

.controls { display: flex; align-items: center; gap: 2px; flex: none; }
.skip { position: relative; color: var(--text); }
.skip-n { position: absolute; font-size: 8px; font-weight: 750; top: 50%; left: 50%; transform: translate(-50%, -38%); font-variant-numeric: tabular-nums; }
.extras { display: none; align-items: center; gap: var(--space-1); flex: none; }
.rate { font-variant-numeric: tabular-nums; background: transparent; }
.queue-btn { position: relative; }
.badge {
  position: absolute; top: 4px; right: 3px; min-width: 16px; height: 16px; padding: 0 4px; border-radius: 999px;
  background: var(--accent); color: var(--accent-contrast); font-size: 10px; font-weight: 700; line-height: 16px; text-align: center;
}
.expand { display: none; }

@media (max-width: 419px) {
  .hide-xs { display: none; }
}
@media (min-width: 768px) {
  .mini-wrap { padding: 0 var(--space-3) var(--space-2); }
  .mini { padding: 0 var(--space-2) 0 var(--space-2); gap: var(--space-3); }
  .controls { position: absolute; left: 50%; transform: translateX(-50%); gap: var(--space-1); }
  .info { flex: 0 1 calc(50% - 110px); }
  .extras { display: flex; margin-left: auto; }
  .expand { display: inline-grid; }
}

.mini-up-enter-active, .mini-up-leave-active { transition: transform var(--dur-slow) var(--ease-spring), opacity var(--dur) var(--ease); }
.mini-up-enter-from, .mini-up-leave-to { transform: translateY(calc(100% + 24px)); opacity: 0; }
</style>
