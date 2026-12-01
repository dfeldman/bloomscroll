<script setup lang="ts">
// Export unread items as an EPUB ebook.
import { computed, ref, watch } from 'vue'
import { BookDown, Download } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { EbookOptions, ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import MSegmented from '@/components/feeds/ui/MSegmented.vue'
import { plural, triggerDownload } from '@/components/feeds/util'

const library = useLibraryStore()
const ui = useUiStore()

type Scope = 'all' | 'articles' | 'collection' | 'feed'
const scope = ref<Scope>('articles')
const collectionId = ref<ID | null>(null)
const subId = ref<ID | null>(null)
const limit = ref(100)
const markRead = ref(false)
const title = ref('')

watch(
  () => library.collections,
  (cs) => {
    if (collectionId.value == null || !cs.some((c) => c.id === collectionId.value)) collectionId.value = cs[0]?.id ?? null
  },
  { immediate: true },
)
const sortedSubs = computed(() => library.articles.slice().sort((a, b) => a.title.localeCompare(b.title)))
watch(
  sortedSubs,
  (ss) => {
    if (subId.value == null || !ss.some((s) => s.id === subId.value)) subId.value = ss[0]?.id ?? null
  },
  { immediate: true },
)

const unread = computed(() => {
  const c = library.counts
  switch (scope.value) {
    case 'all':
      return c.unread
    case 'articles':
      return Math.max(0, c.unread - c.podcasts_unread)
    case 'collection':
      return collectionId.value != null ? library.unreadForCollection(collectionId.value) : 0
    case 'feed':
      return subId.value != null ? library.unreadForSub(subId.value) : 0
  }
  return 0
})
const willInclude = computed(() => Math.min(unread.value, limit.value))
const scopeName = computed(() => {
  if (scope.value === 'collection') return library.collectionById.get(collectionId.value ?? -1)?.name
  if (scope.value === 'feed') return library.subById.get(subId.value ?? -1)?.title
  return null
})
const defaultTitle = computed(() => {
  const d = new Date().toLocaleDateString(undefined, { month: 'long', day: 'numeric' })
  return `${scopeName.value ?? 'BloomScroll'} — ${d}`
})

const options = computed<EbookOptions>(() => {
  const o: EbookOptions = { limit: limit.value, mark_read: markRead.value || undefined, title: title.value.trim() || defaultTitle.value }
  if (scope.value === 'articles') o.kind = 'article'
  if (scope.value === 'collection' && collectionId.value != null) o.collection_id = collectionId.value
  if (scope.value === 'feed' && subId.value != null) o.subscription_id = subId.value
  return o
})
const disabled = computed(
  () => (scope.value === 'collection' && collectionId.value == null) || (scope.value === 'feed' && subId.value == null),
)

function download() {
  triggerDownload(api.exports.ebookUrl(options.value))
  ui.toast(`Building your ebook — ${plural(willInclude.value, 'article')}`, 'info')
  if (markRead.value) setTimeout(() => library.refreshCounts().catch(() => {}), 5000)
}

const scopeOptions = computed(() => {
  const o: { value: Scope; label: string }[] = [
    { value: 'articles', label: 'Articles' },
    { value: 'all', label: 'Everything' },
  ]
  if (library.collections.length) o.push({ value: 'collection', label: 'Collection' })
  if (library.articles.length) o.push({ value: 'feed', label: 'One feed' })
  return o
})
</script>

<template>
  <article class="xcard ebook">
    <div class="art" aria-hidden="true">
      <div class="book">
        <span class="spine" />
        <span class="cover"><BookDown :size="30" /></span>
        <span class="pages" />
      </div>
    </div>
    <div class="body">
      <span class="eyebrow">Ebook · EPUB</span>
      <h3>Read offline, on any e-reader</h3>
      <p class="muted lead">Bundle your unread articles into a beautiful ebook, one chapter per story with images included — perfect for Kindle, Kobo, Apple Books or a long flight.</p>

      <div class="field">
        <span class="label">What to include</span>
        <MSegmented v-model="scope" :options="scopeOptions" label="Ebook scope" size="sm" />
      </div>
      <label v-if="scope === 'collection'" class="field">
        <span class="label">Collection</span>
        <select v-model.number="collectionId" class="select">
          <option v-for="c in library.collections" :key="c.id" :value="c.id">{{ c.name }} ({{ library.unreadForCollection(c.id) }} unread)</option>
        </select>
      </label>
      <label v-if="scope === 'feed'" class="field">
        <span class="label">Feed</span>
        <select v-model.number="subId" class="select">
          <option v-for="s in sortedSubs" :key="s.id" :value="s.id">{{ s.title }} ({{ library.unreadForSub(s.id) }} unread)</option>
        </select>
      </label>

      <div class="grid2">
        <label class="field">
          <span class="label">Maximum items</span>
          <select v-model.number="limit" class="select">
            <option :value="25">25 items</option>
            <option :value="50">50 items</option>
            <option :value="100">100 items</option>
            <option :value="200">200 items</option>
          </select>
        </label>
        <label class="field">
          <span class="label">Title</span>
          <input v-model="title" class="input" :placeholder="defaultTitle" maxlength="120" />
        </label>
      </div>

      <div class="switch-row">
        <ToggleSwitch v-model="markRead" label="Mark exported items as read" description="Keeps your timeline tidy once they’re on your e-reader." />
      </div>

      <div class="foot">
        <span class="count" :class="{ zero: !unread }">
          <strong>{{ willInclude.toLocaleString() }}</strong>
          <span class="muted"> of {{ plural(unread, 'unread item') }}</span>
        </span>
        <button class="btn btn-primary" :disabled="disabled || !unread" @click="download"><Download :size="16" /> Download EPUB</button>
      </div>
    </div>
  </article>
</template>

<style scoped src="./xcard.css"></style>
<style scoped>
.ebook { --hue: var(--link); }
.book { position: relative; width: 92px; height: 120px; transform: rotate(-6deg); transition: transform var(--dur-slow) var(--ease-spring); }
.xcard:hover .book { transform: rotate(-2deg) translateY(-4px); }
.cover { position: absolute; inset: 0 0 0 10px; border-radius: 4px 12px 12px 4px; display: grid; place-items: center; color: var(--accent-contrast); background: linear-gradient(150deg, var(--hue), color-mix(in oklab, var(--hue) 60%, black)); box-shadow: var(--shadow-md); }
.spine { position: absolute; left: 0; top: 4px; bottom: 4px; width: 14px; border-radius: 4px 0 0 4px; background: color-mix(in oklab, var(--hue) 50%, black); }
.pages { position: absolute; right: -6px; top: 6px; bottom: 6px; width: 8px; border-radius: 0 4px 4px 0; background: repeating-linear-gradient(90deg, var(--surface), var(--surface) 1px, var(--border-strong) 1px, var(--border-strong) 2px); z-index: -1; }
</style>
