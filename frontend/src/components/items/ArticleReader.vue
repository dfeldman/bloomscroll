<script setup lang="ts">
// Full article reader, used by the desktop split pane (embedded) and the /item/:id route.
// OWNED BY FE-READ.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ArrowLeft, ChevronDown, ChevronUp, Circle, CircleCheck, CloudOff, ExternalLink, Headphones, ListPlus, Pause, Play,
  Share, Star, X,
} from 'lucide-vue-next'
import type { ID, Item, ItemSummary } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import { useAiStatus } from '@/composables/useAiStatus'
import EmptyState from '@/components/ui/EmptyState.vue'
import { useItemsStore } from '@/stores/items'
import { useSessionStore } from '@/stores/session'
import { usePlayerStore } from '@/stores/player'
import { useUiStore } from '@/stores/ui'
import TagChips from './TagChips.vue'
import AiSummary from './AiSummary.vue'
import { dateTimeTitle, formatDuration, fullDate, hostname, readingTime, relativeLong } from './time'
import { contentHasLeadImage, getScrollParent, openOriginal, scrollRect, setScrollTop, shareItem, type ScrollTarget } from './dom'
import './reader-prose.css'

const props = withDefaults(
  defineProps<{ itemId: ID; embedded?: boolean; prevItem?: ItemSummary | null; nextItem?: ItemSummary | null }>(),
  { embedded: false, prevItem: null, nextItem: null },
)
const emit = defineEmits<{ prev: []; next: []; close: [] }>()

const store = useItemsStore()
const session = useSessionStore()
const player = usePlayerStore()
const ui = useUiStore()

const root = ref<HTMLElement | null>(null)
const articleEl = ref<HTMLElement | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const summarizing = ref(false)
const progress = ref(0)
const heroLoaded = ref(false)
const heroFailed = ref(false)

/** Best available copy: full detail if fetched, else the list summary. */
const item = computed<ItemSummary | Item | null>(() => store.details[props.itemId] ?? store.findItem(props.itemId))
const full = computed<Item | null>(() => store.details[props.itemId] ?? null)
const content = computed(() => full.value?.content_html ?? item.value?.content_html ?? null)
const isPodcast = computed(() => item.value?.kind === 'podcast' && !!item.value?.enclosure)
const isPlaying = computed(() => !!item.value && player.isCurrent(item.value.id) && player.playing)
const showHero = computed(
  () => !!item.value?.image_url && !heroFailed.value && !isPodcast.value && content.value != null && !contentHasLeadImage(content.value),
)
const tint = computed(() =>
  session.appearance.tint_with_artwork ? item.value?.image_color || item.value?.feed_image_color || null : null,
)

async function load(id: ID) {
  error.value = null
  heroLoaded.value = false
  heroFailed.value = false
  progress.value = 0
  const have = store.details[id]
  if (!have) loading.value = true
  try {
    await store.fetchDetail(id)
  } catch (e) {
    if (id === props.itemId && !store.findItem(id)?.content_html) error.value = e instanceof Error ? e.message : 'Could not load article'
  } finally {
    if (id === props.itemId) loading.value = false
  }
  if (id !== props.itemId) return
  const it = item.value
  if (it && !it.read && session.reading.mark_read_on_open) store.markRead(it, true)
  // warm the neighbours for instant prev/next
  store.prefetchDetail(props.nextItem?.id)
}

watch(
  () => props.itemId,
  async (id) => {
    await load(id)
  },
  { immediate: true },
)
watch(
  () => props.itemId,
  async () => {
    await nextTick()
    scrollToTop()
  },
)

