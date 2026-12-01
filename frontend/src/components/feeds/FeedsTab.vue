<script setup lang="ts">
// Manage → Feeds: searchable, filterable subscription list with bulk actions.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ArrowDownWideNarrow, CircleAlert, FolderMinus, FolderPlus, Inbox, LayoutGrid, List, ListChecks, Plus, Podcast,
  Rss, Search, Trash2, X,
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ID, Subscription } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useItemsStore } from '@/stores/items'
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Spinner from '@/components/ui/Spinner.vue'
import FeedItem from './FeedItem.vue'
import EditSubscription from './EditSubscription.vue'
import ConfirmDialog from './ui/ConfirmDialog.vue'
import MSegmented from './ui/MSegmented.vue'
import { collectionIcon, guessIcon, randomSwatch } from './icons'
import { errorMessage, plural } from './util'

const library = useLibraryStore()
const itemsStore = useItemsStore()
const ui = useUiStore()

const VIEW_KEY = 'bloomscroll.manage.feedsLayout'
function readLayout(): 'list' | 'grid' {
  try {
    return localStorage.getItem(VIEW_KEY) === 'grid' ? 'grid' : 'list'
  } catch {
    return 'list'
  }
}
const layout = ref<'list' | 'grid'>(readLayout())
watch(layout, (v) => {
  try {
    localStorage.setItem(VIEW_KEY, v)
  } catch {
    /* ignore */
  }
})

type Filter = 'all' | 'article' | 'podcast' | 'errors' | 'none' | `c:${number}`
const filter = ref<Filter>('all')
const q = ref('')
type Sort = 'title' | 'unread' | 'updated' | 'added'
const sort = ref<Sort>('title')

const now = ref(Date.now())
let tick: ReturnType<typeof setInterval> | null = null
onMounted(() => (tick = setInterval(() => (now.value = Date.now()), 60_000)))
onBeforeUnmount(() => tick && clearInterval(tick))

const errorCount = computed(() => library.subscriptions.filter((s) => s.last_error).length)

const filterChips = computed(() => {
  const subs = library.subscriptions
  const chips: { id: Filter; label: string; count: number; icon?: unknown; color?: string | null }[] = [
    { id: 'all', label: 'All', count: subs.length },
    { id: 'article', label: 'Articles', count: library.articles.length, icon: Rss },
    { id: 'podcast', label: 'Podcasts', count: library.podcasts.length, icon: Podcast },
  ]
  if (errorCount.value) chips.push({ id: 'errors', label: 'Errors', count: errorCount.value, icon: CircleAlert })
  if (library.uncollected.length && library.collections.length) chips.push({ id: 'none', label: 'No collection', count: library.uncollected.length, icon: Inbox })
  for (const c of library.collections) chips.push({ id: `c:${c.id}`, label: c.name, count: c.subscription_ids.length, icon: collectionIcon(c.icon), color: c.color })
  return chips
})

const filtered = computed<Subscription[]>(() => {
  let list = library.subscriptions.slice()
  const f = filter.value
  if (f === 'article' || f === 'podcast') list = list.filter((s) => s.kind === f)
  else if (f === 'errors') list = list.filter((s) => s.last_error)
  else if (f === 'none') list = list.filter((s) => s.collection_ids.length === 0)
  else if (f.startsWith('c:')) {
    const id = Number(f.slice(2))
    list = list.filter((s) => s.collection_ids.includes(id))
  }
  const term = q.value.trim().toLowerCase()
  if (term) {
    list = list.filter((s) =>
      [s.title, s.feed_title, s.url, s.site_url, s.author, s.description].some((x) => x?.toLowerCase().includes(term)),
    )
  }
  const unread = (s: Subscription) => library.unreadForSub(s.id)
  const time = (x: string | null) => (x ? new Date(x).getTime() : 0)
  list.sort((a, b) => {
    switch (sort.value) {
      case 'unread':
        return unread(b) - unread(a) || a.title.localeCompare(b.title)
      case 'updated':
        return time(b.last_success_at) - time(a.last_success_at)
      case 'added':
        return time(b.created_at) - time(a.created_at)
      default:
        return a.title.localeCompare(b.title, undefined, { sensitivity: 'base' })
    }
  })
  return list
})

