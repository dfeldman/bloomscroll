<script setup lang="ts">
// Manage → Collections: reorderable cards, create/edit, delete, AI organize.
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronDown, ChevronUp, FolderPlus, GripVertical, Inbox, Layers, Pencil, Plus, Sparkles, Trash2 } from 'lucide-vue-next'
import type { Collection, ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import EmptyState from '@/components/ui/EmptyState.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import CollectionEditor from './CollectionEditor.vue'
import OrganizeReview from './OrganizeReview.vue'
import ConfirmDialog from './ui/ConfirmDialog.vue'
import ActionMenu from './ui/ActionMenu.vue'
import { collectionIcon } from './icons'
import { errorMessage, plural } from './util'

const library = useLibraryStore()
const ui = useUiStore()
const router = useRouter()

const editorOpen = ref(false)
const editing = ref<Collection | null>(null)
const organizeOpen = ref(false)
const confirmDelete = ref<Collection | null>(null)

function openCreate() {
  editing.value = null
  editorOpen.value = true
}
function openEdit(c: Collection) {
  editing.value = c
  editorOpen.value = true
}

async function doDelete() {
  const c = confirmDelete.value
  if (!c) return
  try {
    await library.removeCollection(c.id)
    ui.toast(`Deleted ${c.name}`, 'info')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not delete collection'), 'error')
    throw e
  }
}

// ---------- reorder ----------
const dragId = ref<ID | null>(null)
const overId = ref<ID | null>(null)
const overAfter = ref(false)

async function commitOrder(next: Collection[]) {
  const prev = library.collections.slice()
  library.collections = next.map((c, i) => ({ ...c, position: i }))
  try {
    await library.reorderCollections(next.map((c) => c.id))
  } catch (e) {
    library.collections = prev
    ui.toast(errorMessage(e, 'Could not reorder collections'), 'error')
  }
}
function move(id: ID, delta: number) {
  const list = library.collections.slice()
  const i = list.findIndex((c) => c.id === id)
  const j = i + delta
  if (i < 0 || j < 0 || j >= list.length) return
  const [item] = list.splice(i, 1)
  list.splice(j, 0, item!)
  commitOrder(list)
}
function onDragStart(e: DragEvent, c: Collection) {
  dragId.value = c.id
  e.dataTransfer?.setData('text/plain', String(c.id))
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
}
function onDragOver(e: DragEvent, c: Collection) {
  if (dragId.value == null) return
  e.preventDefault()
  const el = e.currentTarget as HTMLElement
  const r = el.getBoundingClientRect()
  // Horizontal-ish grids: compare along the dominant axis of the card.
  overAfter.value = r.width > r.height * 1.6 ? e.clientY > r.top + r.height / 2 : e.clientX > r.left + r.width / 2
  overId.value = c.id
}
function onDrop(e: DragEvent, target: Collection) {
  e.preventDefault()
  const from = dragId.value
  dragId.value = null
  overId.value = null
  if (from == null || from === target.id) return
  const list = library.collections.slice()
  const i = list.findIndex((c) => c.id === from)
  const [item] = list.splice(i, 1)
  let j = list.findIndex((c) => c.id === target.id)
  if (overAfter.value) j++
  list.splice(j, 0, item!)
  commitOrder(list)
}
function onDragEnd() {
  dragId.value = null
  overId.value = null
}

function membersOf(c: Collection) {
  return library.subsInCollection(c.id)
}
const uncollected = computed(() => library.uncollected)
</script>

<template>
  <div class="ctab">
    <div class="head">
      <div class="head-copy">
        <p class="muted">Group feeds any way you like — a feed can live in as many collections as you want. Drag to reorder.</p>
      </div>
      <div class="head-actions">
        <button class="btn ai-btn" :disabled="!library.subscriptions.length" @click="organizeOpen = true">
          <Sparkles :size="16" /> Suggest organization
        </button>
        <button class="btn btn-primary" @click="openCreate"><Plus :size="16" /> New collection</button>
      </div>
    </div>

    <EmptyState
      v-if="!library.collections.length"
      :icon="Layers"
      title="No collections yet"
      message="Collections are like playlists for your reading: “Morning news”, “Deep dives”, “Friends’ blogs”. Feeds can belong to several at once."
    >
      <button class="btn btn-primary" @click="openCreate"><FolderPlus :size="16" /> Create a collection</button>
      <button v-if="library.subscriptions.length" class="btn" @click="organizeOpen = true"><Sparkles :size="16" /> Let AI suggest some</button>
    </EmptyState>

    <TransitionGroup v-else tag="div" name="cg" class="grid">
      <article
        v-for="(c, i) in library.collections"
        :key="c.id"
        class="ccard"
        :class="{
          dragging: dragId === c.id,
          'over-before': overId === c.id && dragId !== c.id && !overAfter,
          'over-after': overId === c.id && dragId !== c.id && overAfter,
        }"
        :style="{ '--c': c.color || 'var(--accent)' }"
        draggable="true"
        @dragstart="onDragStart($event, c)"
        @dragover="onDragOver($event, c)"
        @dragleave="overId === c.id && (overId = null)"
        @drop="onDrop($event, c)"
        @dragend="onDragEnd"
      >
        <div class="cc-top">
          <span class="grip" aria-hidden="true"><GripVertical :size="16" /></span>
          <span class="cc-icon"><component :is="collectionIcon(c.icon)" :size="22" /></span>
          <div class="cc-reorder">
            <button type="button" class="icon-btn mini" :disabled="i === 0" :aria-label="`Move ${c.name} up`" @click="move(c.id, -1)"><ChevronUp :size="16" /></button>
            <button type="button" class="icon-btn mini" :disabled="i === library.collections.length - 1" :aria-label="`Move ${c.name} down`" @click="move(c.id, 1)"><ChevronDown :size="16" /></button>
          </div>
          <ActionMenu
            :label="`Actions for ${c.name}`"
            :title="c.name"
            :items="[
              { label: 'Edit…', icon: Pencil, run: () => openEdit(c) },
              { label: 'Delete…', icon: Trash2, danger: true, run: () => (confirmDelete = c) },
            ]"
          />
        </div>

        <button type="button" class="cc-main" @click="openEdit(c)">
          <h3 class="cc-name">{{ c.name }}</h3>
          <p v-if="c.description" class="cc-desc">{{ c.description }}</p>
        </button>

        <div class="cc-foot">
          <div v-if="membersOf(c).length" class="stack-art">
            <span v-for="s in membersOf(c).slice(0, 5)" :key="s.id" class="sa">
              <FeedArt :src="s.image_url" :title="s.title" :color="s.image_color" :size="28" rounded="full" />
            </span>
            <span v-if="membersOf(c).length > 5" class="sa more">+{{ membersOf(c).length - 5 }}</span>
          </div>
          <span v-else class="muted small">No feeds yet</span>
          <div class="cc-stats">
            <span class="small muted">{{ plural(c.subscription_ids.length, 'feed') }}</span>
            <button
              v-if="library.unreadForCollection(c.id) > 0"
              type="button"
              class="unread"
              :title="`Read ${c.name}`"
              @click="router.push(`/collection/${c.id}`)"
            >
              {{ library.unreadForCollection(c.id).toLocaleString() }} unread
            </button>
          </div>
        </div>
      </article>
    </TransitionGroup>

    <div v-if="library.collections.length && uncollected.length" class="uncollected">
      <Inbox :size="18" />
      <span><strong>{{ plural(uncollected.length, 'feed') }}</strong> {{ uncollected.length === 1 ? 'isn’t' : 'aren’t' }} in any collection yet.</span>
      <button class="btn btn-sm" :disabled="!library.subscriptions.length" @click="organizeOpen = true"><Sparkles :size="14" /> Sort with AI</button>
    </div>

    <CollectionEditor :open="editorOpen" :collection="editing" @close="editorOpen = false" />
    <OrganizeReview v-if="organizeOpen" :open="organizeOpen" @close="organizeOpen = false" />
    <ConfirmDialog
      :open="!!confirmDelete"
      :title="`Delete “${confirmDelete?.name ?? ''}”?`"
      message="The collection is removed but all of its feeds stay in your library."
      confirm-label="Delete collection"
      :action="doDelete"
      @close="confirmDelete = null"
    />
  </div>
