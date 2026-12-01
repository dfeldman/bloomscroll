<script setup lang="ts">
// Action bar for an item: star, read/unread, open original, share, (podcast) play + queue.
// OWNED BY FE-READ.
import { computed } from 'vue'
import { Circle, CircleCheck, ExternalLink, ListPlus, Pause, Play, Share, Star } from 'lucide-vue-next'
import type { ItemSummary } from '@/api/types'
import { useItemsStore } from '@/stores/items'
import { usePlayerStore } from '@/stores/player'
import { useUiStore } from '@/stores/ui'
import { openOriginal, shareItem } from './dom'

const props = withDefaults(defineProps<{ item: ItemSummary; labels?: boolean; showPlay?: boolean }>(), {
  labels: true,
  showPlay: true,
})

const items = useItemsStore()
const player = usePlayerStore()
const ui = useUiStore()

const isPodcast = computed(() => !!props.item.enclosure && props.item.kind === 'podcast')
const isPlaying = computed(() => player.isCurrent(props.item.id) && player.playing)

function play() {
  if (player.isCurrent(props.item.id)) player.toggle()
  else player.play(props.item)
}
function queue() {
  player.enqueue(props.item)
  ui.toast('Added to queue', 'success')
}
</script>

<template>
  <div class="actions" :class="{ 'no-labels': !labels }" role="toolbar" aria-label="Article actions">
    <button
      v-if="isPodcast && showPlay"
      class="act act-play"
      :aria-label="isPlaying ? 'Pause episode' : 'Play episode'"
      @click.stop="play"
    >
      <Pause v-if="isPlaying" :size="16" /><Play v-else :size="16" />
      <span class="lbl">{{ isPlaying ? 'Pause' : 'Play' }}</span>
    </button>
    <button v-if="isPodcast" class="act" aria-label="Add to queue" title="Add to queue" @click.stop="queue">
      <ListPlus :size="16" /><span class="lbl">Queue</span>
    </button>
    <button
      class="act"
      :class="{ on: item.starred }"
      :aria-pressed="item.starred"
      :aria-label="item.starred ? 'Unstar' : 'Star'"
      title="Star (s)"
      @click.stop="items.toggleStar(item)"
    >
      <Star :size="16" :fill="item.starred ? 'currentColor' : 'none'" />
      <span class="lbl">{{ item.starred ? 'Starred' : 'Star' }}</span>
    </button>
    <button
      class="act"
      :aria-label="item.read ? 'Mark as unread' : 'Mark as read'"
      title="Toggle read (m)"
      @click.stop="items.toggleRead(item)"
    >
      <Circle v-if="item.read" :size="16" /><CircleCheck v-else :size="16" />
      <span class="lbl">{{ item.read ? 'Keep unread' : 'Mark read' }}</span>
    </button>
    <span class="spacer" />
    <button v-if="item.url" class="act" aria-label="Share or copy link" title="Share / copy link" @click.stop="shareItem(item)">
      <Share :size="16" /><span class="lbl">Share</span>
    </button>
    <a
      v-if="item.url"
      class="act"
      :href="item.url"
      target="_blank"
      rel="noopener noreferrer"
      title="Open original (v)"
      @click.stop.prevent="openOriginal(item)"
    >
      <ExternalLink :size="16" /><span class="lbl">Original</span>
    </a>
  </div>
</template>

<style scoped>
.actions { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.spacer { flex: 1; }
.act {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-height: 36px; min-width: 40px; padding: 0 12px;
  border: 1px solid transparent; border-radius: 999px; background: transparent;
  color: var(--text-2); font-family: var(--font-ui); font-size: var(--fs-sm); font-weight: 550;
  cursor: pointer; text-decoration: none; white-space: nowrap;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);
}
.act:hover { background: var(--surface-hover); color: var(--text); text-decoration: none; }
.act:active { transform: scale(0.96); }
.act.on { color: var(--warning); }
.act-play { background: var(--accent); color: var(--accent-contrast); }
.act-play:hover { background: color-mix(in oklab, var(--accent) 88%, black); color: var(--accent-contrast); }
.no-labels .lbl { display: none; }
.no-labels .act { padding: 0; width: 40px; height: 40px; }
@container (max-width: 480px) {
  .lbl { display: none; }
  .act { padding: 0; width: 40px; }
}
</style>
