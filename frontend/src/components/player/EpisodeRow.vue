<script setup lang="ts">
// Rich podcast episode row used by PodcastsView and PodcastShowView. OWNED BY FE-POD.
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { Check, ChevronDown, CircleCheck, Ellipsis, ExternalLink, ListChecks, ListEnd, ListPlus, ListStart, ListX, Podcast, RotateCcw } from 'lucide-vue-next'
import FeedArt from '@/components/ui/FeedArt.vue'
import DropdownMenu, { type MenuEntry } from '@/components/ui/DropdownMenu.vue'
import type { ItemSummary } from '@/api/types'
import { usePlayerStore } from '@/stores/player'
import PlayButton from './PlayButton.vue'
import ShowNotes from './ShowNotes.vue'
import { episodeArt, episodeColor, episodeLabel, formatDuration, formatEpisodeDate, formatRemaining } from './format'

const props = withDefaults(defineProps<{ item: ItemSummary; showFeed?: boolean; showArt?: boolean }>(), {
  showFeed: true,
  showArt: true,
})

const player = usePlayerStore()
const expanded = ref(false)

const it = computed(() => player.view(props.item))
const isCur = computed(() => player.isCurrent(props.item.id))
const isPlaying = computed(() => isCur.value && player.playing)
const pos = computed(() => player.positionOf(props.item))
// Podcast semantics: unread = unplayed. Read-but-never-started also counts as played.
const played = computed(() => it.value.playback_completed || (it.value.read && pos.value <= 0))
const dur = computed(() => player.durationOf(props.item))
const started = computed(() => !played.value && pos.value > 0)
const prog = computed(() => (played.value ? 0 : player.progressOf(props.item)))
const queued = computed(() => player.isQueued(props.item.id))
const timeLabel = computed(() => {
  if (played.value) return 'Played'
  if (started.value && dur.value) return formatRemaining(pos.value, dur.value)
  return formatDuration(dur.value)
})
const meta = computed(() => [formatEpisodeDate(props.item.published_at), episodeLabel(props.item)].filter(Boolean).join(' · '))

function onPlay() {
  if (isCur.value) player.toggle()
  else player.play(props.item)
}
function toggleQueue() {
  if (queued.value) player.removeFromQueue(props.item.id)
  else player.enqueue(props.item)
}

const menu = computed<MenuEntry[]>(() => [
  { label: 'Play next', icon: ListStart, disabled: isCur.value, onSelect: () => player.playNext(props.item) },
  queued.value
    ? { label: 'Remove from Up Next', icon: ListX, onSelect: () => player.removeFromQueue(props.item.id) }
    : { label: 'Add to end of Up Next', icon: ListEnd, disabled: isCur.value, onSelect: () => player.enqueue(props.item) },
  { divider: true },
  played.value
    ? { label: 'Mark as unplayed', icon: RotateCcw, onSelect: () => player.markPlayed(props.item, false) }
    : { label: 'Mark as played', icon: CircleCheck, onSelect: () => player.markPlayed(props.item, true) },
  { divider: true },
  ...(props.showFeed ? [{ label: 'Go to show', icon: Podcast, to: `/podcast/${props.item.subscription_id}` } as MenuEntry] : []),
  { label: 'Open episode page', icon: ExternalLink, to: `/item/${props.item.id}` },
])
</script>

