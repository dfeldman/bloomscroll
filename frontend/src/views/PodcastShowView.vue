<script setup lang="ts">
// /podcast/:id — a single show (":id" is a SUBSCRIPTION id). OWNED BY FE-POD.
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { AlertCircle, ArrowLeft, CheckCheck, Ellipsis, ExternalLink, Pause, Play, Podcast, RefreshCw, Settings2 } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { Subscription } from '@/api/types'
import EmptyState from '@/components/ui/EmptyState.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import Spinner from '@/components/ui/Spinner.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import DropdownMenu, { type MenuEntry } from '@/components/ui/DropdownMenu.vue'
import { usePageTitle } from '@/components/layout/shell'
import EpisodeRow from '@/components/player/EpisodeRow.vue'
import { cleanAuthor } from '@/components/player/format'
import { useEpisodePages } from '@/components/player/useEpisodePages'
import { useLibraryStore } from '@/stores/library'
import { useItemsStore } from '@/stores/items'
import { usePlayerStore } from '@/stores/player'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const library = useLibraryStore()
const itemsStore = useItemsStore()
const player = usePlayerStore()
const session = useSessionStore()
const ui = useUiStore()

const subId = computed(() => Number(route.params.id))
const fetched = ref<Subscription | null>(null)
const subLoading = ref(false)
const subError = ref<string | null>(null)
const descOpen = ref(false)
const sub = computed<Subscription | null>(() => library.subById.get(subId.value) ?? fetched.value)

async function loadSub() {
  if (library.subById.get(subId.value)) return
  subLoading.value = true
  subError.value = null
  try {
    fetched.value = await api.subscriptions.get(subId.value)
  } catch (e) {
    const status = (e as { status?: number })?.status
    subError.value = status === 404 ? 'not_found' : (e as Error)?.message || 'Could not load this show'
  } finally {
    subLoading.value = false
  }
}
watch(subId, () => {
  fetched.value = null
  descOpen.value = false
  void loadSub()
}, { immediate: true })

usePageTitle(() => sub.value?.custom_title || sub.value?.title || null)

