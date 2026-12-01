<script setup lang="ts">
// Create / edit a collection: name, description, colour, icon and membership (many-to-many).
import { computed, nextTick, ref, watch } from 'vue'
import { Check, Pipette, Podcast, Rss, Search } from 'lucide-vue-next'
import type { Collection, ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Spinner from '@/components/ui/Spinner.vue'
import { COLOR_SWATCHES, ICON_NAMES, collectionIcon, guessIcon, randomSwatch } from './icons'
import { errorMessage, hostOf } from './util'

const props = defineProps<{ open: boolean; collection: Collection | null }>()
const emit = defineEmits<{ close: []; saved: [Collection] }>()

const library = useLibraryStore()
const ui = useUiStore()

const name = ref('')
const description = ref('')
const color = ref(COLOR_SWATCHES[0]!)
const icon = ref('folder')
const members = ref<Set<ID>>(new Set())
const iconTouched = ref(false)
const search = ref('')
const saving = ref(false)
// id of the collection just created — so the closing dialog doesn't flash a "duplicate name" error against itself
const savedId = ref<number | null>(null)
const nameEl = ref<HTMLInputElement | null>(null)

watch(
  () => [props.open, props.collection] as const,
  async ([o, c]) => {
    if (!o) return
    savedId.value = null
    name.value = c?.name ?? ''
    description.value = c?.description ?? ''
    color.value = c?.color ?? randomSwatch()
    icon.value = c?.icon ?? 'folder'
    iconTouched.value = !!c
    members.value = new Set(c?.subscription_ids ?? [])
    search.value = ''
    await nextTick()
    if (!c) setTimeout(() => nameEl.value?.focus(), 80)
  },
  { immediate: true },
)
watch(name, (n) => {
  if (!iconTouched.value) icon.value = guessIcon(n)
})
function pickIcon(n: string) {
  icon.value = n
  iconTouched.value = true
}

const isCustomColor = computed(() => !COLOR_SWATCHES.includes(color.value))
const iconNames = computed(() => (ICON_NAMES.includes(icon.value) ? ICON_NAMES : [icon.value, ...ICON_NAMES]))

const subs = computed(() => {
  const term = search.value.trim().toLowerCase()
  const list = library.subscriptions.filter((s) => !term || s.title.toLowerCase().includes(term) || s.url.toLowerCase().includes(term))
  return list.slice().sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: 'base' }))
})
function toggle(id: ID) {
  const s = new Set(members.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  members.value = s
}
const allShownSelected = computed(() => subs.value.length > 0 && subs.value.every((s) => members.value.has(s.id)))
function toggleAllShown() {
  const s = new Set(members.value)
  if (allShownSelected.value) subs.value.forEach((x) => s.delete(x.id))
  else subs.value.forEach((x) => s.add(x.id))
  members.value = s
}

const duplicate = computed(() => {
  const n = name.value.trim().toLowerCase()
  return !!n && library.collections.some((c) => c.id !== props.collection?.id && c.id !== savedId.value && c.name.toLowerCase() === n)
})
const canSave = computed(() => !!name.value.trim() && !duplicate.value && !saving.value)

async function save() {
  if (!canSave.value) return
  saving.value = true
  const body = {
    name: name.value.trim(),
    description: description.value.trim() || null,
    color: color.value,
    icon: icon.value,
    subscription_ids: [...members.value],
  }
  try {
    const c = props.collection ? await library.updateCollection(props.collection.id, body) : await library.createCollection(body)
    savedId.value = c.id
    ui.toast(props.collection ? `Saved ${c.name}` : `Created ${c.name}`, 'success')
    emit('saved', c)
    emit('close')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not save collection'), 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal :open="open" :title="collection ? 'Edit collection' : 'New collection'" size="lg" @close="emit('close')">
    <form class="ce" :style="{ '--c': color }" @submit.prevent="save">
      <!-- live preview -->
      <div class="preview" :style="{ '--c': color }">
        <span class="pv-icon"><component :is="collectionIcon(icon)" :size="28" /></span>
        <div class="pv-body">
          <strong>{{ name.trim() || 'Untitled collection' }}</strong>
          <span>{{ description.trim() || `${members.size} ${members.size === 1 ? 'feed' : 'feeds'}` }}</span>
        </div>
      </div>

      <div class="cols">
        <div class="left">
          <label class="field">
            <span class="field-label">Name</span>
            <input ref="nameEl" v-model="name" class="input" placeholder="e.g. Morning reads" maxlength="60" required />
            <span v-if="duplicate" class="err">You already have a collection with this name.</span>
          </label>
          <label class="field">
            <span class="field-label">Description <span class="muted">(optional)</span></span>
            <input v-model="description" class="input" placeholder="What belongs here?" maxlength="200" />
          </label>

          <div class="field">
            <span class="field-label">Colour</span>
            <div class="swatches" role="radiogroup" aria-label="Colour">
              <button
                v-for="c in COLOR_SWATCHES"
                :key="c"
                type="button"
                role="radio"
                class="sw"
                :aria-checked="color === c"
                :aria-label="c"
                :style="{ '--sw': c }"
                @click="color = c"
              >
                <Check v-if="color === c" :size="14" :stroke-width="3" />
              </button>
              <label class="sw custom" :class="{ on: isCustomColor }" :style="isCustomColor ? { '--sw': color } : undefined" title="Custom colour">
                <Check v-if="isCustomColor" :size="14" :stroke-width="3" />
                <Pipette v-else :size="14" />
                <input v-model="color" type="color" class="sr-only" aria-label="Custom colour" />
              </label>
            </div>
          </div>

          <div class="field">
            <span class="field-label">Icon</span>
            <div class="icons" role="radiogroup" aria-label="Icon">
              <button
                v-for="n in iconNames"
                :key="n"
                type="button"
                role="radio"
                class="ic"
                :class="{ on: icon === n }"
                :aria-checked="icon === n"
                :aria-label="n"
                :title="n"
                @click="pickIcon(n)"
              >
                <component :is="collectionIcon(n)" :size="18" />
              </button>
            </div>
          </div>
        </div>

        <div class="right">
          <div class="mem-head">
            <span class="field-label">Feeds in this collection</span>
            <span class="mem-count">{{ members.size }} selected</span>
          </div>
          <div v-if="library.subscriptions.length" class="mem">
            <div class="mem-tools">
              <label class="mem-search">
                <Search :size="15" />
                <input v-model="search" type="search" placeholder="Filter feeds" aria-label="Filter feeds" />
              </label>
              <button type="button" class="link" @click="toggleAllShown">{{ allShownSelected ? 'None' : 'All' }}</button>
            </div>
            <div class="mem-list scroll-y">
              <button
                v-for="s in subs"
                :key="s.id"
                type="button"
                role="checkbox"
                class="mem-row"
                :aria-checked="members.has(s.id)"
                :class="{ on: members.has(s.id) }"
                @click="toggle(s.id)"
              >
                <span class="cb"><Check v-if="members.has(s.id)" :size="12" :stroke-width="3" /></span>
                <FeedArt :src="s.image_url" :title="s.title" :color="s.image_color" :size="30" rounded="sm" />
                <span class="mr-body">
                  <span class="mr-title">{{ s.title }}</span>
                  <span class="mr-host">{{ hostOf(s.site_url || s.url) }}</span>
                </span>
                <component :is="s.kind === 'podcast' ? Podcast : Rss" :size="14" class="mr-kind" />
              </button>
              <p v-if="!subs.length" class="muted none">No feeds match “{{ search }}”.</p>
            </div>
          </div>
          <p v-else class="muted none">You haven’t subscribed to anything yet — you can add feeds to this collection later.</p>
        </div>
      </div>
      <button type="submit" class="sr-only" tabindex="-1">Save</button>
    </form>

    <template #footer>
      <button class="btn btn-ghost" @click="emit('close')">Cancel</button>
      <button class="btn btn-primary" :disabled="!canSave" @click="save">
        <Spinner v-if="saving" :size="14" /> {{ collection ? 'Save collection' : 'Create collection' }}
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.ce { display: flex; flex-direction: column; gap: var(--space-5); padding-top: var(--space-2); }
.preview {
  display: flex; align-items: center; gap: var(--space-4); padding: var(--space-4) var(--space-5); border-radius: var(--radius-xl);
  background: linear-gradient(120deg, color-mix(in oklab, var(--c) 22%, var(--surface)), color-mix(in oklab, var(--c) 6%, var(--surface)));
  border: 1px solid color-mix(in oklab, var(--c) 25%, var(--border));
  transition: background var(--dur) var(--ease);
}
.pv-icon { width: 56px; height: 56px; flex: none; border-radius: var(--radius-lg); display: grid; place-items: center; background: var(--c); color: white; box-shadow: 0 8px 22px color-mix(in oklab, var(--c) 40%, transparent); transition: background var(--dur) var(--ease); }
.pv-body { min-width: 0; display: flex; flex-direction: column; }
.pv-body strong { font-family: var(--font-reading); font-size: var(--fs-xl); font-weight: 600; line-height: 1.2; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pv-body span { color: var(--text-2); font-size: var(--fs-sm); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: var(--space-5); }
.left, .right { display: flex; flex-direction: column; gap: var(--space-4); min-width: 0; }
.field { display: flex; flex-direction: column; gap: var(--space-2); }
.field-label { font-size: var(--fs-sm); font-weight: 600; color: var(--text-2); }
.err { font-size: var(--fs-xs); color: var(--danger); }

.swatches { display: flex; flex-wrap: wrap; gap: 8px; }
.sw { width: 32px; height: 32px; border-radius: 50%; border: none; padding: 0; cursor: pointer; display: grid; place-items: center; color: white; background: var(--sw); box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.08); transition: transform var(--dur-fast) var(--ease-spring); }
.sw:hover { transform: scale(1.1); }
.sw[aria-checked='true'], .sw.custom.on { box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--sw); }
.sw.custom:not(.on) { background: var(--surface-2); color: var(--text-2); box-shadow: inset 0 0 0 1px var(--border-strong); }

.icons { display: grid; grid-template-columns: repeat(auto-fill, minmax(40px, 1fr)); gap: 4px; max-height: 220px; overflow-y: auto; padding: 4px; margin: -4px; }
.ic { height: 40px; border: 1px solid transparent; border-radius: var(--radius-md); background: transparent; display: grid; place-items: center; color: var(--text-2); cursor: pointer; transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease); }
.ic:hover { background: var(--surface-hover); color: var(--text); }
.ic.on { background: color-mix(in oklab, var(--c, var(--accent)) 16%, transparent); color: var(--text); border-color: color-mix(in oklab, var(--accent) 40%, transparent); }

.mem-head { display: flex; align-items: baseline; justify-content: space-between; }
.mem-count { font-size: var(--fs-xs); color: var(--text-3); font-variant-numeric: tabular-nums; }
.mem { border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; display: flex; flex-direction: column; background: var(--surface-2); }
.mem-tools { display: flex; align-items: center; gap: var(--space-2); padding: var(--space-2); border-bottom: 1px solid var(--border); background: var(--surface); }
.mem-search { flex: 1; display: flex; align-items: center; gap: 6px; padding: 0 var(--space-2); color: var(--text-3); }
.mem-search input { flex: 1; min-width: 0; min-height: 34px; border: none; background: transparent; outline: none; font-size: var(--fs-sm); }
.link { border: none; background: none; color: var(--link); font-weight: 600; cursor: pointer; font-size: var(--fs-sm); padding: 0 var(--space-2); }
.mem-list { max-height: 360px; padding: 4px; }
.mem-row { width: 100%; display: flex; align-items: center; gap: var(--space-3); min-height: 44px; padding: 4px var(--space-2); border: none; border-radius: var(--radius-md); background: transparent; cursor: pointer; text-align: left; color: var(--text); }
.mem-row:hover { background: var(--surface-hover); }
.mem-row.on { background: var(--surface); }
.cb { width: 20px; height: 20px; flex: none; border-radius: 6px; border: 1.5px solid var(--border-strong); display: grid; place-items: center; color: var(--accent-contrast); background: var(--surface); }
.on .cb { background: var(--accent); border-color: var(--accent); }
.mr-body { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.mr-title { font-size: var(--fs-sm); font-weight: 550; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mr-host { font-size: var(--fs-xs); color: var(--text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mr-kind { color: var(--text-3); flex: none; }
.none { font-size: var(--fs-sm); padding: var(--space-3); margin: 0; }

@media (max-width: 720px) {
  .cols { grid-template-columns: 1fr; }
  .mem-list { max-height: 300px; }
}
</style>