// ---------- scroll / progress ----------
let target: ScrollTarget = window
let raf = 0
function scrollTarget(): ScrollTarget {
  if (props.embedded && root.value) return root.value
  return getScrollParent(root.value)
}
function scrollToTop() {
  target = scrollTarget()
  if (props.embedded && root.value) root.value.scrollTop = 0
  else if (root.value) {
    const r = root.value.getBoundingClientRect()
    if (r.top < 0) setScrollTop(target, 0)
  }
}
function measure() {
  raf = 0
  const el = articleEl.value
  if (!el) return
  target = scrollTarget()
  const s = scrollRect(target)
  const r = el.getBoundingClientRect()
  const span = r.height - s.height
  progress.value = span <= 0 ? 1 : Math.min(1, Math.max(0, (s.top - r.top) / span))
}
function onScroll() {
  if (!raf) raf = requestAnimationFrame(measure)
}
onMounted(() => {
  document.addEventListener('scroll', onScroll, { capture: true, passive: true })
  window.addEventListener('resize', onScroll, { passive: true })
  onScroll()
})
onBeforeUnmount(() => {
  document.removeEventListener('scroll', onScroll, { capture: true })
  window.removeEventListener('resize', onScroll)
  cancelAnimationFrame(raf)
})

/** Scroll by a page; returns false when already at the end (so the caller can advance). */
function pageDown(dir: 1 | -1 = 1): boolean {
  const t = scrollTarget()
  const s = scrollRect(t)
  const el = articleEl.value
  if (!el) return false
  const r = el.getBoundingClientRect()
  if (dir > 0 && r.bottom <= s.bottom + 4) return false
  if (dir < 0 && r.top >= s.top - 4) return false
  const by = dir * s.height * 0.85
  if (t instanceof Window) window.scrollBy({ top: by, behavior: 'smooth' })
  else t.scrollBy({ top: by, behavior: 'smooth' })
  return true
}
defineExpose({ pageDown })

const { aiEnabled } = useAiStatus()

// ---------- actions ----------
async function summarize() {
  if (!item.value) return
  summarizing.value = true
  await store.summarize(item.value.id)
  summarizing.value = false
}
function play() {
  if (!item.value) return
  if (player.isCurrent(item.value.id)) player.toggle()
  else player.play(item.value)
}
function enqueue() {
  if (!item.value) return
  player.enqueue(item.value)
  ui.toast('Added to queue', 'success')
}

// ---------- swipe (touch, route mode) ----------
let sx = 0
let sy = 0
let st = 0
let swipeOk = false
function onTouchStart(e: TouchEvent) {
  const t = e.touches[0]
  const el = e.target as HTMLElement | null
  swipeOk = e.touches.length === 1 && !el?.closest('pre, table, iframe, video, .no-swipe')
  sx = t.clientX
  sy = t.clientY
  st = Date.now()
}
function onTouchEnd(e: TouchEvent) {
  if (!swipeOk) return
  const t = e.changedTouches[0]
  const dx = t.clientX - sx
  const dy = t.clientY - sy
  if (Date.now() - st > 600 || Math.abs(dx) < 80 || Math.abs(dx) < Math.abs(dy) * 2) return
  if (window.getSelection()?.toString()) return
  if (dx < 0 && props.nextItem) emit('next')
  else if (dx > 0 && props.prevItem) emit('prev')
}
</script>