</template>

<style scoped>
.ctab { display: flex; flex-direction: column; gap: var(--space-5); }
.head { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); flex-wrap: wrap; }
.head-copy p { margin: 0; max-width: 56ch; font-size: var(--fs-sm); }
.head-actions { display: flex; gap: var(--space-2); flex-wrap: wrap; }
.ai-btn svg { color: var(--accent); }

.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: var(--space-4); position: relative; }
.ccard {
  position: relative; display: flex; flex-direction: column; gap: var(--space-3); padding: var(--space-4);
  border-radius: var(--radius-xl); border: 1px solid color-mix(in oklab, var(--c) 18%, var(--border));
  background:
    radial-gradient(120% 80% at 0% 0%, color-mix(in oklab, var(--c) 18%, transparent), transparent 60%),
    var(--surface);
  box-shadow: var(--shadow-sm);
  transition: box-shadow var(--dur) var(--ease), transform var(--dur) var(--ease), opacity var(--dur) var(--ease);
}
.ccard:hover { box-shadow: var(--shadow-md); }
.ccard.dragging { opacity: 0.4; transform: scale(0.98); }
.ccard.over-before::before, .ccard.over-after::after {
  content: ''; position: absolute; top: 8px; bottom: 8px; width: 3px; border-radius: 3px; background: var(--accent);
}
.ccard.over-before::before { left: calc(var(--space-4) / -2 - 2px); }
.ccard.over-after::after { right: calc(var(--space-4) / -2 - 2px); }
.cc-top { display: flex; align-items: center; gap: var(--space-2); }
.grip { color: var(--text-3); cursor: grab; display: grid; place-items: center; width: 18px; margin-left: -6px; opacity: 0.6; }
.ccard:hover .grip { opacity: 1; }
.cc-icon { width: 48px; height: 48px; border-radius: var(--radius-lg); display: grid; place-items: center; background: var(--c); color: white; box-shadow: 0 8px 20px color-mix(in oklab, var(--c) 35%, transparent); }
.cc-reorder { margin-left: auto; display: flex; opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
.ccard:hover .cc-reorder, .cc-reorder:focus-within { opacity: 1; }
.icon-btn.mini { width: 32px; height: 32px; }
.icon-btn.mini:disabled { opacity: 0.3; cursor: default; }
.cc-main { display: flex; flex-direction: column; gap: 4px; padding: 0; border: none; background: none; text-align: left; cursor: pointer; color: inherit; min-width: 0; }
.cc-name { margin: 0; font-family: var(--font-reading); font-size: var(--fs-xl); font-weight: 600; line-height: 1.2; letter-spacing: -0.01em; overflow-wrap: anywhere; }
.cc-desc { margin: 0; font-size: var(--fs-sm); color: var(--text-2); display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.cc-foot { margin-top: auto; display: flex; align-items: center; justify-content: space-between; gap: var(--space-2); padding-top: var(--space-3); border-top: 1px solid var(--border); }
.stack-art { display: flex; padding-left: 6px; }
.sa { margin-left: -8px; border-radius: 50%; box-shadow: 0 0 0 2px var(--surface); line-height: 0; }
.sa.more { width: 28px; height: 28px; display: grid; place-items: center; background: var(--surface-2); color: var(--text-2); font-size: 10px; font-weight: 700; line-height: 1; }
.cc-stats { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; }
.small { font-size: var(--fs-xs); font-variant-numeric: tabular-nums; }
.unread { border: none; padding: 2px 8px; border-radius: 999px; background: var(--accent-soft); color: var(--accent); font-size: var(--fs-xs); font-weight: 650; cursor: pointer; font-variant-numeric: tabular-nums; }
.unread:hover { background: var(--accent); color: var(--accent-contrast); }

.cg-move { transition: transform var(--dur-slow) var(--ease); }
.cg-enter-active, .cg-leave-active { transition: opacity var(--dur) var(--ease), transform var(--dur) var(--ease); }
.cg-enter-from, .cg-leave-to { opacity: 0; transform: scale(0.96); }
.cg-leave-active { position: absolute; }

.uncollected { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3) var(--space-4); border: 1px dashed var(--border-strong); border-radius: var(--radius-lg); color: var(--text-2); font-size: var(--fs-sm); flex-wrap: wrap; }
.uncollected > svg { color: var(--text-3); }
.uncollected span { flex: 1; min-width: 180px; }

@media (hover: none) {
  .cc-reorder { opacity: 1; }
  .grip { display: none; }
}
@media (max-width: 640px) {
  .grid { grid-template-columns: 1fr; gap: var(--space-3); }
  .head-actions { width: 100%; }
  .head-actions .btn { flex: 1; }
  .ccard.over-before::before, .ccard.over-after::after { display: none; }
}
</style>
