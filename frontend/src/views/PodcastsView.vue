<script setup lang="ts">
// /podcasts — Continue listening, Your shows, Latest episodes. OWNED BY FE-POD.
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { AlertCircle, Headphones, ListMusic, Plus, RefreshCw } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ItemSummary } from '@/api/types'
import EmptyState from '@/components/ui/EmptyState.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Spinner from '@/components/ui/Spinner.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import UnreadBadge from '@/components/ui/UnreadBadge.vue'
import ContinueCard from '@/components/player/ContinueCard.vue'
import EpisodeRow from '@/components/player/EpisodeRow.vue'
import { cleanAuthor } from '@/components/player/format'
import { useEpisodePages } from '@/components/player/useEpisodePages'
import { useLibraryStore } from '@/stores/library'
import { usePlayerStore } from '@/stores/player'
import { useUiStore } from '@/stores/ui'
import { useBreakpoints } from '@/composables/useBreakpoints'

const library = useLibraryStore()
const player = usePlayerStore()
const ui = useUiStore()
const { isMobile } = useBreakpoints()

const libError = ref<string | null>(null)
onMounted(async () => {
  if (!library.loaded) {
    try {
      await library.load()
    } catch (e) {
      libError.value = (e as Error)?.message || 'Could not load your library'
    }
  }
})

const shows = computed(() =>
  [...library.podcasts].sort((a, b) => library.unreadForSub(b.id) - library.unreadForSub(a.id) || a.title.localeCompare(b.title)),
)
const noPodcasts = computed(() => library.loaded && library.podcasts.length === 0)
const showAllShows = ref(false)
const SHOW_LIMIT = 12
const visibleShows = computed(() => (showAllShows.value ? shows.value : shows.value.slice(0, SHOW_LIMIT)))

// ---- Continue listening
const inProgress = ref<ItemSummary[]>([])
const ipLoading = ref(true)
async function loadInProgress() {
  ipLoading.value = true
  try {
    const page = await api.items.list({ kind: 'podcast', state: 'in_progress', limit: 20 })
    inProgress.value = page.items
  } catch {
    inProgress.value = []
  } finally {
    ipLoading.value = false
  }
}
onMounted(loadInProgress)
const continueItems = computed(() => {
  const list = inProgress.value.filter((i) => !player.view(i).playback_completed)
  // Surface the episode currently loaded in the player first.
  const cur = player.current
  if (cur && !cur.playback_completed && player.position > 0 && !list.some((i) => i.id === cur.id)) list.unshift(cur as ItemSummary)
  return list.sort((a, b) => Number(player.isCurrent(b.id)) - Number(player.isCurrent(a.id)))
})

// ---- Latest episodes
const filter = ref<'unread' | 'all'>('unread')
const latest = useEpisodePages(() => (noPodcasts.value ? null : { kind: 'podcast', state: filter.value }))

const unplayedCount = computed(() => library.counts.podcasts_unread)
const refreshing = ref(false)
async function refresh() {
  refreshing.value = true
  try {
    await Promise.all([latest.load(), loadInProgress(), library.refreshCounts()])
  } finally {
    refreshing.value = false
  }
}
function playAllUnplayed() {
  const items = latest.items.value.filter((i) => !player.view(i).playback_completed)
  if (!items.length) return
  player.play(items[0])
  for (const i of items.slice(1, 25)) player.enqueue(i)
  ui.toast(`Playing ${Math.min(items.length, 25)} episodes`, 'success')
}
</script>