watch(filter, () => (selected.value = new Set()))
// Drop a collection filter whose collection disappeared.
watch(
  () => library.collections.map((c) => c.id),
  (ids) => {
    if (filter.value.startsWith('c:') && !ids.includes(Number(filter.value.slice(2)))) filter.value = 'all'
  },
)

function colsFor(s: Subscription) {
  return s.collection_ids.map((id) => library.collectionById.get(id)).filter((c) => !!c)
}

// ---------- selection ----------
const selected = ref<Set<ID>>(new Set())
const selectMode = ref(false)
const selecting = computed(() => selectMode.value || selected.value.size > 0)
function toggle(id: ID) {
  const s = new Set(selected.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  selected.value = s
}
const allVisibleSelected = computed(() => filtered.value.length > 0 && filtered.value.every((s) => selected.value.has(s.id)))
function toggleAll() {
  selected.value = allVisibleSelected.value ? new Set() : new Set(filtered.value.map((s) => s.id))
}
function clearSelection() {
  selected.value = new Set()
  selectMode.value = false
}
// prune ids that no longer exist
watch(
  () => library.subscriptions.length,
  () => {
    const ids = new Set(library.subscriptions.map((s) => s.id))
    const next = new Set([...selected.value].filter((id) => ids.has(id)))
    if (next.size !== selected.value.size) selected.value = next
  },
)

// ---------- row actions ----------
const editingId = ref<ID | null>(null)
const refreshingIds = ref<Set<ID>>(new Set())
async function refresh(s: Subscription) {
  refreshingIds.value = new Set([...refreshingIds.value, s.id])
  try {
    const r = await library.refreshSubscription(s.id)
    if (r.last_error) ui.toast(`${r.title}: ${r.last_error}`, 'error')
    else ui.toast(`Refreshed ${r.title}`, 'success')
  } catch (e) {
    ui.toast(errorMessage(e, 'Refresh failed'), 'error')
  } finally {
    const n = new Set(refreshingIds.value)
    n.delete(s.id)
    refreshingIds.value = n
  }
}
async function markRead(s: Subscription) {
  const before = library.unreadForSub(s.id)
  library.bumpUnread(s.id, -before, s.kind === 'podcast')
  try {
    const { updated } = await api.items.markRead({ subscription_id: s.id })
    // keep timeline copies (current list, cached timelines, reader details) in step
    itemsStore.applySubscriptionsReadLocally([s.id])
    itemsStore.invalidate()
    ui.toast(`Marked ${plural(updated, 'item')} as read in ${s.title}`, 'success')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not mark as read'), 'error')
  } finally {
    library.refreshCounts().catch(() => {})
  }
}

const confirmUnsub = ref<Subscription | null>(null)
async function doUnsubscribe() {
  const s = confirmUnsub.value
  if (!s) return
  try {
    await library.removeSubscription(s.id)
    ui.toast(`Unsubscribed from ${s.title}`, 'info')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not unsubscribe'), 'error')
    throw e
  }
}

// ---------- bulk actions ----------
const bulkMode = ref<'add' | 'remove' | null>(null)
const bulkBusy = ref<ID | 'new' | null>(null)
const bulkNewName = ref('')
const confirmBulkUnsub = ref(false)
const selectedSubs = computed(() => [...selected.value].map((id) => library.subById.get(id)).filter((s): s is Subscription => !!s))
const removableCollections = computed(() => {
  const ids = new Set(selectedSubs.value.flatMap((s) => s.collection_ids))
  return library.collections.filter((c) => ids.has(c.id))
})

function patchLocal(ids: ID[], fn: (s: Subscription) => ID[]) {
  for (const id of ids) {
    const s = library.subById.get(id)
    if (s) library.upsertSub({ ...s, collection_ids: fn(s) })
  }
}

async function bulkAdd(collectionId: ID) {
  const ids = selectedSubs.value.map((s) => s.id)
  const name = library.collectionById.get(collectionId)?.name ?? 'collection'
  bulkBusy.value = collectionId
  const snapshot = selectedSubs.value.map((s) => ({ ...s }))
  patchLocal(ids, (s) => [...new Set([...s.collection_ids, collectionId])])
  try {
    await api.collections.addSubscriptions(collectionId, ids)
    await library.refreshCollections()
    ui.toast(`Added ${plural(ids.length, 'feed')} to ${name}`, 'success')
    bulkMode.value = null
    clearSelection()
  } catch (e) {
    snapshot.forEach((s) => library.upsertSub(s))
    ui.toast(errorMessage(e, 'Could not add to collection'), 'error')
  } finally {
    bulkBusy.value = null
  }
}
async function bulkAddNew() {
  const name = bulkNewName.value.trim()
  if (!name) return
  const ids = selectedSubs.value.map((s) => s.id)
  bulkBusy.value = 'new'
  try {
    await library.createCollection({ name, color: randomSwatch(name), icon: guessIcon(name), subscription_ids: ids })
    ui.toast(`Created ${name} with ${plural(ids.length, 'feed')}`, 'success')
    bulkNewName.value = ''
    bulkMode.value = null
    clearSelection()
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not create collection'), 'error')
  } finally {
    bulkBusy.value = null
  }
}
async function bulkRemove(collectionId: ID) {
  const subs = selectedSubs.value.filter((s) => s.collection_ids.includes(collectionId))
  const name = library.collectionById.get(collectionId)?.name ?? 'collection'
  bulkBusy.value = collectionId
  const snapshot = subs.map((s) => ({ ...s }))
  patchLocal(subs.map((s) => s.id), (s) => s.collection_ids.filter((x) => x !== collectionId))
  try {
    await Promise.all(subs.map((s) => api.collections.removeSubscription(collectionId, s.id)))
    await library.refreshCollections()
    ui.toast(`Removed ${plural(subs.length, 'feed')} from ${name}`, 'success')
    bulkMode.value = null
    clearSelection()
  } catch (e) {
    snapshot.forEach((s) => library.upsertSub(s))
    library.refreshCollections().catch(() => {})
    ui.toast(errorMessage(e, 'Could not remove from collection'), 'error')
  } finally {
    bulkBusy.value = null
  }
}
async function bulkUnsubscribe() {
  const subs = selectedSubs.value
  const results = await Promise.allSettled(subs.map((s) => api.subscriptions.remove(s.id)))
  const ok = new Set(subs.filter((_, i) => results[i]!.status === 'fulfilled').map((s) => s.id))
  library.subscriptions = library.subscriptions.filter((s) => !ok.has(s.id))
  await Promise.all([library.refreshCollections(), library.refreshCounts()]).catch(() => {})
  const failed = subs.length - ok.size
  if (ok.size) ui.toast(`Unsubscribed from ${plural(ok.size, 'feed')}`, 'info')
  if (failed) ui.toast(`${plural(failed, 'feed')} could not be removed`, 'error')
  clearSelection()
}

const sortOptions: { value: Sort; label: string }[] = [
  { value: 'title', label: 'Title' },
  { value: 'unread', label: 'Most unread' },
  { value: 'updated', label: 'Recently updated' },
  { value: 'added', label: 'Recently added' },
]
</script>

<template>
  <div class="feeds-tab">
    <!-- toolbar -->
    <div class="toolbar">
      <label class="search">
        <Search :size="17" class="s-ico" />
        <span class="sr-only">Search subscriptions</span>
        <input v-model="q" type="search" placeholder="Search feeds and podcasts" />
        <button v-if="q" type="button" class="s-clear" aria-label="Clear search" @click="q = ''"><X :size="15" /></button>
      </label>
      <div class="tools">
        <label class="sort" title="Sort">
          <ArrowDownWideNarrow :size="16" />
          <span class="sr-only">Sort by</span>
          <select v-model="sort">
            <option v-for="o in sortOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
        </label>
        <button
          type="button"
          class="btn btn-ghost select-btn"
          :class="{ on: selecting }"
          :aria-pressed="selecting"
          @click="selecting ? clearSelection() : (selectMode = true)"
        >
          <ListChecks :size="16" /> <span>{{ selecting ? 'Done' : 'Select' }}</span>
        </button>
        <MSegmented
          v-model="layout"
          size="sm"
          label="Layout"
          :options="[{ value: 'list', label: 'List', icon: List }, { value: 'grid', label: 'Grid', icon: LayoutGrid }]"
          class="layout-seg"
        />
      </div>
    </div>

    <div class="chips" role="tablist" aria-label="Filter subscriptions">
      <button
        v-for="c in filterChips"
        :key="c.id"
        type="button"
        role="tab"
        class="fchip"
        :class="{ on: filter === c.id, danger: c.id === 'errors' }"
        :aria-selected="filter === c.id"
        :style="c.color ? { '--c': c.color } : undefined"
        @click="filter = c.id"
      >
        <component :is="c.icon" v-if="c.icon" :size="14" class="fchip-ico" />
        {{ c.label }}
        <span class="count">{{ c.count }}</span>
      </button>
    </div>

    <!-- select-all row -->
    <div v-if="selecting && filtered.length" class="selbar">
      <button type="button" class="link" @click="toggleAll">{{ allVisibleSelected ? 'Deselect all' : `Select all ${filtered.length}` }}</button>
      <span class="muted">{{ selected.size }} selected</span>
    </div>

    <!-- list -->
    <EmptyState
      v-if="!library.subscriptions.length"
      :icon="Rss"
      title="Your library is empty"
      message="Subscribe to your favourite sites, blogs and podcasts and they’ll all flow into one calm timeline."
    >
      <button class="btn btn-primary" @click="ui.openAddFeed()"><Plus :size="16" /> Add your first feed</button>
    </EmptyState>
    <EmptyState
      v-else-if="!filtered.length"
      :icon="Search"
      title="Nothing matches"
      :message="q ? `No subscriptions match “${q}”.` : 'No subscriptions in this view yet.'"
    >
      <button class="btn" @click="(q = ''), (filter = 'all')">Clear filters</button>
    </EmptyState>
    <TransitionGroup v-else tag="div" name="fl" class="feed-list" :class="`as-${layout}`">
      <FeedItem
        v-for="s in filtered"
        :key="s.id"
        :sub="s"
        :collections="colsFor(s)"
        :unread="library.unreadForSub(s.id)"
        :layout="layout"
        :selected="selected.has(s.id)"
        :selecting="selecting"
        :refreshing="refreshingIds.has(s.id)"
        :now="now"
        @toggle="toggle(s.id)"
        @edit="editingId = s.id"
        @refresh="refresh(s)"
        @mark-read="markRead(s)"
        @unsubscribe="confirmUnsub = s"
      />
    </TransitionGroup>

    <!-- bulk bar -->
    <Transition name="bulk">
      <div v-if="selected.size > 0" class="bulk" role="toolbar" aria-label="Bulk actions">
        <span class="bulk-count"><strong>{{ selected.size }}</strong> selected</span>
        <div class="bulk-actions">
          <button type="button" class="bbtn" title="Add to collection" aria-label="Add to collection" @click="bulkMode = 'add'">
            <FolderPlus :size="16" /><span>Add to collection</span>
          </button>
          <button type="button" class="bbtn" title="Remove from collection" aria-label="Remove from collection" :disabled="!removableCollections.length" @click="bulkMode = 'remove'">
            <FolderMinus :size="16" /><span>Remove</span>
          </button>
          <button type="button" class="bbtn danger" title="Unsubscribe" aria-label="Unsubscribe" @click="confirmBulkUnsub = true">
            <Trash2 :size="16" /><span>Unsubscribe</span>
          </button>
        </div>
        <button type="button" class="icon-btn bulk-x" aria-label="Clear selection" @click="clearSelection"><X :size="18" /></button>
      </div>
    </Transition>

    <!-- bulk collection picker -->
    <BaseModal
      :open="bulkMode !== null"
      :title="bulkMode === 'add' ? `Add ${plural(selected.size, 'feed')} to…` : `Remove ${plural(selected.size, 'feed')} from…`"
      size="sm"
      @close="bulkMode = null"
    >
      <div class="pick-list">
        <button
          v-for="c in bulkMode === 'add' ? library.collections : removableCollections"
          :key="c.id"
          type="button"
          class="pick"
          :style="{ '--c': c.color || 'var(--accent)' }"
          :disabled="bulkBusy !== null"
          @click="bulkMode === 'add' ? bulkAdd(c.id) : bulkRemove(c.id)"
        >
          <span class="pick-ico"><component :is="collectionIcon(c.icon)" :size="16" /></span>
          <span class="pick-name">{{ c.name }}</span>
          <span class="pick-n muted">{{ c.subscription_ids.length }}</span>
          <Spinner v-if="bulkBusy === c.id" :size="14" />
        </button>
        <form v-if="bulkMode === 'add'" class="pick-new" @submit.prevent="bulkAddNew">
          <input v-model="bulkNewName" class="input" placeholder="New collection name" maxlength="60" />
          <button class="btn btn-primary" :disabled="!bulkNewName.trim() || bulkBusy !== null">
            <Spinner v-if="bulkBusy === 'new'" :size="14" /><Plus v-else :size="16" /> Create
          </button>
        </form>
      </div>
    </BaseModal>

    <EditSubscription :open="editingId !== null" :subscription-id="editingId" @close="editingId = null" />

    <ConfirmDialog
      :open="!!confirmUnsub"
      :title="`Unsubscribe from ${confirmUnsub?.title ?? ''}?`"
      message="Its items will disappear from your timeline. You can always subscribe again later."
      confirm-label="Unsubscribe"
      :action="doUnsubscribe"
      @close="confirmUnsub = null"
    />
    <ConfirmDialog
      :open="confirmBulkUnsub"
      :title="`Unsubscribe from ${plural(selected.size, 'feed')}?`"
      message="Their items will disappear from your timeline. This can’t be undone, but you can re-subscribe anytime."
      confirm-label="Unsubscribe all"
      :action="bulkUnsubscribe"
      @close="confirmBulkUnsub = false"
    />
  </div>
</template>

<style scoped>
.feeds-tab { display: flex; flex-direction: column; gap: var(--space-4); }
.toolbar { display: flex; gap: var(--space-3); align-items: center; flex-wrap: wrap; }
.search { position: relative; flex: 1 1 280px; display: flex; align-items: center; }
.s-ico { position: absolute; left: 12px; color: var(--text-3); pointer-events: none; }
.search input {
  width: 100%; min-height: 42px; padding: 0 36px 0 40px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface); font-size: var(--fs-md);
  transition: border-color var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
}
.search input::-webkit-search-cancel-button { display: none; }
.search input:focus { outline: none; border-color: var(--accent); box-shadow: var(--focus-ring); }
.s-clear { position: absolute; right: 6px; width: 30px; height: 30px; border: none; border-radius: 50%; background: var(--surface-2); color: var(--text-2); display: grid; place-items: center; cursor: pointer; }
.tools { display: flex; gap: var(--space-2); align-items: center; }
.sort { position: relative; display: flex; align-items: center; color: var(--text-2); }
.sort svg { position: absolute; left: 10px; pointer-events: none; }
.sort select { appearance: none; min-height: 40px; padding: 0 12px 0 32px; border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--surface); font-size: var(--fs-sm); font-weight: 550; color: var(--text-2); cursor: pointer; }
.sort select:focus { outline: none; box-shadow: var(--focus-ring); }
/* same bordered surface as the sort select beside it */
.select-btn { min-height: 40px; border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--surface); color: var(--text-2); font-size: var(--fs-sm); }
.select-btn:hover { background: var(--surface-hover); color: var(--text); }
.select-btn.on { color: var(--accent); background: var(--accent-soft); border-color: transparent; }

