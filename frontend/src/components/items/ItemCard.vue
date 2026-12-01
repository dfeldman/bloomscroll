<script setup lang="ts">
// Card with hero image (or a typographic no-image variant). OWNED BY FE-READ.
import { computed, ref } from 'vue'
import { Pause, Play, Star } from 'lucide-vue-next'
import type { ItemSummary } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import { useItemsStore } from '@/stores/items'
import { usePlayerStore } from '@/stores/player'
import TagChips from './TagChips.vue'
import { dateTimeTitle, readingTime, relativeTime } from './time'
import { isPlainClick } from './dom'

const props = defineProps<{ item: ItemSummary; selected?: boolean; active?: boolean }>()
const emit = defineEmits<{ open: [item: ItemSummary] }>()
const items = useItemsStore()
const player = usePlayerStore()

const imgLoaded = ref(false)
const imgFailed = ref(false)
const hasImage = computed(() => !!props.item.image_url && !imgFailed.value)
// The no-image card quotes the excerpt; skip link-dump excerpts (e.g. Hacker News "Article URL: …
// Comments URL: …") and show the linked site instead.
const quote = computed(() => {
  const e = props.item.excerpt?.trim()
  if (!e) return null
  if (/^(article url|comments url|points|link)\s*:/i.test(e)) return null
  const urlChars = (e.match(/https?:\/\/\S+/g) ?? []).join('').length
  return urlChars > e.length * 0.4 ? null : e
})
const linkHost = computed(() => {
  try {
    return props.item.url ? new URL(props.item.url).hostname.replace(/^www\./, '') : ''
  } catch {
    return ''
  }
})
const isPodcast = computed(() => props.item.kind === 'podcast' && !!props.item.enclosure)
const isPlaying = computed(() => player.isCurrent(props.item.id) && player.playing)
const style = computed(() => ({
  '--img-color': props.item.image_color || props.item.feed_image_color || undefined,
  '--feed-color': props.item.feed_image_color || undefined,
}))

function onClick(e: MouseEvent) {
  if (!isPlainClick(e)) return
  e.preventDefault()
  emit('open', props.item)
}
function play() {
  if (player.isCurrent(props.item.id)) player.toggle()
  else player.play(props.item)
}
</script>

<template>
  <article class="card" :class="{ unread: !item.read, selected, active, 'no-img': !hasImage }" :style="style" :data-item-id="item.id">
    <a class="hit" :href="`/item/${item.id}`" :aria-label="item.title || 'Untitled'" @click="onClick" />

    <div v-if="hasImage" class="media">
      <img
        :src="item.image_url!"
        alt=""
        loading="lazy"
        decoding="async"
        :class="{ loaded: imgLoaded }"
        @load="imgLoaded = true"
        @error="imgFailed = true"
      />
      <button v-if="isPodcast" class="play" :aria-label="isPlaying ? 'Pause' : 'Play episode'" @click.stop="play">
        <Pause v-if="isPlaying" :size="20" fill="currentColor" /><Play v-else :size="20" fill="currentColor" />
      </button>
    </div>
    <div v-else class="typo">
      <FeedArt :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="52" rounded="lg" />
      <p v-if="quote" class="typo-excerpt">{{ quote }}</p>
      <p v-else-if="linkHost" class="typo-host">{{ linkHost }}</p>
      <button v-if="isPodcast" class="play inline" :aria-label="isPlaying ? 'Pause' : 'Play episode'" @click.stop="play">
        <Pause v-if="isPlaying" :size="18" fill="currentColor" /><Play v-else :size="18" fill="currentColor" />
      </button>
    </div>

    <div class="body">
      <div class="meta">
        <span class="dot" aria-hidden="true" />
        <FeedArt v-if="hasImage" :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="16" rounded="sm" />
        <span class="feed">{{ item.feed_title }}</span>
        <span class="sep">·</span>
        <time :datetime="item.published_at" :title="dateTimeTitle(item.published_at)">{{ relativeTime(item.published_at) }}</time>
      </div>
      <h3 class="title">{{ item.title || 'Untitled' }}</h3>
      <p v-if="hasImage && item.excerpt" class="excerpt">{{ item.excerpt }}</p>
      <div class="foot">
        <TagChips v-if="item.tags.length" class="chips" :tags="item.tags" :max="3" size="sm" />
        <span class="grow" />
        <span v-if="readingTime(item)" class="mins">{{ readingTime(item) }}</span>
        <button
          class="star"
          :class="{ on: item.starred }"
          :aria-pressed="item.starred"
          :aria-label="item.starred ? 'Unstar' : 'Star'"
          @click.stop="items.toggleStar(item)"
        >
          <Star :size="15" :fill="item.starred ? 'currentColor' : 'none'" />
        </button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.card {
  position: relative; display: flex; flex-direction: column; min-width: 0;
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm); overflow: hidden;
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease), border-color var(--dur) var(--ease), opacity var(--dur) var(--ease);
}
/* read items are visibly dimmed (when shown in All) */
.card:not(.unread) { opacity: 0.68; }
.card:not(.unread) .media img.loaded { filter: saturate(0.55); }
.card:not(.unread):hover, .card.active, .card.selected { opacity: 1; }
.card:not(.unread):hover .media img.loaded { filter: none; }
.card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--border-strong); }
.card.selected { border-color: color-mix(in oklab, var(--accent) 45%, transparent); box-shadow: var(--shadow-md), 0 0 0 1px color-mix(in oklab, var(--accent) 45%, transparent); }
.card.active { border-color: var(--accent); box-shadow: var(--shadow-md), 0 0 0 2px var(--accent-soft); }
.hit { position: absolute; inset: 0; z-index: 1; border-radius: inherit; }
.hit:focus-visible { box-shadow: inset var(--focus-ring); }