<template>
  <article class="ep" :class="{ played, current: isCur, expanded }">
    <div class="ep-grid">
      <button v-if="showArt" class="ep-art" type="button" :aria-label="`Play ${item.title}`" @click="onPlay">
        <FeedArt :src="episodeArt(item)" :title="item.feed_title" :color="episodeColor(item)" :size="64" rounded="md" />
        <span v-if="isCur" class="now" aria-hidden="true">
          <span v-if="isPlaying" class="eq"><i /><i /><i /></span>
          <span v-else class="now-paused" />
        </span>
      </button>

      <div class="ep-body">
        <div class="ep-eyebrow">
          <span v-if="!it.read && !played" class="unread-dot" aria-label="Unplayed" />
          <RouterLink v-if="showFeed" class="ep-feed" :to="`/podcast/${item.subscription_id}`">{{ item.feed_title }}</RouterLink>
          <span v-if="showFeed && meta" class="sep" aria-hidden="true">·</span>
          <span class="ep-date">{{ meta }}</span>
        </div>
        <button class="ep-title" type="button" :aria-expanded="expanded" @click="expanded = !expanded">
          {{ item.title || 'Untitled episode' }}
        </button>
        <p v-if="item.excerpt && !expanded" class="ep-excerpt">{{ item.excerpt }}</p>

        <div class="ep-foot">
          <span class="time-pill" :class="{ started, played }">
            <Check v-if="played" :size="13" :stroke-width="2.6" />
            <span v-if="started" class="mini-bar" aria-hidden="true"><span :style="{ transform: `scaleX(${prog})` }" /></span>
            <span class="tnum">{{ timeLabel || '—' }}</span>
          </span>
          <button
            class="act"
            :class="{ on: queued }"
            type="button"
            :disabled="isCur"
            :aria-label="queued ? 'Remove from Up Next' : 'Add to Up Next'"
            :title="queued ? 'In Up Next — click to remove' : 'Add to Up Next'"
            @click="toggleQueue"
          >
            <ListChecks v-if="queued" :size="18" />
            <ListPlus v-else :size="18" />
            <span class="act-label">{{ queued ? 'Queued' : 'Up next' }}</span>
          </button>
          <button class="act notes-btn" type="button" :aria-expanded="expanded" :title="expanded ? 'Hide notes' : 'Show notes'" @click="expanded = !expanded">
            <ChevronDown :size="18" class="chev" />
            <span class="act-label">Notes</span>
          </button>
          <DropdownMenu :items="menu" label="Episode actions" :sheet-title="item.title || undefined">
            <template #trigger="{ toggle, attrs }">
              <button class="act" type="button" v-bind="attrs" aria-label="More actions" @click="toggle"><Ellipsis :size="18" /></button>
            </template>
          </DropdownMenu>
        </div>
      </div>

      <div class="ep-play">
        <PlayButton
          :playing="isPlaying"
          :loading="isCur && player.loading"
          :progress="prog"
          :size="46"
          :variant="isCur ? 'solid' : 'soft'"
          :label="isPlaying ? 'Pause' : started ? 'Resume' : 'Play'"
          @click="onPlay"
        />
      </div>
    </div>

    <Transition name="notes">
      <div v-if="expanded" class="ep-notes">
        <ShowNotes :item-id="item.id" :item="item" />
      </div>
    </Transition>
  </article>
</template>

<style scoped>
.ep {
  position: relative; padding: var(--space-4) var(--space-3);
  border-radius: var(--radius-lg);
  transition: background var(--dur-fast) var(--ease);
}
.ep:hover { background: var(--surface-hover); }
.ep.current { background: var(--accent-softer); }
.ep-grid { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: var(--space-3); align-items: start; }
.ep-art { position: relative; display: grid; padding: 0; border: none; background: none; cursor: pointer; border-radius: var(--radius-md); box-shadow: var(--shadow-sm); }
.now { position: absolute; inset: 0; display: grid; place-items: center; border-radius: var(--radius-md); background: color-mix(in oklab, var(--bg) 45%, transparent); backdrop-filter: blur(2px); }
.eq { display: flex; align-items: flex-end; gap: 3px; height: 18px; }
.eq i { display: block; width: 3px; height: 100%; background: var(--accent); border-radius: 2px; animation: eq 1s var(--ease) infinite; transform-origin: bottom; }
.eq i:nth-child(2) { animation-delay: -0.35s; }
.eq i:nth-child(3) { animation-delay: -0.7s; }
@keyframes eq { 0%, 100% { transform: scaleY(0.3); } 50% { transform: scaleY(1); } }
:root[data-reduce-motion] .eq i { animation: none; transform: scaleY(0.7); }
@media (prefers-reduced-motion: reduce) { .eq i { animation: none; transform: scaleY(0.7); } }
.now-paused { width: 10px; height: 10px; border-radius: 50%; background: var(--accent); }

