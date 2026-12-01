<script setup lang="ts">
// Full-screen / large-panel player. Prop-less; mounted globally by App.vue; shown when ui.playerExpanded.
// OWNED BY FE-POD.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { AlertCircle, Check, ChevronDown, Gauge, ListMusic, Minus, Moon, Plus, RotateCcw, RotateCw, ScrollText, SkipForward, X } from 'lucide-vue-next'
import FeedArt from '@/components/ui/FeedArt.vue'
import type { ItemSummary } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import PlayButton from './PlayButton.vue'
import QueueList from './QueueList.vue'
import Scrubber from './Scrubber.vue'
import ShowNotes from './ShowNotes.vue'
import { episodeArt, episodeColor, episodeLabel, formatClock, formatEpisodeDate, formatRate } from './format'

const player = usePlayerStore()
const session = useSessionStore()
const ui = useUiStore()

const item = computed(() => player.current)
const open = computed(() => ui.playerExpanded && !!item.value)
const art = computed(() => episodeArt(item.value))
const color = computed(() => episodeColor(item.value))
const tint = computed(() => (session.appearance.tint_with_artwork ? color.value : null))
const back = computed(() => session.podcast.skip_back_seconds || 15)
const fwd = computed(() => session.podcast.skip_forward_seconds || 30)
const meta = computed(() => {
  const it = item.value
  if (!it) return ''
  return [formatEpisodeDate(it.published_at), episodeLabel(it as ItemSummary)].filter(Boolean).join(' · ')
})

const RATES = [0.8, 1, 1.1, 1.2, 1.3, 1.5, 1.75, 2, 2.5, 3]
const SLEEP = [15, 30, 45, 60]
const panel = ref<'speed' | 'sleep' | null>(null)
const tab = ref<'queue' | 'notes'>('notes')
const sheetY = ref(0) // swipe-to-close offset (mobile)
const swiping = ref(false)

function close() {
  ui.playerExpanded = false
}
// Desktop (>= 900px): speed / sleep open as compact popovers anchored above their pill, so the layout
// never jumps. Phones keep the inline panel (the sheet scrolls), brought into view when opened.
const isWide = () => typeof window !== 'undefined' && window.matchMedia('(min-width: 900px)').matches
function togglePanel(p: 'speed' | 'sleep', e?: MouseEvent) {
  panel.value = panel.value === p ? null : p
  if (!panel.value || isWide()) return
  const host = (e?.currentTarget as HTMLElement | undefined)?.closest('.fp-main, .fp-body')
  nextTick(() => host?.querySelector('.panel')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }))
}
// Outside click closes the desktop popover (clicks on the pills themselves toggle via togglePanel).
function onDocPointer(e: PointerEvent) {
  if (!panel.value || !isWide()) return
  const t = e.target as HTMLElement | null
  if (t?.closest('.panel, .pill')) return
  panel.value = null
}
watch(panel, (p) => {
  if (typeof document === 'undefined') return
  if (p) document.addEventListener('pointerdown', onDocPointer, true)
  else document.removeEventListener('pointerdown', onDocPointer, true)
})
function setSleep(m: number | 'episode' | null) {
  player.setSleepTimer(m)
  panel.value = null
  if (m != null) ui.toast(m === 'episode' ? 'Pausing at the end of this episode' : `Sleep timer set for ${m} minutes`, 'info')
}
const sleepLabel = computed(() => {
  const s = player.sleep
  if (!s) return 'Sleep'
  if (s.kind === 'episode') return 'Ep. end'
  return formatClock(player.sleepRemaining)
})