<template>
  <div
    ref="root"
    class="reader"
    :class="{ embedded, podcast: isPodcast }"
    :style="{ '--tint': tint || undefined }"
    @touchstart.passive="onTouchStart"
    @touchend.passive="onTouchEnd"
  >
    <!-- top toolbar -->
    <div class="bar">
      <div class="bar-inner">
        <button class="icon-btn" :aria-label="embedded ? 'Close reader' : 'Back'" :title="embedded ? 'Close (Esc)' : 'Back'" @click="emit('close')">
          <X v-if="embedded" :size="20" /><ArrowLeft v-else :size="20" />
        </button>
        <div class="bar-nav">
          <button class="icon-btn" :disabled="!prevItem" aria-label="Previous article" title="Previous (k)" @click="emit('prev')"><ChevronUp :size="20" /></button>
          <button class="icon-btn" :disabled="!nextItem" aria-label="Next article" title="Next (j)" @click="emit('next')"><ChevronDown :size="20" /></button>
        </div>
        <span class="bar-title" :class="{ show: progress > 0.04 }">{{ item?.title }}</span>
        <div v-if="item" class="bar-actions">
          <button class="icon-btn" :class="{ on: item.starred }" :aria-pressed="item.starred" :aria-label="item.starred ? 'Unstar' : 'Star'" title="Star (s)" @click="store.toggleStar(item)">
            <Star :size="19" :fill="item.starred ? 'currentColor' : 'none'" />
          </button>
          <button class="icon-btn" :aria-label="item.read ? 'Mark as unread' : 'Mark as read'" :title="item.read ? 'Mark unread (m)' : 'Mark read (m)'" @click="store.toggleRead(item)">
            <Circle v-if="item.read" :size="19" /><CircleCheck v-else :size="19" />
          </button>
          <button v-if="item.url" class="icon-btn hide-sm" aria-label="Share or copy link" title="Share / copy link" @click="shareItem(item)">
            <Share :size="19" />
          </button>
          <a v-if="item.url" class="btn btn-sm orig" :href="item.url" target="_blank" rel="noopener noreferrer" title="Open original (v)" @click.prevent="openOriginal(item)">
            <ExternalLink :size="15" /><span>Original</span>
          </a>
        </div>
      </div>
      <div class="progress" :style="{ transform: `scaleX(${progress})` }" aria-hidden="true" />
    </div>

    <EmptyState v-if="error && !item" :icon="CloudOff" title="Couldn’t open this article" :message="error">
      <button class="btn" @click="load(itemId)">Try again</button>
    </EmptyState>

    <article v-else-if="item" ref="articleEl" class="article" :key="item.id">
      <div class="wash" aria-hidden="true" />

      <!-- podcast episode header -->
      <header v-if="isPodcast" class="episode">
        <div class="ep-art">
          <img v-if="item.image_url && !heroFailed" :src="item.image_url" alt="" @error="heroFailed = true" />
          <FeedArt v-else :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="168" rounded="lg" />
        </div>
        <div class="ep-info">
          <RouterLink :to="`/feed/${item.subscription_id}`" class="kicker"><Headphones :size="14" />{{ item.feed_title }}</RouterLink>
          <h1 class="title">{{ item.title || 'Untitled episode' }}</h1>
          <div class="byline">
            <span v-if="item.enclosure?.season_number">S{{ item.enclosure.season_number }}</span>
            <span v-if="item.enclosure?.episode_number">Episode {{ item.enclosure.episode_number }}</span>
            <span v-if="item.enclosure?.episode_number || item.enclosure?.season_number" class="sep">·</span>
            <time :datetime="item.published_at" :title="dateTimeTitle(item.published_at)">{{ fullDate(item.published_at) }}</time>
            <template v-if="item.enclosure?.duration_seconds"><span class="sep">·</span><span>{{ formatDuration(item.enclosure.duration_seconds) }}</span></template>
          </div>
          <div class="ep-actions">
            <button class="play-big" :aria-label="isPlaying ? 'Pause' : 'Play episode'" @click="play">
              <Pause v-if="isPlaying" :size="22" fill="currentColor" /><Play v-else :size="22" fill="currentColor" />
              <span>{{ isPlaying ? 'Pause' : item.playback_position > 5 && !item.playback_completed ? 'Resume' : 'Play episode' }}</span>
            </button>
            <button class="btn" @click="enqueue"><ListPlus :size="16" />Add to queue</button>
          </div>
        </div>
      </header>

      <!-- article header -->
      <header v-else class="head">
        <RouterLink :to="`/feed/${item.subscription_id}`" class="kicker">
          <FeedArt :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="22" rounded="sm" />
          <span>{{ item.feed_title }}</span>
        </RouterLink>
        <h1 class="title">
          <a v-if="item.url" :href="item.url" target="_blank" rel="noopener noreferrer" @click.prevent="openOriginal(item)">{{ item.title || 'Untitled' }}</a>
          <template v-else>{{ item.title || 'Untitled' }}</template>
        </h1>
        <div class="byline">
          <span v-if="item.author" class="author">{{ item.author }}</span>
          <span v-if="item.author" class="sep">·</span>
          <time :datetime="item.published_at" :title="dateTimeTitle(item.published_at)">{{ relativeLong(item.published_at) }}</time>
          <template v-if="readingTime(item)"><span class="sep">·</span><span>{{ readingTime(item) }}</span></template>
          <template v-if="hostname(item.url)"><span class="sep">·</span><span class="host">{{ hostname(item.url) }}</span></template>
        </div>
      </header>

      <figure v-if="showHero" class="hero" :style="{ '--img-color': item.image_color || undefined }">
        <img :src="item.image_url!" alt="" decoding="async" :class="{ loaded: heroLoaded }" @load="heroLoaded = true" @error="heroFailed = true" />
      </figure>

      <div v-if="item.ai_summary || aiEnabled" class="ai-wrap">
        <AiSummary
          :summary="item.ai_summary"
          :model="full?.ai_summary_model"
          :can-generate="!loading && aiEnabled"
          :loading="summarizing"
          @generate="summarize"
        />
      </div>

      <div v-if="content" class="body prose bs-prose" v-html="content" />
      <div v-else-if="loading" class="body-skel" aria-busy="true" aria-label="Loading article">
        <span v-for="n in 9" :key="n" class="sk" :style="{ width: n % 4 === 0 ? '64%' : '100%' }" />
      </div>
      <div v-else class="body prose bs-prose">
        <p>{{ item.excerpt || 'This entry has no content.' }}</p>
      </div>

      <footer class="foot">
        <TagChips v-if="item.tags.length" :tags="item.tags" :max="12" />
        <div class="foot-actions">
          <a v-if="item.url" class="btn" :href="item.url" target="_blank" rel="noopener noreferrer" @click.prevent="openOriginal(item)">
            <ExternalLink :size="16" />Read on {{ hostname(item.url) || 'original site' }}
          </a>
          <button class="btn btn-ghost" @click="store.toggleStar(item)">
            <Star :size="16" :fill="item.starred ? 'currentColor' : 'none'" />{{ item.starred ? 'Starred' : 'Star' }}
          </button>
        </div>
        <button v-if="nextItem" class="up-next" @click="emit('next')">
          <span class="eyebrow">Up next</span>
          <span class="un-row">
            <FeedArt :src="nextItem.feed_image_url" :title="nextItem.feed_title" :color="nextItem.feed_image_color" :size="40" rounded="md" />
            <span class="un-text">
              <span class="un-feed">{{ nextItem.feed_title }}</span>
              <span class="un-title">{{ nextItem.title || 'Untitled' }}</span>
            </span>
            <ChevronDown class="un-arrow" :size="20" />
          </span>
        </button>
        <p v-else class="end muted">That’s the last one in this list.</p>
      </footer>
    </article>

    <div v-else class="body-skel standalone" aria-busy="true">
      <span class="sk title-sk" /><span class="sk title-sk short" />
      <span v-for="n in 8" :key="n" class="sk" />
    </div>

    <!-- mobile bottom action bar -->
    <nav v-if="item && !embedded" class="mbar" aria-label="Article actions">
      <button class="mb" :disabled="!prevItem" aria-label="Previous article" @click="emit('prev')"><ChevronUp :size="22" /></button>
      <button class="mb" :class="{ on: item.starred }" :aria-label="item.starred ? 'Unstar' : 'Star'" @click="store.toggleStar(item)">
        <Star :size="21" :fill="item.starred ? 'currentColor' : 'none'" />
      </button>
      <button class="mb" :aria-label="item.read ? 'Mark as unread' : 'Mark as read'" @click="store.toggleRead(item)">
        <Circle v-if="item.read" :size="21" /><CircleCheck v-else :size="21" />
      </button>
      <a v-if="item.url" class="mb" :href="item.url" target="_blank" rel="noopener noreferrer" aria-label="Open original" @click.prevent="openOriginal(item)"><ExternalLink :size="20" /></a>
      <button v-if="item.url" class="mb" aria-label="Share" @click="shareItem(item)"><Share :size="20" /></button>
      <button class="mb" :disabled="!nextItem" aria-label="Next article" @click="emit('next')"><ChevronDown :size="22" /></button>
    </nav>
  </div>