<template>
  <div class="pod-page">
    <header class="page-head">
      <div class="head-text">
        <p class="eyebrow">Listen</p>
        <h1>Podcasts</h1>
        <p v-if="library.loaded && !noPodcasts" class="head-sub">
          {{ library.podcasts.length }} show{{ library.podcasts.length === 1 ? '' : 's' }}
          <template v-if="unplayedCount"> · <strong>{{ unplayedCount }}</strong> unplayed</template>
        </p>
      </div>
      <Teleport defer to="#topbar-actions" :disabled="!isMobile">
      <div class="head-actions" :class="{ 'in-bar': isMobile }">
        <button v-if="!noPodcasts" class="icon-btn" type="button" aria-label="Refresh" title="Refresh" :disabled="refreshing" @click="refresh">
          <RefreshCw :size="18" :class="{ spin: refreshing }" />
        </button>
        <button class="btn btn-primary" type="button" @click="ui.openAddFeed()"><Plus :size="16" /> <span>Add podcast</span></button>
      </div>
      </Teleport>
    </header>

    <div v-if="libError" class="error-card" role="alert">
      <AlertCircle :size="18" />
      <span>{{ libError }}</span>
      <button class="btn btn-sm" type="button" @click="library.load().then(() => (libError = null)).catch(() => {})">Retry</button>
    </div>

    <EmptyState
      v-else-if="noPodcasts"
      :icon="Headphones"
      title="Your listening room is empty"
      message="Subscribe to a podcast by pasting its RSS feed or website. New episodes will show up here, ready to play."
    >
      <button class="btn btn-primary" type="button" @click="ui.openAddFeed()"><Plus :size="16" /> Add a podcast</button>
    </EmptyState>

    <template v-else>
      <!-- Continue listening -->
      <section v-if="ipLoading || continueItems.length" class="section">
        <div class="section-head">
          <h2>Continue listening</h2>
        </div>
        <div class="h-scroll">
          <template v-if="ipLoading && !continueItems.length">
            <div v-for="n in 4" :key="n" class="cc-skel">
              <Skeleton :width="168" :height="168" radius="lg" />
              <Skeleton width="60%" height="0.7em" style="margin-top: 12px" />
              <Skeleton :lines="2" height="0.9em" style="margin-top: 8px" />
            </div>
          </template>
          <ContinueCard v-for="it in continueItems" v-else :key="it.id" :item="it" />
        </div>
      </section>

      <!-- Your shows -->
      <section class="section">
        <div class="section-head">
          <h2>Your shows</h2>
          <button v-if="shows.length > SHOW_LIMIT" class="btn btn-ghost btn-sm" type="button" @click="showAllShows = !showAllShows">
            {{ showAllShows ? 'Show less' : `See all ${shows.length}` }}
          </button>
        </div>
        <div class="shows-grid">
          <template v-if="!library.loaded">
            <div v-for="n in 6" :key="n" class="show-tile">
              <Skeleton width="100%" height="auto" radius="lg" style="aspect-ratio: 1" />
              <Skeleton width="70%" height="0.8em" style="margin-top: 10px" />
            </div>
          </template>
          <RouterLink v-for="s in visibleShows" v-else :key="s.id" class="show-tile" :to="`/podcast/${s.id}`" :title="s.title">
            <span class="show-art" :style="s.image_color ? { '--art': s.image_color } : undefined">
              <FeedArt :src="s.image_url" :title="s.title" :color="s.image_color" :size="200" rounded="lg" />
              <span class="show-badge"><UnreadBadge :count="library.unreadForSub(s.id)" variant="solid" /></span>
            </span>
            <span class="show-title">{{ s.title }}</span>
            <span v-if="s.author" class="show-author">{{ cleanAuthor(s.author) }}</span>
          </RouterLink>
        </div>
      </section>

      <!-- Latest episodes -->
      <section class="section">
        <div class="section-head latest-head">
          <h2>Latest episodes</h2>
          <div class="row">
            <button
              v-if="filter === 'unread' && latest.items.value.length > 1"
              class="btn btn-ghost btn-sm"
              type="button"
              title="Play all unplayed, in order"
              @click="playAllUnplayed"
            >
              <ListMusic :size="15" /> Play all
            </button>
            <SegmentedControl
              v-model="filter"
              size="sm"
              aria-label="Episode filter"
              :options="[{ value: 'unread', label: 'Unplayed' }, { value: 'all', label: 'All' }]"
            />
          </div>
        </div>

        <div v-if="latest.loading.value && !latest.items.value.length" class="ep-skels">
          <div v-for="n in 5" :key="n" class="ep-skel">
            <Skeleton :width="64" :height="64" radius="md" />
            <div class="ep-skel-body">
              <Skeleton width="35%" height="0.7em" />
              <Skeleton width="85%" height="1.1em" style="margin-top: 8px" />
              <Skeleton width="60%" height="0.8em" style="margin-top: 8px" />
            </div>
            <Skeleton :width="46" :height="46" radius="full" />
          </div>
        </div>

        <div v-else-if="latest.error.value && !latest.items.value.length" class="error-card" role="alert">
          <AlertCircle :size="18" />
          <span>Couldn’t load episodes. {{ latest.error.value }}</span>
          <button class="btn btn-sm" type="button" @click="latest.load()">Retry</button>
        </div>

        <EmptyState
          v-else-if="latest.loaded.value && !latest.items.value.length"
          :icon="Headphones"
          :title="filter === 'unread' ? 'You’re all caught up' : 'No episodes yet'"
          :message="filter === 'unread' ? 'Every episode has been played. New ones will appear here as your shows publish.' : 'Episodes will appear after your podcasts are fetched.'"
        >
          <button v-if="filter === 'unread'" class="btn" type="button" @click="filter = 'all'">Show all episodes</button>
        </EmptyState>

        <div v-else class="ep-list">
          <EpisodeRow v-for="it in latest.items.value" :key="it.id" :item="it" />
          <div :ref="(el) => (latest.sentinel.value = el as HTMLElement | null)" class="sentinel" />
          <div v-if="latest.loadingMore.value" class="more"><Spinner :size="20" /></div>
          <div v-else-if="latest.error.value" class="more">
            <button class="btn btn-sm" type="button" @click="latest.loadMore()">Load more</button>
          </div>
          <p v-else-if="!latest.hasMore.value && latest.items.value.length > 8" class="end muted">That’s everything.</p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.pod-page {
  max-width: 1080px; margin: 0 auto;
  padding: var(--space-5) var(--space-4) var(--space-8);
}
.page-head { display: flex; align-items: flex-end; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-5); }
.page-head h1 { margin: 2px 0 0; font-family: var(--font-reading); font-size: var(--fs-3xl); font-weight: 600; letter-spacing: -0.02em; line-height: 1.05; }
.head-sub { margin: var(--space-2) 0 0; color: var(--text-2); font-size: var(--fs-sm); font-variant-numeric: tabular-nums; }
.head-sub strong { color: var(--accent); font-weight: 650; }
.head-actions { display: flex; align-items: center; gap: var(--space-2); flex: none; }
/* phones: actions live in the frosted top bar */
.head-actions.in-bar { gap: 2px; }
.head-actions.in-bar .btn { width: 36px; height: 36px; min-height: 36px; padding: 0; border-radius: 50%; justify-content: center; box-shadow: none; }
.head-actions.in-bar .btn span { display: none; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.section { margin-top: var(--space-6); }
.section:first-of-type { margin-top: 0; }
.section-head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); margin-bottom: var(--space-3); }
.section-head h2 { margin: 0; font-size: var(--fs-lg); font-weight: 700; letter-spacing: -0.01em; }
.latest-head { flex-wrap: wrap; }