// --- open/close side effects: Esc, scroll lock, reset tab
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && !e.defaultPrevented) {
    if (panel.value) panel.value = null
    else close()
  }
}
let prevOverflow = ''
watch(
  open,
  (o) => {
    if (typeof document === 'undefined') return
    if (o) {
      document.addEventListener('keydown', onKey)
      prevOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
      tab.value = player.queue.length ? 'queue' : 'notes'
      panel.value = null
    } else {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prevOverflow
      sheetY.value = 0
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.removeEventListener('pointerdown', onDocPointer, true)
  document.body.style.overflow = prevOverflow
})

// --- swipe down to close (mobile sheet)
const scroller = ref<HTMLElement | null>(null)
let touchStartY = 0
let touchActive = false
function onTouchStart(e: TouchEvent) {
  if (window.innerWidth >= 900) return
  const t = e.target as HTMLElement
  if (t.closest('[role="slider"], .grip, .no-swipe')) return
  if ((scroller.value?.scrollTop ?? 0) > 0) return
  touchActive = true
  touchStartY = e.touches[0].clientY
}
function onTouchMove(e: TouchEvent) {
  if (!touchActive) return
  const dy = e.touches[0].clientY - touchStartY
  if (dy <= 0 || (scroller.value?.scrollTop ?? 0) > 0) {
    if (swiping.value) sheetY.value = 0
    swiping.value = false
    return
  }
  swiping.value = true
  sheetY.value = dy * 0.9
  if (e.cancelable) e.preventDefault()
}
function onTouchEnd() {
  if (!touchActive) return
  touchActive = false
  const shouldClose = sheetY.value > 120
  swiping.value = false
  if (shouldClose) close()
  else sheetY.value = 0
}
const sheetStyle = computed(() => {
  const s: Record<string, string> = {}
  if (tint.value) s['--art'] = tint.value
  if (sheetY.value) s.transform = `translateY(${sheetY.value}px)`
  return s
})
</script>

<template>
  <Teleport to="body">
    <Transition name="fp">
      <div v-if="open && item" class="fp-backdrop" @click.self="close">
        <section
          class="fp"
          :class="{ tinted: !!tint, swiping, paused: !player.playing }"
          :style="sheetStyle"
          role="dialog"
          aria-modal="true"
          aria-label="Now playing"
          @touchstart.passive="onTouchStart"
          @touchmove="onTouchMove"
          @touchend="onTouchEnd"
          @touchcancel="onTouchEnd"
        >
          <div class="fp-bg" aria-hidden="true">
            <img v-if="art && tint" :src="art" alt="" class="fp-bg-img" />
          </div>
          <div class="grabber" aria-hidden="true" />
          <header class="fp-top">
            <button class="icon-btn" type="button" aria-label="Minimize player" title="Minimize (Esc)" @click="close"><ChevronDown :size="24" /></button>
            <div class="fp-top-mid">
              <span class="eyebrow">Now playing</span>
            </div>
            <button class="icon-btn" type="button" aria-label="Stop and close player" title="Stop & close" @click="player.stop()"><X :size="20" /></button>
          </header>

          <div ref="scroller" class="fp-body">
            <div class="fp-main">
              <div class="big-art">
                <FeedArt :src="art" :title="item.feed_title || item.title || ''" :color="color" :size="320" rounded="lg" />
              </div>

              <div class="titles">
                <p v-if="meta" class="ep-meta">{{ meta }}</p>
                <h2 class="ep-title">{{ item.title || 'Untitled episode' }}</h2>
                <RouterLink class="show-link" :to="`/podcast/${item.subscription_id}`" @click="close">{{ item.feed_title }}</RouterLink>
              </div>

              <div class="scrub-wrap no-swipe">
                <Scrubber
                  variant="full"
                  :position="player.position"
                  :duration="player.duration"
                  :buffered="player.buffered"
                  label="Seek episode"
                  @seek="player.seek"
                />
                <div class="times">
                  <span>{{ formatClock(player.position) }}</span>
                  <span v-if="player.loading" class="buffering">Buffering…</span>
                  <span>-{{ formatClock(player.remaining) }}</span>
                </div>
              </div>

              <div v-if="player.error" class="err-box" role="alert">
                <AlertCircle :size="16" />
                <span>{{ player.error }}</span>
                <button class="btn btn-sm" type="button" @click="player.retry()">Retry</button>
              </div>

              <div class="transport-wrap">
              <div class="transport">
                <button class="pill" :class="{ on: panel === 'speed' || player.rate !== 1 }" type="button" title="Playback speed" :aria-expanded="panel === 'speed'" @click="togglePanel('speed', $event)">
                  <Gauge :size="16" /><span>{{ formatRate(player.rate) }}</span>
                </button>
                <button class="icon-btn big-skip" type="button" :aria-label="`Back ${back} seconds`" @click="player.skipBack()">
                  <RotateCcw :size="34" :stroke-width="1.6" /><span class="skip-n">{{ back }}</span>
                </button>
                <PlayButton
                  :playing="player.playing"
                  :loading="player.loading"
                  :size="76"
                  variant="contrast"
                  @click="player.error ? player.retry() : player.toggle()"
                />
                <button class="icon-btn big-skip" type="button" :aria-label="`Forward ${fwd} seconds`" @click="player.skipForward()">
                  <RotateCw :size="34" :stroke-width="1.6" /><span class="skip-n">{{ fwd }}</span>
                </button>
                <button class="pill" :class="{ on: panel === 'sleep' || !!player.sleep }" type="button" title="Sleep timer" :aria-expanded="panel === 'sleep'" @click="togglePanel('sleep', $event)">
                  <Moon :size="16" /><span class="tnum">{{ sleepLabel }}</span>
                </button>
              </div>

              <Transition name="panel">
                <div v-if="panel === 'speed'" class="panel panel-speed no-swipe" role="group" aria-label="Playback speed">
                  <div class="panel-head">
                    <span class="eyebrow">Playback speed</span>
                    <div class="stepper">
                      <button class="icon-btn sm" type="button" aria-label="Slower" @click="player.setRate(player.rate - 0.05)"><Minus :size="16" /></button>
                      <span class="rate-val">{{ formatRate(player.rate) }}</span>
                      <button class="icon-btn sm" type="button" aria-label="Faster" @click="player.setRate(player.rate + 0.05)"><Plus :size="16" /></button>
                    </div>
                  </div>
                  <div class="chips">
                    <button
                      v-for="r in RATES"
                      :key="r"
                      type="button"
                      class="chip"
                      :class="{ 'chip-active': Math.abs(player.rate - r) < 0.001 }"
                      @click="player.setRate(r)"
                    >{{ formatRate(r) }}</button>
                  </div>
                </div>
                <div v-else-if="panel === 'sleep'" class="panel panel-sleep no-swipe" role="group" aria-label="Sleep timer">
                  <div class="panel-head">
                    <span class="eyebrow">Sleep timer</span>
                    <span v-if="player.sleep" class="muted tnum">{{ player.sleep.kind === 'episode' ? 'At end of episode' : `${formatClock(player.sleepRemaining)} left` }}</span>
                  </div>
                  <div class="chips">
                    <button type="button" class="chip" :class="{ 'chip-active': !player.sleep }" @click="setSleep(null)">Off</button>
                    <button
                      v-for="m in SLEEP"
                      :key="m"
                      type="button"
                      class="chip"
                      :class="{ 'chip-active': player.sleep?.kind === 'time' && player.sleep.minutes === m }"
                      @click="setSleep(m)"
                    >{{ m }} min</button>
                    <button type="button" class="chip" :class="{ 'chip-active': player.sleep?.kind === 'episode' }" @click="setSleep('episode')">
                      End of episode
                    </button>
                  </div>
                </div>
              </Transition>
              </div>

              <div class="sub-actions">
                <button class="btn btn-ghost btn-sm" type="button" :disabled="!player.queue.length" @click="player.next()">
                  <SkipForward :size="15" /> Next episode
                </button>
                <button class="btn btn-ghost btn-sm" type="button" @click="player.markPlayed(item as ItemSummary, true); player.queue.length ? player.next() : player.pause()">
                  <Check :size="15" /> Mark played
                </button>
              </div>
            </div>

            <aside class="fp-side">
              <div class="tabs" role="tablist">
                <button role="tab" type="button" class="tab" :class="{ active: tab === 'queue' }" :aria-selected="tab === 'queue'" @click="tab = 'queue'">
                  <ListMusic :size="16" /> Up next
                  <span v-if="player.queue.length" class="count">{{ player.queue.length }}</span>
                </button>
                <button role="tab" type="button" class="tab" :class="{ active: tab === 'notes' }" :aria-selected="tab === 'notes'" @click="tab = 'notes'">
                  <ScrollText :size="16" /> Show notes
                </button>
              </div>
              <div class="side-body">
                <QueueList v-if="tab === 'queue'" />
                <ShowNotes v-else :item-id="item.id" :item="item as ItemSummary" />
              </div>
            </aside>
          </div>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.fp-backdrop {
  position: fixed; inset: 0; z-index: 90; background: var(--overlay);
  -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px);
}
.fp {
  --art: var(--accent);
  position: absolute; inset: 0; display: flex; flex-direction: column; overflow: hidden;
  background: var(--bg); color: var(--text);
  transition: transform var(--dur-slow) var(--ease);
  padding-top: env(safe-area-inset-top, 0px);
}
.fp.swiping { transition: none; }
.fp-bg { position: absolute; inset: 0; z-index: 0; pointer-events: none; overflow: hidden;
  background:
    radial-gradient(120% 70% at 50% -10%, color-mix(in oklab, var(--art) 14%, var(--bg)) 0%, transparent 70%),
    var(--bg);
}
.tinted .fp-bg {
  background:
    radial-gradient(110% 65% at 30% -5%, color-mix(in oklab, var(--art) 34%, var(--bg)) 0%, transparent 72%),
    radial-gradient(90% 60% at 100% 100%, color-mix(in oklab, var(--art) 16%, var(--bg)) 0%, transparent 70%),
    linear-gradient(180deg, color-mix(in oklab, var(--art) 20%, var(--bg)), var(--bg) 80%);
}
.fp-bg-img {
  position: absolute; inset: -20%; width: 140%; height: 140%; object-fit: cover;
  filter: blur(80px) saturate(1.4); opacity: 0.22; transform: translateZ(0);
}
.fp > *:not(.fp-bg) { position: relative; z-index: 1; }
.grabber { width: 40px; height: 5px; border-radius: 999px; background: var(--border-strong); margin: var(--space-2) auto 0; flex: none; }
.fp-top { display: flex; align-items: center; justify-content: space-between; padding: 0 var(--space-2); flex: none; }
.fp-top .icon-btn { width: 44px; height: 44px; color: var(--text); }
.fp-top-mid { text-align: center; min-width: 0; }