</template>

<style scoped>
.reader { position: relative; min-height: 100%; background: var(--bg); container-type: inline-size; }
.reader.embedded { height: 100%; overflow-y: auto; overscroll-behavior: contain; background: var(--surface); }

/* toolbar */
.bar {
  position: sticky; top: var(--app-top-offset, 0px); z-index: 10;
  background: var(--header-bg);
  backdrop-filter: blur(18px) saturate(1.5); -webkit-backdrop-filter: blur(18px) saturate(1.5);
  border-bottom: 1px solid var(--border);
}
.embedded .bar { top: 0; background: color-mix(in oklab, var(--surface) 82%, transparent); }
.bar-inner { display: flex; align-items: center; gap: var(--space-1); height: 56px; padding: 0 var(--space-2); }
.bar-nav { display: flex; }
.bar-nav .icon-btn:disabled { opacity: 0.35; cursor: default; }
.bar-title {
  flex: 1; min-width: 0; padding: 0 var(--space-2); font-size: var(--fs-sm); font-weight: 600; color: var(--text-2);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  opacity: 0; transform: translateY(4px); transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease);
}
.bar-title.show { opacity: 1; transform: none; }
.bar-actions { display: flex; align-items: center; gap: 2px; }
.icon-btn.on { color: var(--warning); }
.orig { margin-left: var(--space-1); }
.progress {
  position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--accent);
  transform-origin: left; transition: transform 80ms linear;
}