.chips { display: flex; gap: var(--space-2); overflow-x: auto; scrollbar-width: none; margin: 0 calc(var(--space-4) * -1); padding: 2px var(--space-4); mask-image: linear-gradient(90deg, transparent 0, black var(--space-4), black calc(100% - var(--space-5)), transparent); }
.chips::-webkit-scrollbar { display: none; }
.fchip {
  display: inline-flex; align-items: center; gap: 6px; flex: none; height: 34px; padding: 0 6px 0 12px;
  border: 1px solid var(--border); border-radius: 999px; background: var(--surface); color: var(--text-2);
  font-size: var(--fs-sm); font-weight: 550; cursor: pointer; white-space: nowrap;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease);
}
.fchip:hover { border-color: var(--border-strong); color: var(--text); }
.fchip-ico { color: var(--c, currentColor); }
.count { min-width: 22px; height: 22px; padding: 0 6px; border-radius: 999px; display: inline-grid; place-items: center; background: var(--surface-2); font-size: 11px; font-weight: 650; font-variant-numeric: tabular-nums; color: var(--text-3); }
.fchip.on { background: var(--text); color: var(--bg); border-color: transparent; }
.fchip.on .fchip-ico { color: inherit; }
.fchip.on .count { background: color-mix(in oklab, var(--bg) 22%, transparent); color: inherit; }
.fchip.danger:not(.on) .fchip-ico { color: var(--danger); }
.fchip.danger:not(.on) .count { background: color-mix(in oklab, var(--danger) 14%, transparent); color: var(--danger); }

