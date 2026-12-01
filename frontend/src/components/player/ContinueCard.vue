<script setup lang="ts">
// "Continue listening" card: artwork with a progress-ring play button. OWNED BY FE-POD.
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import FeedArt from '@/components/ui/FeedArt.vue'
import type { ItemSummary } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'
import PlayButton from './PlayButton.vue'
import { episodeArt, episodeColor, formatRemaining } from './format'

const props = defineProps<{ item: ItemSummary }>()
const player = usePlayerStore()
const session = useSessionStore()

const isCur = computed(() => player.isCurrent(props.item.id))
const isPlaying = computed(() => isCur.value && player.playing)
const prog = computed(() => player.progressOf(props.item))
const left = computed(() => formatRemaining(player.positionOf(props.item), player.durationOf(props.item)))
const tint = computed(() => (session.appearance.tint_with_artwork ? episodeColor(props.item) : null))

function onPlay() {
  if (isCur.value) player.toggle()
  else player.play(props.item)
}
</script>

<template>
  <div class="cc" :class="{ current: isCur }" :style="tint ? { '--art': tint } : undefined">
    <div class="cc-art">
      <FeedArt :src="episodeArt(item)" :title="item.feed_title" :color="episodeColor(item)" :size="168" rounded="lg" />
      <div class="cc-play">
        <PlayButton
          :playing="isPlaying"
          :loading="isCur && player.loading"
          :progress="Math.max(prog, 0.02)"
          :size="52"
          variant="contrast"
          :label="isPlaying ? 'Pause' : 'Resume'"
          @click="onPlay"
        />
      </div>
      <div class="cc-bar" aria-hidden="true"><span :style="{ transform: `scaleX(${prog})` }" /></div>
    </div>
    <RouterLink class="cc-feed" :to="`/podcast/${item.subscription_id}`">{{ item.feed_title }}</RouterLink>
    <button class="cc-title" type="button" @click="onPlay">{{ item.title || 'Untitled episode' }}</button>
    <span class="cc-left">{{ left }}</span>
  </div>
</template>

<style scoped>
.cc { --art: var(--accent); width: 168px; flex: none; display: flex; flex-direction: column; scroll-snap-align: start; }
.cc-art {
  position: relative; width: 168px; height: 168px; border-radius: var(--radius-lg); overflow: hidden;
  box-shadow: 0 10px 28px color-mix(in oklab, var(--art) 22%, transparent), var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}
.cc:hover .cc-art { transform: translateY(-2px); box-shadow: 0 16px 36px color-mix(in oklab, var(--art) 28%, transparent), var(--shadow-md); }
.cc-play { position: absolute; right: 10px; bottom: 14px; border-radius: 50%; background: color-mix(in oklab, var(--bg) 70%, transparent); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); padding: 2px; }
.cc-bar { position: absolute; left: 0; right: 0; bottom: 0; height: 4px; background: color-mix(in oklab, var(--bg) 50%, transparent); }
.cc-bar span { position: absolute; inset: 0; background: var(--accent); transform-origin: left; }
.cc-feed { margin-top: var(--space-3); font-size: var(--fs-xs); font-weight: 650; color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cc-feed:hover { color: var(--accent); text-decoration: none; }
.cc-title {
  margin-top: 2px; padding: 0; border: none; background: none; text-align: left; cursor: pointer; color: var(--text);
  font-family: var(--font-reading); font-size: var(--fs-md); font-weight: 600; line-height: 1.28;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.cc-title:hover { color: var(--accent); }
.cc-left { margin-top: 4px; font-size: var(--fs-xs); color: var(--accent); font-weight: 600; font-variant-numeric: tabular-nums; }
@media (max-width: 479px) {
  .cc, .cc-art { width: 144px; }
  .cc-art { height: 144px; }
  .cc-art :deep(.feed-art) { width: 144px !important; height: 144px !important; }
}
</style>