/* article */
.article { position: relative; padding: var(--space-6) var(--space-5) var(--space-8); }
.wash {
  position: absolute; inset: 0 0 auto; height: 420px; pointer-events: none; z-index: 0;
  background: radial-gradient(90% 100% at 50% 0%, color-mix(in oklab, var(--tint, var(--accent)) 14%, transparent), transparent 75%);
  opacity: 0.9;
}
.article > *:not(.wash) { position: relative; z-index: 1; }
.head, .episode, .ai-wrap, .body, .body-skel, .foot { max-width: var(--reading-width); margin-left: auto; margin-right: auto; }
.head { display: flex; flex-direction: column; gap: var(--space-3); margin-bottom: var(--space-5); font-size: var(--fs-reading); }
.head > * { font-size: var(--fs-md); }
.kicker {
  display: inline-flex; align-items: center; gap: 8px; align-self: flex-start;
  font-size: var(--fs-sm); font-weight: 650; color: var(--text-2); text-decoration: none;
}
.kicker:hover { color: var(--accent); text-decoration: none; }
.title {
  margin: 0; font-family: var(--font-reading); font-weight: 650; letter-spacing: -0.022em; line-height: 1.1;
  font-size: clamp(1.75rem, 1.1rem + 3.2cqi, 2.9rem); color: var(--text); text-wrap: balance;
}
.title a { color: inherit; text-decoration: none; }
.title a:hover { text-decoration: underline; text-decoration-thickness: 0.05em; text-underline-offset: 0.12em; text-decoration-color: var(--border-strong); }
.byline { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: var(--fs-sm); color: var(--text-3); }
.author { color: var(--text-2); font-weight: 600; }
.sep { opacity: 0.55; }

.hero {
  margin: 0 auto var(--space-6); max-width: min(100%, calc(var(--reading-width) + 14rem));
  border-radius: var(--radius-lg); overflow: hidden; background: var(--img-color, var(--surface-2));
  box-shadow: var(--shadow-md);
}
.hero img { display: block; width: 100%; max-height: 72vh; object-fit: cover; opacity: 0; transition: opacity var(--dur-slow) var(--ease); }
.hero img.loaded { opacity: 1; }

.ai-wrap { margin-bottom: var(--space-5); }
.ai-wrap:empty { display: none; }

.body-skel { display: flex; flex-direction: column; gap: 14px; padding-top: var(--space-2); }
.body-skel.standalone { padding: var(--space-7) var(--space-5); }
.sk {
  display: block; height: 14px; border-radius: var(--radius-sm);
  background: linear-gradient(90deg, var(--skeleton), color-mix(in oklab, var(--skeleton) 40%, transparent), var(--skeleton));
  background-size: 200% 100%; animation: shimmer 1.4s var(--ease) infinite;
}
.title-sk { height: 34px; }
.title-sk.short { width: 60%; margin-bottom: var(--space-4); }
@keyframes shimmer { from { background-position: 100% 0; } to { background-position: -100% 0; } }