.selbar { display: flex; align-items: center; justify-content: space-between; font-size: var(--fs-sm); padding: 0 var(--space-1); }
.link { border: none; background: none; padding: 0; color: var(--link); font-weight: 600; cursor: pointer; font-size: var(--fs-sm); }

.feed-list.as-list { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: visible; box-shadow: var(--shadow-sm); }
.feed-list.as-list > :first-child { border-top-left-radius: var(--radius-lg); border-top-right-radius: var(--radius-lg); }
.feed-list.as-list > :last-child { border-bottom: none; border-bottom-left-radius: var(--radius-lg); border-bottom-right-radius: var(--radius-lg); }
.feed-list.as-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: var(--space-4); }
.fl-enter-active, .fl-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.fl-enter-from, .fl-leave-to { opacity: 0; transform: translateY(6px); }
.fl-leave-active { position: absolute; visibility: hidden; }

.bulk {
  position: sticky; bottom: calc(var(--app-bottom-offset) + var(--space-3)); z-index: 30; /* clears tab bar + mini player */ align-self: center;
  display: flex; align-items: center; gap: var(--space-3); max-width: 100%;
  padding: 6px 6px 6px var(--space-4); border-radius: 999px;
  background: color-mix(in oklab, var(--text) 92%, transparent); color: var(--bg);
  box-shadow: var(--shadow-lg); backdrop-filter: blur(12px);
}
.bulk-count { font-size: var(--fs-sm); white-space: nowrap; font-variant-numeric: tabular-nums; }
.bulk-actions { display: flex; gap: 2px; }
.bbtn { display: inline-flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 var(--space-3); border: none; border-radius: 999px; background: transparent; color: inherit; font-size: var(--fs-sm); font-weight: 600; cursor: pointer; white-space: nowrap; }
.bbtn:hover:not(:disabled) { background: color-mix(in oklab, var(--bg) 16%, transparent); }
.bbtn:disabled { opacity: 0.4; cursor: default; }
.bbtn.danger { color: color-mix(in oklab, var(--danger) 55%, var(--bg)); }
.bulk-x { color: inherit; border-radius: 999px; }
.bulk-x:hover { background: color-mix(in oklab, var(--bg) 16%, transparent); color: inherit; }
.bulk-enter-active, .bulk-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease-spring); }
.bulk-enter-from, .bulk-leave-to { opacity: 0; transform: translateY(20px) scale(0.96); }