.fp-body { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; padding-bottom: calc(var(--space-6) + var(--safe-bottom)); }
.fp-main { display: flex; flex-direction: column; align-items: center; padding: var(--space-2) var(--space-5) var(--space-4); max-width: 560px; margin: 0 auto; }

.big-art {
  width: min(78vw, 46vh, 360px); aspect-ratio: 1; margin: var(--space-3) 0 var(--space-5);
  border-radius: var(--radius-lg);
  box-shadow: 0 24px 60px color-mix(in oklab, var(--art) 30%, transparent), var(--shadow-lg);
  transition: transform var(--dur-slow) var(--ease-spring), box-shadow var(--dur-slow) var(--ease);
}
.paused .big-art { transform: scale(0.9); box-shadow: var(--shadow-md); }
.big-art :deep(.feed-art) { width: 100% !important; height: 100% !important; }

.titles { width: 100%; text-align: center; }
.ep-meta { margin: 0 0 var(--space-1); font-size: var(--fs-xs); color: var(--text-3); font-weight: 600; letter-spacing: 0.02em; }
.ep-title {
  margin: 0; font-family: var(--font-reading); font-size: var(--fs-xl); line-height: 1.22; font-weight: 600; letter-spacing: -0.01em;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; text-wrap: balance;
}
.show-link { display: inline-block; margin-top: var(--space-1); color: var(--text-2); font-size: var(--fs-sm); font-weight: 600; }
.show-link:hover { color: var(--accent); }

