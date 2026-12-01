<script setup lang="ts">
// One full article in continuous (Google Reader–style) mode. Marks itself read once its bottom
// scrolls above the top of the reading area. OWNED BY FE-READ.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ArrowUpRight } from 'lucide-vue-next'
import type { ItemSummary } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import ItemActions from './ItemActions.vue'
import TagChips from './TagChips.vue'
import AiSummary from './AiSummary.vue'
import { dateTimeTitle, readingTime, relativeLong, hostname } from './time'
import { contentHasLeadImage } from './dom'
import './reader-prose.css'

const props = defineProps<{
  item: ItemSummary
  current?: boolean
  /** viewport y (px) of the bottom of the sticky header — the line items must pass to count as read */
  readLine: number
  autoRead: boolean
}>()
const emit = defineEmits<{ read: [item: ItemSummary]; focus: [item: ItemSummary] }>()

// Observe the whole article: it stops intersecting exactly when its bottom crosses the read line.
const el = ref<HTMLElement | null>(null)
const showHero = computed(() => !!props.item.image_url && !contentHasLeadImage(props.item.content_html))
const heroLoaded = ref(false)
let io: IntersectionObserver | null = null

function setup() {
  io?.disconnect()
  io = null
  if (!props.autoRead || props.item.read || !el.value || typeof IntersectionObserver === 'undefined') return
  io = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        const top = e.rootBounds?.top ?? props.readLine
        if (!e.isIntersecting && e.boundingClientRect.bottom <= top + 1) {
          emit('read', props.item)
          io?.disconnect()
          io = null
        }
      }
    },
    { rootMargin: `-${Math.max(0, Math.round(props.readLine))}px 0px 0px 0px`, threshold: 0 },
  )
  io.observe(el.value)
}

watch(() => [props.readLine, props.autoRead, props.item.read, el.value] as const, setup, { flush: 'post', immediate: true })
onBeforeUnmount(() => io?.disconnect())
</script>

<template>
  <article
    ref="el"
    class="ca"
    :class="{ current, unread: !item.read }"
    :data-item-id="item.id"
    :style="{ '--img-color': item.image_color || item.feed_image_color || undefined }"
    @click="emit('focus', item)"
  >
    <header class="ca-head">
      <div class="ca-meta">
        <RouterLink :to="`/feed/${item.subscription_id}`" class="ca-feed" @click.stop>
          <FeedArt :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="28" rounded="md" />
          <span>{{ item.feed_title }}</span>
        </RouterLink>
        <span class="sep">·</span>
        <time :datetime="item.published_at" :title="dateTimeTitle(item.published_at)">{{ relativeLong(item.published_at) }}</time>
        <span v-if="!item.read" class="unread-pill">New</span>
      </div>
      <h2 class="ca-title">
        <a v-if="item.url" :href="item.url" target="_blank" rel="noopener noreferrer" @click.stop>
          {{ item.title || 'Untitled' }}<ArrowUpRight class="ext" :size="18" aria-hidden="true" />
        </a>
        <template v-else>{{ item.title || 'Untitled' }}</template>
      </h2>
      <div class="ca-byline">
        <span v-if="item.author">By <strong>{{ item.author }}</strong></span>
        <span v-if="item.author && readingTime(item)" class="sep">·</span>
        <span v-if="readingTime(item)">{{ readingTime(item) }}</span>
        <span v-if="hostname(item.url)" class="sep">·</span>
        <span v-if="hostname(item.url)" class="host">{{ hostname(item.url) }}</span>
      </div>
    </header>

    <AiSummary v-if="item.ai_summary" class="ca-ai" :summary="item.ai_summary" />

    <figure v-if="showHero" class="ca-hero">
      <img :src="item.image_url!" alt="" loading="lazy" decoding="async" :class="{ loaded: heroLoaded }" @load="heroLoaded = true" />
    </figure>

    <div v-if="item.content_html" class="ca-body prose bs-prose" v-html="item.content_html" />
    <p v-else-if="item.excerpt" class="ca-body prose bs-prose">{{ item.excerpt }}</p>

    <footer class="ca-foot">
      <TagChips v-if="item.tags.length" :tags="item.tags" :max="8" />
      <ItemActions :item="item" />
    </footer>
  </article>
</template>

<style scoped>
.ca {
  position: relative;
  max-width: calc(var(--reading-width) + 2 * var(--space-6));
  margin: 0 auto;
  padding: var(--space-6) var(--space-5) var(--space-5);
  scroll-margin-top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 0px) - 1px);
}
.ca::before {
  content: ''; position: absolute; left: 0; top: var(--space-6); bottom: var(--space-5); width: 3px; border-radius: 3px;
  background: var(--accent); opacity: 0; transform: scaleY(0.6); transform-origin: top;
  transition: opacity var(--dur) var(--ease), transform var(--dur-slow) var(--ease);
}
.ca.current::before { opacity: 1; transform: scaleY(1); }
.ca + .ca { border-top: 1px solid var(--border); }
.ca + .ca::before { top: calc(var(--space-6) + 1px); }

.ca-head { display: flex; flex-direction: column; gap: var(--space-3); margin-bottom: var(--space-5); }
.ca-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; font-size: var(--fs-sm); color: var(--text-3); }
.ca-feed { display: inline-flex; align-items: center; gap: 10px; color: var(--text); font-weight: 600; text-decoration: none; }
.ca-feed:hover { text-decoration: none; color: var(--accent); }
.sep { opacity: 0.6; }
.unread-pill {
  height: 20px; padding: 0 8px; display: inline-flex; align-items: center; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent); font-size: 10px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
}
.ca-title {
  margin: 0; font-family: var(--font-reading); font-size: clamp(1.55rem, 1.2rem + 1.6cqi, var(--fs-3xl)); line-height: 1.14;
  font-weight: 650; letter-spacing: -0.02em; text-wrap: balance; color: var(--text);
}
.ca:not(.unread) .ca-title { color: color-mix(in oklab, var(--text) 72%, var(--bg)); }
.ca:not(.unread) .ca-meta { opacity: 0.75; }
.ca-title a { color: inherit; text-decoration: none; }
.ca-title a:hover { text-decoration: underline; text-decoration-thickness: 0.06em; text-underline-offset: 0.14em; text-decoration-color: var(--border-strong); }
.ext { display: inline; vertical-align: 0.05em; margin-left: 0.15em; color: var(--text-3); opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
.ca-title a:hover .ext { opacity: 1; }
.ca-byline { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; font-size: var(--fs-sm); color: var(--text-3); }
.ca-byline strong { color: var(--text-2); font-weight: 600; }

.ca-ai { margin-bottom: var(--space-5); max-width: var(--reading-width); }
.ca-hero { margin: 0 0 var(--space-5); border-radius: var(--radius-lg); overflow: hidden; background: var(--img-color, var(--surface-2)); max-height: 70vh; }
.ca-hero img { display: block; width: 100%; height: auto; max-height: 70vh; object-fit: cover; opacity: 0; transition: opacity var(--dur-slow) var(--ease); }
.ca-hero img.loaded { opacity: 1; }

.ca-body {
  content-visibility: auto;
  contain-intrinsic-size: auto 900px;
}

.ca-foot {
  display: flex; flex-direction: column; gap: var(--space-3);
  margin-top: var(--space-6); padding-top: var(--space-3); border-top: 1px dashed var(--border);
  container-type: inline-size;
}

@media (max-width: 640px) {
  .ca { padding: var(--space-5) var(--space-4) var(--space-4); }
  .ca::before { left: -1px; }
}
</style>