.h-scroll {
  display: flex; gap: var(--space-4); overflow-x: auto; scroll-snap-type: x mandatory; scroll-padding: 0 var(--space-4);
  margin: 0 calc(-1 * var(--space-4)); padding: var(--space-1) var(--space-4) var(--space-3);
  scrollbar-width: none;
}
.h-scroll::-webkit-scrollbar { display: none; }
.cc-skel { width: 168px; flex: none; }

.shows-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: var(--space-4) var(--space-3); }
.show-tile { display: flex; flex-direction: column; min-width: 0; color: inherit; text-decoration: none; }
.show-tile:hover { text-decoration: none; }
.show-art {
  --art: var(--text); position: relative; display: block; aspect-ratio: 1; border-radius: var(--radius-lg);
  box-shadow: 0 8px 22px color-mix(in oklab, var(--art) 18%, transparent), var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}
.show-art :deep(.feed-art) { width: 100% !important; height: 100% !important; }
.show-tile:hover .show-art { transform: translateY(-3px); box-shadow: 0 14px 30px color-mix(in oklab, var(--art) 26%, transparent), var(--shadow-md); }
.show-badge { position: absolute; top: -6px; right: -6px; }
.show-title { margin-top: var(--space-2); font-size: var(--fs-sm); font-weight: 650; color: var(--text); line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.show-author { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.ep-list { display: flex; flex-direction: column; margin: 0 calc(-1 * var(--space-3)); }
.ep-list :deep(.ep + .ep)::before {
  content: ''; position: absolute; top: 0; left: var(--space-3); right: var(--space-3); border-top: 1px solid var(--border);
}
.ep-skels { display: flex; flex-direction: column; gap: var(--space-5); padding: var(--space-3) 0; }
.ep-skel { display: grid; grid-template-columns: auto 1fr auto; gap: var(--space-3); align-items: center; }
.ep-skel-body { min-width: 0; }
.sentinel { height: 1px; }
.more { display: flex; justify-content: center; padding: var(--space-4); }
.end { text-align: center; font-size: var(--fs-sm); padding: var(--space-4); margin: 0; }

.error-card {
  display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg);
  background: color-mix(in oklab, var(--danger) 9%, var(--surface)); border: 1px solid color-mix(in oklab, var(--danger) 25%, transparent);
  color: var(--text); font-size: var(--fs-sm);
}
.error-card > svg { color: var(--danger); flex: none; }
.error-card span { flex: 1; }

@media (min-width: 640px) {
  .pod-page { padding-left: var(--space-5); padding-right: var(--space-5); }
  .h-scroll { margin: 0 calc(-1 * var(--space-5)); padding-left: var(--space-5); padding-right: var(--space-5); }
  .shows-grid { grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: var(--space-5) var(--space-4); }
}
@media (min-width: 1024px) {
  .pod-page { padding-top: var(--space-6); padding-left: var(--space-6); padding-right: var(--space-6); }
  .h-scroll { margin: 0 calc(-1 * var(--space-6)); padding-left: var(--space-6); padding-right: var(--space-6); }
}
@media (max-width: 479px) {
  .head-actions .btn span { display: none; }
  .head-actions .btn { padding: 0 var(--space-3); }
  .page-head h1 { font-size: var(--fs-2xl); }
}
</style>