.media {
  position: relative; aspect-ratio: 16 / 9; overflow: hidden;
  background: var(--img-color, var(--surface-2));
  background-image: linear-gradient(135deg, color-mix(in oklab, var(--img-color, var(--surface-2)) 80%, white), var(--img-color, var(--surface-2)));
}
.media img {
  width: 100%; height: 100%; object-fit: cover; display: block; opacity: 0;
  transform: scale(1.02);
  transition: opacity var(--dur-slow) var(--ease), transform 600ms var(--ease);
}
.media img.loaded { opacity: 1; transform: scale(1); }
.card:hover .media img.loaded { transform: scale(1.025); }

.typo {
  position: relative; display: flex; flex-direction: column; gap: var(--space-3);
  padding: var(--space-5) var(--space-5) var(--space-2);
  background:
    radial-gradient(120% 90% at 0% 0%, color-mix(in oklab, var(--feed-color, var(--accent)) 16%, transparent), transparent 70%);
}
.typo-host {
  margin: 0; font-family: var(--font-ui); font-size: var(--fs-sm); font-weight: 600; letter-spacing: 0.01em;
  color: var(--text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%;
}
.typo-excerpt {
  margin: 0; font-family: var(--font-reading); font-size: var(--fs-lg); line-height: 1.5; color: var(--text-2);
  display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden;
  font-style: italic;
}

.play {
  position: absolute; right: var(--space-3); bottom: var(--space-3); z-index: 2;
  width: 48px; height: 48px; display: grid; place-items: center; border-radius: 50%; border: 0;
  background: var(--accent); color: var(--accent-contrast); cursor: pointer; box-shadow: var(--shadow-md);
  transition: transform var(--dur) var(--ease-spring);
}
.play:hover { transform: scale(1.08); }
.play.inline { position: absolute; top: var(--space-5); right: var(--space-5); bottom: auto; width: 44px; height: 44px; }

.body { display: flex; flex-direction: column; gap: var(--space-2); padding: var(--space-4); flex: 1; }
.no-img .body { padding-top: var(--space-2); }
.meta { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: var(--fs-xs); color: var(--text-3); font-weight: 550; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--unread); flex: none; display: none; }
.unread .dot { display: block; }
.feed { color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.sep { opacity: 0.6; }
time { white-space: nowrap; font-variant-numeric: tabular-nums; }
.title {
  margin: 0; font-family: var(--font-reading); font-size: calc(var(--fs-lg) * 1.12); line-height: 1.28; font-weight: 600;
  letter-spacing: -0.01em; color: var(--text-2); text-wrap: pretty;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
}
.unread .title { color: var(--text); }
.excerpt {
  margin: 0; font-size: var(--fs-sm); line-height: 1.5; color: var(--text-3);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.foot { display: flex; align-items: center; gap: var(--space-2); margin-top: auto; padding-top: var(--space-1); min-height: 32px; }
/* chips that don't fit wrap onto a hidden second line, so no chip is ever cut in half */
.chips { position: relative; z-index: 2; min-width: 0; overflow: hidden; flex-wrap: wrap; height: 22px; }
.grow { flex: 1; }
.mins { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; font-variant-numeric: tabular-nums; }
.star {
  position: relative; z-index: 2; display: grid; place-items: center; width: 34px; height: 34px; margin-right: -6px;
  border: 0; border-radius: var(--radius-md); background: transparent; color: var(--text-3); cursor: pointer;
}
.star:hover { background: var(--surface-hover); color: var(--text); }
.star.on { color: var(--warning); }
</style>
