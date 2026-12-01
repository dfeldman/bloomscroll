<script setup lang="ts">
// Dense list row. OWNED BY FE-READ.
import { Headphones, Star } from 'lucide-vue-next'
import type { ItemSummary } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import { useItemsStore } from '@/stores/items'
import { dateTimeTitle, relativeTime } from './time'
import { isPlainClick } from './dom'

defineProps<{ item: ItemSummary; selected?: boolean; active?: boolean; showFeed?: boolean }>()
const emit = defineEmits<{ open: [item: ItemSummary] }>()
const items = useItemsStore()

function onClick(e: MouseEvent, item: ItemSummary) {
  if (!isPlainClick(e)) return
  e.preventDefault()
  emit('open', item)
}
</script>

<template>
  <article class="row" :class="{ unread: !item.read, selected, active, 'no-feed': showFeed === false }" :data-item-id="item.id">
    <a class="hit" :href="`/item/${item.id}`" :aria-label="item.title || 'Untitled'" @click="onClick($event, item)" />
    <span class="dot" aria-hidden="true" />
    <FeedArt class="fav" :src="item.feed_image_url" :title="item.feed_title" :color="item.feed_image_color" :size="20" rounded="sm" />
    <span v-if="showFeed !== false" class="feed">{{ item.feed_title }}</span>
    <div class="main">
      <span class="title">
        <Headphones v-if="item.kind === 'podcast'" class="pod" :size="13" aria-label="Podcast episode" />
        {{ item.title || 'Untitled' }}
      </span>
      <span v-if="item.excerpt" class="excerpt"> — {{ item.excerpt }}</span>
    </div>
    <span class="mobile-meta">
      <span v-if="showFeed !== false" class="m-feed">{{ item.feed_title }}</span>
    </span>
    <time class="time" :datetime="item.published_at" :title="dateTimeTitle(item.published_at)">{{ relativeTime(item.published_at) }}</time>
    <button
      class="star"
      :class="{ on: item.starred }"
      :aria-pressed="item.starred"
      :aria-label="item.starred ? 'Unstar' : 'Star'"
      @click.stop="items.toggleStar(item)"
    >
      <Star :size="15" :fill="item.starred ? 'currentColor' : 'none'" />
    </button>
  </article>
</template>

<style scoped>
.row {
  position: relative;
  display: grid;
  grid-template-columns: 8px 20px minmax(0, 1fr) auto 36px;
  grid-template-areas:
    'dot fav meta time star'
    'dot main main main star';
  align-items: center;
  column-gap: var(--space-3);
  row-gap: 2px;
  padding: var(--space-3) var(--space-2) var(--space-3) var(--space-4);
  border-bottom: 1px solid var(--border);
  transition: background var(--dur-fast) var(--ease);
}
.row:hover { background: var(--surface-hover); }
/* read items are visibly dimmed (when shown in All) */
.row:not(.unread) .fav, .row:not(.unread) .mobile-meta, .row:not(.unread) .feed { opacity: 0.6; }
.row:not(.unread) .title { color: var(--text-3); }
.row.selected { background: var(--accent-softer); }
.row.active { background: var(--accent-soft); }
.row.selected::before, .row.active::before {
  content: ''; position: absolute; left: 0; top: 6px; bottom: 6px; width: 3px; border-radius: 0 3px 3px 0; background: var(--accent);
}
.hit { position: absolute; inset: 0; z-index: 1; border-radius: 0; }
.hit:focus-visible { box-shadow: inset var(--focus-ring); }
.dot { grid-area: dot; width: 8px; height: 8px; border-radius: 50%; background: transparent; transition: background var(--dur) var(--ease), transform var(--dur) var(--ease-spring); transform: scale(0.4); }
.unread .dot { background: var(--unread); transform: scale(1); }
.fav { grid-area: fav; }
.feed { display: none; }
.mobile-meta { grid-area: meta; min-width: 0; font-size: var(--fs-xs); color: var(--text-3); font-weight: 550; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.main {
  grid-area: main; min-width: 0;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  line-height: 1.4;
}
.title { color: var(--text-2); font-weight: 450; font-size: var(--fs-md); }
.unread .title { color: var(--text); font-weight: 650; }
.pod { display: inline; vertical-align: -1px; color: var(--accent); margin-right: 2px; }
.excerpt { display: none; color: var(--text-3); }
.time { grid-area: time; font-size: var(--fs-xs); color: var(--text-3); font-variant-numeric: tabular-nums; white-space: nowrap; }
.star {
  grid-area: star; position: relative; z-index: 2;
  display: grid; place-items: center; width: 36px; height: 36px; border: 0; border-radius: var(--radius-md);
  background: transparent; color: var(--text-3); cursor: pointer; opacity: 0.55;
  transition: opacity var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.star:hover { background: var(--surface); opacity: 1; color: var(--text); }
.star.on { color: var(--warning); opacity: 1; }

/* Single feed: no feed name needed — one compact block with the time on the right */
.row.no-feed {
  grid-template-columns: 8px 20px minmax(0, 1fr) auto 36px;
  grid-template-areas: 'dot fav main time star';
}
.row.no-feed .mobile-meta { display: none; }
.row.no-feed .fav { align-self: start; margin-top: 1px; }
.row.no-feed .time { align-self: start; margin-top: 2px; }

/* Wide container: single-line Gmail-style row */
@container (min-width: 700px) {
  .row.no-feed { grid-template-areas: 'dot fav main time star'; }
  .row.no-feed .fav, .row.no-feed .time { align-self: center; margin-top: 0; }
  .row:not(.no-feed) {
    grid-template-columns: 8px 20px minmax(110px, 170px) minmax(0, 1fr) auto 36px;
    grid-template-areas: 'dot fav feed main time star';
    padding-top: calc(var(--space-2) + 2px); padding-bottom: calc(var(--space-2) + 2px);
  }
  .mobile-meta { display: none; }
  .feed {
    display: block; grid-area: feed; min-width: 0; font-size: var(--fs-sm); color: var(--text-2);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .unread .feed { color: var(--text); font-weight: 600; }
  .main { display: block; white-space: nowrap; text-overflow: ellipsis; }
  .excerpt { display: inline; font-size: var(--fs-sm); }
}
@media (hover: hover) {
  .row:not(:hover) .star:not(.on) { opacity: 0; }
  .row:focus-within .star { opacity: 0.55; }
}
</style>