const title = computed(() => sub.value?.custom_title || sub.value?.title || 'Podcast')
const tint = computed(() => (session.appearance.tint_with_artwork ? sub.value?.image_color ?? null : null))
const unread = computed(() => (sub.value ? library.unreadForSub(sub.value.id) : 0))
const description = computed(() => (sub.value?.description || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim())

const filter = ref<'all' | 'unread'>('all')
const eps = useEpisodePages(() => (Number.isFinite(subId.value) ? { subscription_id: subId.value, kind: 'podcast', state: filter.value } : null))

const latestEp = computed(() => eps.items.value[0] ?? null)
const latestIsCurrent = computed(() => !!latestEp.value && player.isCurrent(latestEp.value.id))
const latestStarted = computed(() => !!latestEp.value && player.positionOf(latestEp.value) > 0 && !player.view(latestEp.value).playback_completed)
function playLatest() {
  const ep = latestEp.value
  if (!ep) return
  if (latestIsCurrent.value) player.toggle()
  else player.play(ep)
}

const refreshing = ref(false)
async function refresh() {
  if (!sub.value) return
  refreshing.value = true
  try {
    const s = await library.refreshSubscription(sub.value.id)
    if (s.last_error) ui.toast(`Refreshed with errors: ${s.last_error}`, 'error')
    else ui.toast('Show refreshed', 'success')
    await eps.load()
  } catch (e) {
    ui.toast((e as Error)?.message || 'Refresh failed', 'error')
  } finally {
    refreshing.value = false
  }
}

async function markAllPlayed() {
  if (!sub.value) return
  try {
    const sid = sub.value.id
    await api.items.markRead({ subscription_id: sid, read: true })
    itemsStore.applySubscriptionsReadLocally([sid])
    itemsStore.invalidate()
    player.setReadLocally(eps.items.value.map((i) => i.id), true)
    await library.refreshCounts()
    await eps.load()
    ui.toast('Marked all episodes as played', 'success')
  } catch (e) {
    ui.toast((e as Error)?.message || 'Could not mark episodes', 'error')
  }
}

const menu = computed<MenuEntry[]>(() => [
  { label: 'Mark all as played', icon: CheckCheck, onSelect: markAllPlayed },
  ...(sub.value?.site_url ? [{ label: 'Visit website', icon: ExternalLink, onSelect: () => window.open(sub.value!.site_url!, '_blank', 'noopener') } as MenuEntry] : []),
  { label: 'Show in timeline', icon: Podcast, to: `/feed/${subId.value}` },
  { label: 'Manage feeds', icon: Settings2, to: { path: '/manage', query: { tab: 'feeds' } } },
])

const lastUpdated = computed(() => {
  const d = sub.value?.last_success_at
  if (!d) return ''
  return new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
})
</script>

<template>
  <div class="show-page" :class="{ tinted: !!tint }" :style="tint ? { '--art': tint } : undefined">
    <div class="hero-wash" aria-hidden="true" />

    <!-- Not found / error -->
    <div v-if="!sub && subError" class="inner">
      <EmptyState
        :icon="Podcast"
        :title="subError === 'not_found' ? 'Show not found' : 'Couldn’t load this show'"
        :message="subError === 'not_found' ? 'You may have unsubscribed from it, or the link is out of date.' : subError"
      >
        <RouterLink class="btn" to="/podcasts"><ArrowLeft :size="16" /> All podcasts</RouterLink>
        <button v-if="subError !== 'not_found'" class="btn btn-primary" type="button" @click="loadSub">Try again</button>
      </EmptyState>
    </div>

    <template v-else>
      <header class="hero inner">
        <RouterLink class="back" to="/podcasts"><ArrowLeft :size="16" /> Podcasts</RouterLink>
        <div class="hero-grid">
          <div class="hero-art">
            <Skeleton v-if="!sub" width="100%" height="100%" radius="lg" />
            <FeedArt v-else :src="sub.image_url" :title="title" :color="sub.image_color" :size="240" rounded="lg" />
          </div>
          <div class="hero-text">
            <template v-if="sub">
              <p class="eyebrow">Podcast<template v-if="cleanAuthor(sub.author)"> · {{ cleanAuthor(sub.author) }}</template></p>
              <h1>{{ title }}</h1>
              <p class="stats">
                <span v-if="eps.total.value != null && filter === 'all'">{{ eps.total.value }} episodes</span>
                <span v-else-if="sub.total_count">{{ sub.total_count }} episodes</span>
                <span v-if="unread" class="unplayed">{{ unread }} unplayed</span>
                <span v-if="lastUpdated" class="muted">Updated {{ lastUpdated }}</span>
              </p>
              <p v-if="sub.last_error" class="feed-err"><AlertCircle :size="14" /> {{ sub.last_error }}</p>
              <div v-if="description" class="desc" :class="{ open: descOpen }">
                <p>{{ description }}</p>
                <button v-if="description.length > 180" class="more-link" type="button" @click="descOpen = !descOpen">
                  {{ descOpen ? 'Less' : 'More' }}
                </button>
              </div>
            </template>
            <template v-else>
              <Skeleton width="30%" height="0.8em" />
              <Skeleton width="80%" height="2em" style="margin-top: 10px" />
              <Skeleton :lines="3" height="0.9em" style="margin-top: 14px" />
            </template>

            <div class="hero-actions">
              <button class="btn btn-primary play-latest" type="button" :disabled="!latestEp" @click="playLatest">
                <Pause v-if="latestIsCurrent && player.playing" :size="16" fill="currentColor" :stroke-width="0" />
                <Play v-else :size="16" fill="currentColor" :stroke-width="0" />
                {{ latestIsCurrent && player.playing ? 'Pause' : latestStarted ? 'Resume latest' : 'Play latest' }}
              </button>
              <button class="btn hero-btn" type="button" :disabled="refreshing || !sub" title="Check for new episodes" @click="refresh">
                <RefreshCw :size="16" :class="{ spin: refreshing }" /> <span class="lbl">Refresh</span>
              </button>
              <DropdownMenu :items="menu" label="Show actions" :sheet-title="title">
                <template #trigger="{ toggle, attrs }">
                  <button class="btn hero-btn icon-only" type="button" v-bind="attrs" aria-label="More actions" @click="toggle"><Ellipsis :size="18" /></button>
                </template>
              </DropdownMenu>
            </div>
          </div>
        </div>
      </header>

      <section class="inner episodes">
        <div class="section-head">
          <h2>Episodes</h2>
          <SegmentedControl
            v-model="filter"
            size="sm"
            aria-label="Episode filter"
            :options="[{ value: 'all', label: 'All' }, { value: 'unread', label: 'Unplayed' }]"
          />
        </div>

        <div v-if="eps.loading.value && !eps.items.value.length" class="ep-skels">
          <div v-for="n in 6" :key="n" class="ep-skel">
            <div class="ep-skel-body">
              <Skeleton width="25%" height="0.7em" />
              <Skeleton width="80%" height="1.1em" style="margin-top: 8px" />
              <Skeleton :lines="2" height="0.8em" style="margin-top: 8px" />
            </div>
            <Skeleton :width="46" :height="46" radius="full" />
          </div>
        </div>

        <div v-else-if="eps.error.value && !eps.items.value.length" class="error-card" role="alert">
          <AlertCircle :size="18" />
          <span>Couldn’t load episodes. {{ eps.error.value }}</span>
          <button class="btn btn-sm" type="button" @click="eps.load()">Retry</button>
        </div>

        <EmptyState
          v-else-if="eps.loaded.value && !eps.items.value.length"
          :icon="Podcast"
          :title="filter === 'unread' ? 'No unplayed episodes' : 'No episodes yet'"
          :message="filter === 'unread' ? 'You’ve heard everything from this show.' : 'Try refreshing — episodes appear once the feed has been fetched.'"
        >
          <button v-if="filter === 'unread'" class="btn" type="button" @click="filter = 'all'">Show all episodes</button>
          <button v-else class="btn btn-primary" type="button" :disabled="refreshing" @click="refresh"><RefreshCw :size="16" /> Refresh</button>
        </EmptyState>

        <div v-else class="ep-list">
          <EpisodeRow v-for="it in eps.items.value" :key="it.id" :item="it" :show-feed="false" />
          <div :ref="(el) => (eps.sentinel.value = el as HTMLElement | null)" class="sentinel" />
          <div v-if="eps.loadingMore.value" class="more"><Spinner :size="20" /></div>
          <div v-else-if="eps.hasMore.value" class="more">
            <button class="btn btn-sm" type="button" @click="eps.loadMore()">Load more</button>
          </div>
          <p v-else-if="eps.items.value.length > 8" class="end muted">You’ve reached the first episode.</p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.show-page { --art: var(--accent); position: relative; min-height: 100%; padding-bottom: var(--space-8); isolation: isolate; }
.hero-wash {
  position: absolute; left: 0; right: 0; top: 0; height: 520px; z-index: -1; pointer-events: none;
  background: linear-gradient(180deg, color-mix(in oklab, var(--accent) 6%, var(--bg)), var(--bg));
}
.tinted .hero-wash {
  background:
    radial-gradient(90% 100% at 15% 0%, color-mix(in oklab, var(--art) 30%, var(--bg)) 0%, transparent 75%),
    linear-gradient(180deg, color-mix(in oklab, var(--art) 16%, var(--bg)) 0%, var(--bg) 100%);
}
.inner { max-width: 1000px; margin: 0 auto; padding-left: var(--space-4); padding-right: var(--space-4); }
.back { display: inline-flex; align-items: center; gap: 6px; height: 36px; margin-top: var(--space-2); color: var(--text-2); font-size: var(--fs-sm); font-weight: 600; }
.back:hover { color: var(--text); text-decoration: none; }
/* phones: the frosted top bar already has a back button */
@media (max-width: 767px) { .back { display: none; } }

.hero { padding-top: var(--space-2); padding-bottom: var(--space-5); }
.hero-grid { display: flex; flex-direction: column; align-items: center; gap: var(--space-5); margin-top: var(--space-3); text-align: center; }
.hero-art {
  width: min(64vw, 240px); aspect-ratio: 1; flex: none; border-radius: var(--radius-lg);
  box-shadow: 0 24px 56px color-mix(in oklab, var(--art) 32%, transparent), var(--shadow-lg);
}
.hero-art :deep(.feed-art) { width: 100% !important; height: 100% !important; }
.hero-text { min-width: 0; width: 100%; display: flex; flex-direction: column; align-items: center; }
.hero-text h1 {
  margin: var(--space-1) 0 0; font-family: var(--font-reading); font-size: var(--fs-2xl); font-weight: 600;
  letter-spacing: -0.02em; line-height: 1.1; text-wrap: balance;
}
.stats { display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 14px; margin: var(--space-2) 0 0; font-size: var(--fs-sm); color: var(--text-2); font-variant-numeric: tabular-nums; }
.unplayed { color: var(--accent); font-weight: 650; }
.feed-err { display: inline-flex; align-items: center; gap: 6px; margin: var(--space-2) 0 0; font-size: var(--fs-xs); color: var(--danger); }
.desc { margin-top: var(--space-3); max-width: 62ch; }
.desc p {
  margin: 0; font-size: var(--fs-sm); line-height: 1.6; color: var(--text-2);
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
}
.desc.open p { -webkit-line-clamp: unset; display: block; }
.more-link { border: none; background: none; padding: 0; margin-top: 2px; color: var(--text); font-weight: 650; font-size: var(--fs-sm); cursor: pointer; }
.hero-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--space-2); margin-top: var(--space-4); }
.play-latest { min-width: 160px; min-height: 44px; border-radius: 999px; font-size: var(--fs-md); }
.hero-btn { min-height: 44px; border-radius: 999px; background: color-mix(in oklab, var(--surface) 70%, transparent); backdrop-filter: blur(8px); }
.icon-only { width: 44px; padding: 0; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.episodes { margin-top: var(--space-2); }
.section-head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); padding-bottom: var(--space-2); margin-bottom: var(--space-1); border-bottom: 1px solid var(--border); }
.section-head h2 { margin: 0; font-size: var(--fs-lg); font-weight: 700; }
.ep-list { display: flex; flex-direction: column; margin: 0 calc(-1 * var(--space-3)); }
.ep-list :deep(.ep + .ep)::before { content: ''; position: absolute; top: 0; left: var(--space-3); right: var(--space-3); border-top: 1px solid var(--border); }
.ep-skels { display: flex; flex-direction: column; gap: var(--space-5); padding: var(--space-4) 0; }
.ep-skel { display: grid; grid-template-columns: 1fr auto; gap: var(--space-3); align-items: center; }
.ep-skel-body { min-width: 0; }
.sentinel { height: 1px; }
.more { display: flex; justify-content: center; padding: var(--space-4); }
.end { text-align: center; font-size: var(--fs-sm); padding: var(--space-4); margin: 0; }
.error-card {
  display: flex; align-items: center; gap: var(--space-3); margin-top: var(--space-4); padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg);
  background: color-mix(in oklab, var(--danger) 9%, var(--surface)); border: 1px solid color-mix(in oklab, var(--danger) 25%, transparent); font-size: var(--fs-sm);
}
.error-card > svg { color: var(--danger); flex: none; }
.error-card span { flex: 1; }

@media (min-width: 720px) {
  .inner { padding-left: var(--space-5); padding-right: var(--space-5); }
  .hero-grid { flex-direction: row; align-items: flex-end; text-align: left; gap: var(--space-6); }
  .hero-art { width: 220px; }
  .hero-text { align-items: flex-start; }
  .hero-text h1 { font-size: var(--fs-3xl); }
  .stats, .hero-actions { justify-content: flex-start; }
}
@media (min-width: 1024px) {
  .inner { padding-left: var(--space-6); padding-right: var(--space-6); }
  .hero { padding-top: var(--space-4); }
  .hero-art { width: 248px; }
}
@media (max-width: 400px) {
  .hero-btn .lbl { display: none; }
  .hero-btn:not(.icon-only) { width: 44px; padding: 0; }
}
</style>