.scrub-wrap { width: 100%; margin-top: var(--space-5); }
.times { display: flex; justify-content: space-between; align-items: center; font-size: var(--fs-xs); color: var(--text-3); font-variant-numeric: tabular-nums; font-weight: 550; margin-top: 2px; }
.buffering { color: var(--accent); }

.err-box { display: flex; align-items: center; gap: var(--space-2); width: 100%; margin-top: var(--space-3); padding: var(--space-2) var(--space-3); border-radius: var(--radius-md); background: color-mix(in oklab, var(--danger) 12%, transparent); color: var(--danger); font-size: var(--fs-sm); }
.err-box span { flex: 1; }

.transport-wrap { width: 100%; }
.transport { display: grid; grid-template-columns: minmax(0, 1fr) auto auto auto minmax(0, 1fr); align-items: center; gap: var(--space-2); width: 100%; margin-top: var(--space-4); }
.transport > :first-child { justify-self: start; }
.transport > :last-child { justify-self: end; }
.big-skip { position: relative; width: 60px; height: 60px; border-radius: 50%; color: var(--text); }
.big-skip:hover { background: color-mix(in oklab, var(--text) 7%, transparent); }
.big-skip:active { transform: scale(0.92); }
.skip-n { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -40%); font-size: 11px; font-weight: 750; font-variant-numeric: tabular-nums; }
.pill {
  display: inline-flex; align-items: center; gap: 5px; height: 36px; padding: 0 var(--space-3); border-radius: 999px;
  border: 1px solid var(--border); background: color-mix(in oklab, var(--surface) 55%, transparent); color: var(--text-2);
  font-size: var(--fs-xs); font-weight: 650; cursor: pointer; font-variant-numeric: tabular-nums; white-space: nowrap;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.pill { min-width: 0; max-width: 100%; overflow: hidden; }
.pill > svg { flex: none; }
.pill > span { overflow: hidden; text-overflow: ellipsis; }
.pill:hover { color: var(--text); background: var(--surface); }
.pill.on { color: var(--accent); background: var(--accent-soft); border-color: transparent; }
.tnum { font-variant-numeric: tabular-nums; }

.panel {
  width: 100%; margin-top: var(--space-4); padding: var(--space-3) var(--space-4) var(--space-4);
  border-radius: var(--radius-lg); border: 1px solid var(--border);
  background: color-mix(in oklab, var(--surface) 65%, transparent); backdrop-filter: blur(12px);
}
.panel-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--space-2); min-height: 32px; font-size: var(--fs-xs); }
.stepper { display: flex; align-items: center; gap: var(--space-1); }
.icon-btn.sm { width: 32px; height: 32px; border-radius: 50%; border: 1px solid var(--border); }
.rate-val { min-width: 48px; text-align: center; font-weight: 700; font-variant-numeric: tabular-nums; font-size: var(--fs-md); }
.chips { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.chips .chip { height: 34px; font-variant-numeric: tabular-nums; }

.sub-actions { display: flex; gap: var(--space-2); justify-content: center; margin-top: var(--space-4); flex-wrap: wrap; }
.sub-actions .btn { color: var(--text-2); }

.fp-side { max-width: 560px; margin: 0 auto; padding: 0 var(--space-4); }
.tabs { display: flex; gap: var(--space-1); padding: 4px; border-radius: 999px; background: color-mix(in oklab, var(--text) 6%, transparent); margin-bottom: var(--space-4); position: sticky; top: 0; z-index: 2; backdrop-filter: blur(12px); }
.tab {
  flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 36px; border: none; border-radius: 999px;
  background: transparent; color: var(--text-2); font-size: var(--fs-sm); font-weight: 600; cursor: pointer;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.tab.active { background: var(--surface); color: var(--text); box-shadow: var(--shadow-sm); }
.count { min-width: 18px; height: 18px; padding: 0 5px; border-radius: 999px; background: var(--accent); color: var(--accent-contrast); font-size: 10px; font-weight: 700; line-height: 18px; }
.side-body { padding: 0 var(--space-1); }

@media (max-width: 400px) {
  .fp-main { padding-left: var(--space-4); padding-right: var(--space-4); }
  .transport { gap: var(--space-1); }
  .big-skip { width: 50px; height: 50px; }
  .pill { padding: 0 var(--space-2); }
}

/* Desktop: large centered panel, two columns */
@media (min-width: 900px) {
  .fp-backdrop { display: grid; place-items: center; padding: var(--space-5); }
  .fp {
    position: relative; inset: auto; width: min(1120px, 100%); height: min(800px, 100%);
    border-radius: var(--radius-xl); border: 1px solid var(--border); box-shadow: var(--shadow-lg);
    padding-top: 0;
  }
  .grabber { display: none; }
  .fp-top { padding: var(--space-3) var(--space-3) 0; }
  .fp-body { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); overflow: hidden; padding-bottom: 0; }
  .fp-main { overflow-y: auto; justify-content: safe center; padding: 0 var(--space-6) var(--space-6); max-width: none; width: 100%; }
  .big-art { width: min(340px, 42vh); margin-top: 0; }
  .ep-title { font-size: var(--fs-2xl); }
  .fp-side {
    display: flex; flex-direction: column; min-height: 0; max-width: none; width: 100%; margin: 0;
    padding: var(--space-2) var(--space-5) 0; border-left: 1px solid var(--border);
  }
  .side-body { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding-bottom: var(--space-6); }
  .tabs { position: static; }

  /* speed / sleep: popovers anchored above their pill instead of an inline panel that pushes content */
  .transport-wrap { position: relative; }
  .panel {
    position: absolute; bottom: calc(100% - var(--space-2)); z-index: 5; width: 340px; margin: 0;
    background: color-mix(in oklab, var(--surface) 94%, transparent);
    -webkit-backdrop-filter: blur(20px) saturate(1.6); backdrop-filter: blur(20px) saturate(1.6);
    box-shadow: var(--shadow-lg), 0 0 0 1px color-mix(in oklab, var(--text) 3%, transparent);
  }
  .panel-speed { left: 0; transform-origin: 24px 100%; }
  .panel-sleep { right: 0; transform-origin: calc(100% - 24px) 100%; }
  .panel-enter-from, .panel-leave-to { opacity: 0; transform: translateY(6px) scale(0.97); }
}

.fp-enter-active, .fp-leave-active { transition: opacity var(--dur-slow) var(--ease); }
.fp-enter-active .fp, .fp-leave-active .fp { transition: transform var(--dur-slow) var(--ease), opacity var(--dur-slow) var(--ease); }
.fp-enter-from, .fp-leave-to { opacity: 0; }
.fp-enter-from .fp, .fp-leave-to .fp { transform: translateY(100%); }
@media (min-width: 900px) {
  .fp-enter-from .fp, .fp-leave-to .fp { transform: translateY(32px) scale(0.97); opacity: 0; }
}
.panel-enter-active, .panel-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.panel-enter-from, .panel-leave-to { opacity: 0; transform: translateY(-6px); }
</style>