/* episode */
.episode { display: grid; gap: var(--space-5); margin-bottom: var(--space-6); justify-items: start; }
.ep-art { width: 168px; height: 168px; border-radius: var(--radius-lg); overflow: hidden; box-shadow: var(--shadow-lg); background: var(--tint, var(--surface-2)); }
.ep-art img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ep-info { display: flex; flex-direction: column; gap: var(--space-3); min-width: 0; }
.ep-info .kicker { color: var(--accent); }
.ep-actions { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-2); }
.play-big {
  display: inline-flex; align-items: center; gap: 10px; height: 52px; padding: 0 var(--space-5) 0 var(--space-4);
  border: 0; border-radius: 999px; background: var(--accent); color: var(--accent-contrast);
  font-size: var(--fs-md); font-weight: 650; cursor: pointer; box-shadow: var(--shadow-md);
  transition: transform var(--dur) var(--ease-spring), background var(--dur-fast) var(--ease);
}
.play-big:hover { transform: scale(1.03); background: color-mix(in oklab, var(--accent) 88%, black); }
.ep-actions .btn { height: 52px; border-radius: 999px; }
@container (min-width: 640px) {
  .episode { grid-template-columns: auto 1fr; align-items: end; }
}

/* footer */
.foot { display: flex; flex-direction: column; gap: var(--space-5); margin-top: var(--space-7); padding-top: var(--space-5); border-top: 1px solid var(--border); }
.foot-actions { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.up-next {
  display: flex; flex-direction: column; gap: var(--space-2); width: 100%; text-align: left; cursor: pointer;
  padding: var(--space-4); border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--surface-2);
  transition: border-color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease), transform var(--dur) var(--ease);
}
.up-next:hover { border-color: var(--border-strong); background: var(--surface-hover); }
.up-next:active { transform: scale(0.99); }
.un-row { display: flex; align-items: center; gap: var(--space-3); }
.un-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.un-feed { font-size: var(--fs-xs); color: var(--text-3); font-weight: 600; }
.un-title { font-family: var(--font-reading); font-size: var(--fs-lg); font-weight: 600; color: var(--text); line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.un-arrow { color: var(--text-3); flex: none; }
.end { text-align: center; font-size: var(--fs-sm); }

/* mobile bottom bar */
.mbar { display: none; }
@media (max-width: 767px) {
  /* the shell's mobile top bar provides Back; keep only the progress line */
  .reader:not(.embedded) .bar { background: none; border: 0; backdrop-filter: none; -webkit-backdrop-filter: none; height: 0; }
  .reader:not(.embedded) .bar-inner { display: none; }
  .reader:not(.embedded) .progress { bottom: auto; top: 0; }
  .article { padding: var(--space-5) var(--space-4) calc(var(--space-8) + 56px); }
  .mbar {
    position: sticky; bottom: calc(var(--app-bottom-offset, var(--safe-bottom)) + var(--space-2)); z-index: 10;
    display: flex; justify-content: space-around; align-items: center;
    height: 56px; margin: 0 var(--space-3);
    border: 1px solid var(--border); border-radius: 999px;
    background: color-mix(in oklab, var(--surface) 86%, transparent);
    backdrop-filter: blur(18px) saturate(1.5); -webkit-backdrop-filter: blur(18px) saturate(1.5);
    box-shadow: var(--shadow-lg);
  }
  .mb { display: grid; place-items: center; width: 46px; color: var(--text-2); height: 44px; border: 0; background: none; color: var(--text-2); border-radius: 999px; cursor: pointer; }
  .mb:active { background: var(--surface-hover); }
  .mb:disabled { opacity: 0.3; }
  .mb.on { color: var(--warning); }
  .ep-art { width: 132px; height: 132px; }
}
@media (prefers-reduced-motion: reduce) { .sk { animation: none; } }
</style>