.pick-list { display: flex; flex-direction: column; gap: 4px; padding-top: var(--space-2); }
.pick { display: flex; align-items: center; gap: var(--space-3); min-height: 48px; padding: 0 var(--space-3); border: none; border-radius: var(--radius-md); background: transparent; cursor: pointer; text-align: left; color: var(--text); font-size: var(--fs-md); }
.pick:hover:not(:disabled) { background: var(--surface-hover); }
.pick-ico { width: 32px; height: 32px; border-radius: var(--radius-sm); display: grid; place-items: center; color: var(--c); background: color-mix(in oklab, var(--c) 15%, transparent); flex: none; }
.pick-name { flex: 1; font-weight: 550; }
.pick-n { font-size: var(--fs-sm); font-variant-numeric: tabular-nums; }
.pick-new { display: flex; gap: var(--space-2); margin-top: var(--space-3); padding-top: var(--space-3); border-top: 1px solid var(--border); }

@media (max-width: 640px) {
  .toolbar { gap: var(--space-2); }
  .search { flex-basis: 100%; }
  .tools { width: 100%; }
  .sort { flex: 1; }
  .sort select { width: 100%; }
  .bulk { left: 0; right: 0; padding-left: var(--space-3); gap: var(--space-1); }
  .bbtn span { display: none; }
  .bbtn { width: 44px; justify-content: center; padding: 0; }
  .feed-list.as-grid { grid-template-columns: 1fr 1fr; gap: var(--space-3); }
}
@media (max-width: 340px) {
  .feed-list.as-grid { grid-template-columns: 1fr; }
}
</style>