.ep-body { min-width: 0; }
.ep-eyebrow { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; }
.unread-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--unread); flex: none; }
.ep-feed { color: var(--text-2); font-weight: 650; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.ep-feed:hover { color: var(--accent); text-decoration: none; }
.ep-date { overflow: hidden; text-overflow: ellipsis; }
.sep { color: var(--text-3); }
.ep-title {
  display: block; width: 100%; margin: 3px 0 0; padding: 0; border: none; background: none; text-align: left; cursor: pointer;
  font-family: var(--font-reading); font-size: var(--fs-lg); font-weight: 600; line-height: 1.28; color: var(--text); letter-spacing: -0.005em;
}
.ep-title:hover { color: var(--accent); }
.played .ep-title { color: var(--text-2); }
.ep-excerpt {
  margin: 4px 0 0; font-size: var(--fs-sm); line-height: 1.5; color: var(--text-2);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.ep-foot { display: flex; align-items: center; gap: 2px; margin-top: var(--space-2); min-width: 0; }
.time-pill {
  display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 var(--space-2); margin-right: var(--space-1);
  border-radius: 999px; background: color-mix(in oklab, var(--text) 6%, transparent);
  font-size: var(--fs-xs); font-weight: 600; color: var(--text-2); white-space: nowrap; min-width: 0; overflow: hidden; flex: 0 1 auto;
}
.time-pill.started { color: var(--accent); background: var(--accent-softer); }
.time-pill.played { color: var(--success); background: color-mix(in oklab, var(--success) 12%, transparent); }
.tnum { font-variant-numeric: tabular-nums; }
.mini-bar { position: relative; width: 28px; height: 4px; border-radius: 999px; overflow: hidden; background: color-mix(in oklab, var(--accent) 22%, transparent); }
.mini-bar span { position: absolute; inset: 0; background: var(--accent); transform-origin: left; border-radius: inherit; }
.act {
  flex: none; display: inline-flex; align-items: center; gap: 5px; height: 36px; min-width: 36px; padding: 0 var(--space-2);
  border: none; border-radius: var(--radius-md); background: transparent; color: var(--text-3);
  font-size: var(--fs-xs); font-weight: 600; cursor: pointer; justify-content: center;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.act:hover:not(:disabled) { background: color-mix(in oklab, var(--text) 7%, transparent); color: var(--text); }
.act:disabled { opacity: 0.4; cursor: default; }
.act.on { color: var(--accent); }
.act-label { display: none; }
.chev { transition: transform var(--dur) var(--ease); }
.expanded .chev { transform: rotate(180deg); }
.ep-play { align-self: center; }

.ep-notes {
  margin: var(--space-3) 0 0; padding: var(--space-4); border-radius: var(--radius-md);
  background: var(--surface); border: 1px solid var(--border);
  max-height: 60vh; overflow-y: auto; overscroll-behavior: contain;
}
.notes-enter-active, .notes-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.notes-enter-from, .notes-leave-to { opacity: 0; transform: translateY(-4px); }

@media (max-width: 479px) {
  .ep { padding: var(--space-3) var(--space-2); }
  .ep-art :deep(.feed-art) { width: 52px !important; height: 52px !important; }
  .ep-excerpt { display: none; }
  .ep-title { font-size: var(--fs-md); }
}
@media (min-width: 640px) {
  .act-label { display: inline; }
  .ep-notes { margin-left: calc(64px + var(--space-3)); }
}
</style>
