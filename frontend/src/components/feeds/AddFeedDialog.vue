<script setup lang="ts">
// Global "Add feed" dialog. Prop-less; mounted once by App.vue, driven by ui.addFeedOpen.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight, Check, CircleAlert, FolderPlus, Link2, Plus, Podcast, RotateCcw, Rss, Search, Sparkles,
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { CollectionSuggestion, DiscoveredFeed, ID, Subscription } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Spinner from '@/components/ui/Spinner.vue'
import CollectionPicker from './CollectionPicker.vue'
import { STARTERS, type Starter } from './starters'
import { guessIcon, randomSwatch } from './icons'
import { errorMessage, formatLabel, hostOf, isApiError, looksLikeUrl, normalizeInputUrl, plural, subRoute } from './util'

type Step = 'input' | 'subscribing' | 'done'

const ui = useUiStore()
const library = useLibraryStore()
const router = useRouter()

const step = ref<Step>('input')
const url = ref('')
const inputEl = ref<HTMLInputElement | null>(null)
const discovering = ref(false)
const discovered = ref<DiscoveredFeed[] | null>(null)
const discoverError = ref<string | null>(null)
const selectedUrl = ref<string | null>(null)
const customTitle = ref('')
const collectionIds = ref<ID[]>([])
const subscribeError = ref<{ message: string; existing?: Subscription } | null>(null)
const result = ref<Subscription | null>(null)
const starterBusy = ref<string | null>(null)

// subscribing progress
const elapsed = ref(0)
let timer: ReturnType<typeof setInterval> | null = null
const subscribingTitle = ref('')

// AI suggestions
const suggestions = ref<CollectionSuggestion[]>([])
const suggestLoading = ref(false)
const addedSuggestions = ref<Set<string>>(new Set())
const suggestBusy = ref<string | null>(null)

let discoverToken = 0

function canon(u: string): string {
  return u.trim().toLowerCase().replace(/^(https?:|feed:)\/\//, '').replace(/^www\./, '').replace(/\/+$/, '')
}
const subscribedUrls = computed(() => {
  const m = new Map<string, Subscription>()
  for (const s of library.subscriptions) m.set(canon(s.url), s)
  return m
})
function existingFor(u: string) {
  return subscribedUrls.value.get(canon(u))
}

const selected = computed(() => discovered.value?.find((f) => f.url === selectedUrl.value) ?? null)
const showStarters = computed(() => !url.value.trim() && !discovered.value && !discovering.value && !discoverError.value)

const progressSteps = ['Contacting the site…', 'Reading the feed…', 'Collecting recent posts…', 'Fetching artwork…', 'Almost there…']
const progressMsg = computed(() => progressSteps[Math.min(progressSteps.length - 1, Math.floor(elapsed.value / 4))])
const progressPct = computed(() => Math.round(92 * (1 - Math.exp(-elapsed.value / 7))))

function reset() {
  step.value = 'input'
  url.value = ''
  discovering.value = false
  discovered.value = null
  discoverError.value = null
  selectedUrl.value = null
  customTitle.value = ''
  collectionIds.value = []
  subscribeError.value = null
  result.value = null
  suggestions.value = []
  suggestLoading.value = false
  addedSuggestions.value = new Set()
  starterBusy.value = null
  stopTimer()
}

async function focusInput() {
  await nextTick()
  setTimeout(() => inputEl.value?.focus(), 60)
}

watch(
  () => ui.addFeedOpen,
  (open) => {
    if (!open) return
    // Keep an in-flight subscription visible if the dialog is reopened mid-way.
    if (step.value === 'subscribing') return
    reset()
    const initial = ui.addFeedInitialUrl
    if (initial) {
      url.value = initial
      discover()
    }
    focusInput()
  },
  { immediate: true },
)

function close() {
  ui.closeAddFeed()
}

function onUrlInput() {
  if (discovered.value || discoverError.value) {
    discovered.value = null
    discoverError.value = null
    subscribeError.value = null
    selectedUrl.value = null
  }
}

function onPaste(e: ClipboardEvent) {
  const text = e.clipboardData?.getData('text')?.trim() ?? ''
  const el = e.target as HTMLInputElement
  const replacingAll = !url.value || (el.selectionStart === 0 && el.selectionEnd === url.value.length)
  if (replacingAll && looksLikeUrl(text)) {
    e.preventDefault()
    url.value = text
    onUrlInput()
    discover()
  }
}

async function discover() {
  const raw = url.value.trim()
  if (!raw) {
    inputEl.value?.focus()
    return
  }
  if (!looksLikeUrl(raw)) {
    discoverError.value = 'That doesn’t look like a web address. Try something like “example.com” or a full feed URL.'
    return
  }
  const target = normalizeInputUrl(raw)
  const token = ++discoverToken
  discovering.value = true
  discoverError.value = null
  subscribeError.value = null
  discovered.value = null
  selectedUrl.value = null
  try {
    const { feeds } = await api.subscriptions.discover(target)
    if (token !== discoverToken) return
    discovered.value = feeds
    const firstNew = feeds.find((f) => !existingFor(f.url)) ?? feeds[0]
    selectedUrl.value = firstNew?.url ?? null
    if (!feeds.length) discoverError.value = 'We couldn’t find a feed on that page. You can still try subscribing to the address directly.'
  } catch (e) {
    if (token !== discoverToken) return
    discovered.value = []
    discoverError.value = isApiError(e, 'fetch_failed')
      ? 'We couldn’t load that address. Check the URL, or try subscribing to it directly.'
      : errorMessage(e, 'Feed discovery failed')
  } finally {
    if (token === discoverToken) discovering.value = false
  }
}

function startTimer() {
  elapsed.value = 0
  stopTimer()
  timer = setInterval(() => (elapsed.value += 0.5), 500)
}
function stopTimer() {
  if (timer) clearInterval(timer)
  timer = null
}
onBeforeUnmount(stopTimer)

async function subscribe(target: string, opts: { title?: string; collection_ids?: ID[]; displayTitle?: string } = {}) {
  subscribeError.value = null
  subscribingTitle.value = opts.displayTitle || hostOf(target)
  step.value = 'subscribing'
  startTimer()
  try {
    const s = await library.addSubscription(target, { title: opts.title || undefined, collection_ids: opts.collection_ids?.length ? opts.collection_ids : undefined })
    result.value = s
    step.value = 'done'
    ui.toast(`Subscribed to ${s.title}`, 'success', { label: 'View', run: () => router.push(subRoute(s)) })
    loadSuggestions(s)
    return s
  } catch (e) {
    step.value = 'input'
    if (isApiError(e, 'conflict')) {
      subscribeError.value = { message: 'You’re already subscribed to this feed.', existing: existingFor(target) }
    } else if (isApiError(e, 'fetch_failed')) {
      subscribeError.value = { message: errorMessage(e, 'We couldn’t fetch a readable feed from that address.') }
    } else {
      subscribeError.value = { message: errorMessage(e, 'Subscribing failed') }
    }
    if (!ui.addFeedOpen) ui.toast(subscribeError.value.message, 'error')
    return null
  } finally {
    stopTimer()
  }
}

function subscribeSelected() {
  const f = selected.value
  const target = f?.url ?? normalizeInputUrl(url.value)
  subscribe(target, {
    title: customTitle.value.trim() || undefined,
    collection_ids: collectionIds.value,
    displayTitle: customTitle.value.trim() || f?.title || hostOf(target),
  })
}

async function addStarter(s: Starter) {
  if (existingFor(s.url) || starterBusy.value) return
  starterBusy.value = s.url
  try {
    await subscribe(s.url, { displayTitle: s.title })
  } finally {
    starterBusy.value = null
  }
}

async function loadSuggestions(s: Subscription) {
  suggestions.value = []
  const showTimer = setTimeout(() => (suggestLoading.value = true), 350)
  try {
    const res = await api.subscriptions.suggestCollections(s.id)
    if (result.value?.id !== s.id) return
    suggestions.value = res.suggestions
      .filter((x) => x.collection_id == null || !s.collection_ids.includes(x.collection_id))
      .slice(0, 6)
  } catch {
    /* AI disabled or failed: suggestions are optional, stay silent */
  } finally {
    clearTimeout(showTimer)
    suggestLoading.value = false
  }
}

function suggestionKey(x: CollectionSuggestion) {
  return x.collection_id != null ? `id:${x.collection_id}` : `new:${x.name}`
}

async function applySuggestion(x: CollectionSuggestion) {
  const s = result.value && library.subById.get(result.value.id)
  if (!s) return
  const key = suggestionKey(x)
  suggestBusy.value = key
  try {
    if (x.collection_id != null) {
      await library.updateSubscription(s.id, { collection_ids: [...new Set([...s.collection_ids, x.collection_id])] })
      ui.toast(`Added to ${library.collectionById.get(x.collection_id)?.name ?? x.name}`, 'success')
    } else {
      const existing = library.collections.find((c) => c.name.toLowerCase() === x.name.toLowerCase())
      if (existing) await library.updateSubscription(s.id, { collection_ids: [...new Set([...s.collection_ids, existing.id])] })
      else await library.createCollection({ name: x.name, color: randomSwatch(x.name), icon: guessIcon(x.name), subscription_ids: [s.id] })
      ui.toast(`Added to ${x.name}`, 'success')
    }
    addedSuggestions.value = new Set([...addedSuggestions.value, key])
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not add to collection'), 'error')
  } finally {
    suggestBusy.value = null
  }
}

function viewResult() {
  if (!result.value) return
  const to = subRoute(result.value)
  close()
  router.push(to)
}
function openExisting(s: Subscription) {
  close()
  router.push(subRoute(s))
}
function addAnother() {
  reset()
  focusInput()
}

const resultCount = computed(() => {
  const s = result.value && library.subById.get(result.value.id)
  if (!s) return ''
  return plural(s.total_count, s.kind === 'podcast' ? 'episode' : 'article')
})
const modalTitle = computed(() => (step.value === 'done' ? 'Subscribed' : 'Add a feed'))
</script>

<template>
  <BaseModal :open="ui.addFeedOpen" :title="modalTitle" size="md" @close="close">
    <!-- ───────── subscribing ───────── -->
    <div v-if="step === 'subscribing'" class="progress" aria-live="polite">
      <div class="orb">
        <span class="ring r1" /><span class="ring r2" /><span class="ring r3" />
        <span class="orb-core"><Rss :size="30" /></span>
      </div>
      <h3 class="p-title">Subscribing to <em>{{ subscribingTitle }}</em></h3>
      <p class="p-msg">{{ progressMsg }}</p>
      <div class="bar"><span :style="{ width: progressPct + '%' }" /></div>
      <p class="p-hint muted">The first fetch can take up to 20 seconds for large feeds.</p>
    </div>

    <!-- ───────── done ───────── -->
    <div v-else-if="step === 'done' && result" class="done">
      <div class="done-hero" :style="{ '--tint': result.image_color || 'var(--accent)' }">
        <div class="done-art">
          <FeedArt :src="result.image_url" :title="result.title" :color="result.image_color" :size="96" rounded="lg" />
          <span class="done-check"><Check :size="16" :stroke-width="3" /></span>
        </div>
        <h3 class="done-title">{{ result.title }}</h3>
        <p class="done-meta">
          <component :is="result.kind === 'podcast' ? Podcast : Rss" :size="14" />
          {{ result.kind === 'podcast' ? 'Podcast' : 'Feed' }} · {{ resultCount }} ready to {{ result.kind === 'podcast' ? 'play' : 'read' }}
        </p>
      </div>

      <section v-if="suggestLoading || suggestions.length" class="suggest">
        <div class="suggest-head">
          <Sparkles :size="15" />
          <span>Suggested collections</span>
          <Spinner v-if="suggestLoading" :size="13" />
        </div>
        <div v-if="suggestions.length" class="suggest-list">
          <button
            v-for="x in suggestions"
            :key="suggestionKey(x)"
            type="button"
            class="sg"
            :class="{ added: addedSuggestions.has(suggestionKey(x)) }"
            :disabled="addedSuggestions.has(suggestionKey(x)) || suggestBusy === suggestionKey(x)"
            @click="applySuggestion(x)"
          >
            <Spinner v-if="suggestBusy === suggestionKey(x)" :size="12" />
            <Check v-else-if="addedSuggestions.has(suggestionKey(x))" :size="14" />
            <FolderPlus v-else-if="x.collection_id == null" :size="14" />
            <Plus v-else :size="14" />
            {{ x.collection_id != null ? (library.collectionById.get(x.collection_id)?.name ?? x.name) : x.name }}
            <span v-if="x.collection_id == null && !addedSuggestions.has(suggestionKey(x))" class="sg-new">new</span>
          </button>
        </div>
        <p v-else class="muted small">Looking for collections that fit…</p>
      </section>
    </div>

    <!-- ───────── input / results ───────── -->
    <div v-else class="add">
      <form class="url-row" novalidate @submit.prevent="discover">
        <label class="url-field" :class="{ busy: discovering }">
          <Link2 :size="18" class="url-ico" />
          <span class="sr-only">Website or feed address</span>
          <input
            ref="inputEl"
            v-model="url"
            type="url"
            inputmode="url"
            autocomplete="off"
            autocapitalize="off"
            spellcheck="false"
            placeholder="Paste a website or feed URL"
            @input="onUrlInput"
            @paste="onPaste"
          />
        </label>
        <button type="submit" class="btn btn-primary find-btn" :disabled="discovering || !url.trim()">
          <Spinner v-if="discovering" :size="14" />
          <Search v-else :size="16" />
          Find feeds
        </button>
      </form>
      <p v-if="showStarters" class="hint muted">Works with blogs, news sites, newsletters, YouTube channels and podcast feeds.</p>

      <!-- error banners -->
      <div v-if="subscribeError" class="banner error" role="alert">
        <CircleAlert :size="18" />
        <div class="banner-body">
          <strong>{{ subscribeError.message }}</strong>
          <button v-if="subscribeError.existing" type="button" class="link-btn" @click="openExisting(subscribeError.existing!)">
            Open {{ subscribeError.existing.title }} <ArrowRight :size="14" />
          </button>
        </div>
      </div>
      <div v-else-if="discoverError" class="banner warn" role="alert">
        <CircleAlert :size="18" />
        <div class="banner-body">
          <span>{{ discoverError }}</span>
          <button v-if="url.trim() && looksLikeUrl(url)" type="button" class="link-btn" @click="subscribeSelected">
            Subscribe to {{ hostOf(normalizeInputUrl(url)) }} anyway <ArrowRight :size="14" />
          </button>
        </div>
      </div>

      <!-- discovering skeleton -->
      <div v-if="discovering" class="results" aria-busy="true">
        <div v-for="n in 2" :key="n" class="feed-card skel">
          <span class="sk sk-ico" />
          <span class="sk-lines"><span class="sk sk-l1" /><span class="sk sk-l2" /></span>
        </div>
      </div>

      <!-- discovered feeds -->
      <template v-else-if="discovered && discovered.length">
        <div class="eyebrow section-label">{{ discovered.length === 1 ? 'Found a feed' : `Found ${discovered.length} feeds` }}</div>
        <div class="results" role="radiogroup" aria-label="Discovered feeds">
          <button
            v-for="f in discovered"
            :key="f.url"
            type="button"
            role="radio"
            class="feed-card"
            :class="{ on: selectedUrl === f.url, owned: !!existingFor(f.url) }"
            :aria-checked="selectedUrl === f.url"
            @click="existingFor(f.url) ? openExisting(existingFor(f.url)!) : (selectedUrl = f.url)"
          >
            <span class="kind-ico" :class="f.kind">
              <component :is="f.kind === 'podcast' ? Podcast : Rss" :size="20" />
            </span>
            <span class="fc-body">
              <span class="fc-title">{{ f.title || hostOf(f.url) }}</span>
              <span class="fc-url">{{ f.url.replace(/^https?:\/\//, '') }}</span>
            </span>
            <span class="fc-badges">
              <span v-if="existingFor(f.url)" class="badge owned-badge">Subscribed</span>
              <template v-else>
                <span class="badge kind-badge">{{ f.kind === 'podcast' ? 'Podcast' : 'Articles' }}</span>
                <span v-if="formatLabel(f.format)" class="badge">{{ formatLabel(f.format) }}</span>
              </template>
            </span>
            <span class="radio" aria-hidden="true"><Check v-if="selectedUrl === f.url" :size="13" :stroke-width="3" /></span>
          </button>
        </div>

        <div v-if="selected && !existingFor(selected.url)" class="options">
          <label class="field">
            <span class="field-label">Title <span class="muted">(optional)</span></span>
            <input v-model="customTitle" class="input" :placeholder="selected.title || hostOf(selected.url)" maxlength="200" />
          </label>
          <div class="field">
            <span class="field-label">Collections</span>
            <CollectionPicker v-model="collectionIds" />
          </div>
        </div>
      </template>

      <!-- starters -->
      <section v-if="showStarters" class="starters">
        <div class="eyebrow section-label"><Sparkles :size="13" /> Popular starters</div>
        <div class="starter-grid">
          <button
            v-for="s in STARTERS"
            :key="s.url"
            type="button"
            class="starter"
            :class="{ added: !!existingFor(s.url) }"
            :disabled="!!starterBusy"
            :title="existingFor(s.url) ? 'Already in your library' : `Subscribe to ${s.title}`"
            @click="existingFor(s.url) ? openExisting(existingFor(s.url)!) : addStarter(s)"
          >
            <FeedArt :title="s.title" :color="s.color" :size="40" :rounded="s.kind === 'podcast' ? 'md' : 'full'" />
            <span class="st-body">
              <span class="st-title">{{ s.title }}</span>
              <span class="st-blurb">
                <Podcast v-if="s.kind === 'podcast'" class="st-pod" :size="11" />
                <span class="st-blurb-text">{{ s.blurb }}</span>
              </span>
            </span>
            <span class="st-add">
              <Spinner v-if="starterBusy === s.url" :size="14" />
              <Check v-else-if="existingFor(s.url)" :size="16" />
              <Plus v-else :size="16" />
            </span>
          </button>
        </div>
      </section>
    </div>

    <template #footer>
      <template v-if="step === 'done'">
        <button class="btn btn-ghost" @click="addAnother"><RotateCcw :size="15" /> Add another</button>
        <button class="btn btn-primary" @click="viewResult">Open {{ result?.kind === 'podcast' ? 'podcast' : 'feed' }} <ArrowRight :size="16" /></button>
      </template>
      <template v-else-if="step === 'subscribing'">
        <button class="btn btn-ghost" @click="close">Continue in background</button>
      </template>
      <template v-else>
        <button class="btn btn-ghost" @click="close">Cancel</button>
        <button
          v-if="discovered && discovered.length"
          class="btn btn-primary"
          :disabled="!selected || !!existingFor(selected.url)"
          @click="subscribeSelected"
        >
          <Plus :size="16" /> Subscribe
        </button>
      </template>
    </template>
  </BaseModal>
</template>

<style scoped>
.add { display: flex; flex-direction: column; gap: var(--space-4); padding-top: var(--space-2); }
.url-row { display: flex; gap: var(--space-2); }
.url-field {
  position: relative; flex: 1; min-width: 0; display: flex; align-items: center;
  border: 1px solid var(--border-strong); border-radius: var(--radius-lg); background: var(--surface-2);
  transition: border-color var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.url-field:focus-within { border-color: var(--accent); box-shadow: var(--focus-ring); background: var(--surface); }
.url-ico { position: absolute; left: 14px; color: var(--text-3); pointer-events: none; }
.url-field input {
  width: 100%; min-height: 50px; padding: 0 var(--space-3) 0 44px; border: none; background: transparent;
  font-size: var(--fs-lg); outline: none; border-radius: var(--radius-lg);
}
.url-field input:focus-visible { box-shadow: none; }
.url-field.busy::after {
  content: ''; position: absolute; left: 12px; right: 12px; bottom: -1px; height: 2px; border-radius: 2px;
  background: linear-gradient(90deg, transparent, var(--accent), transparent); background-size: 50% 100%; background-repeat: no-repeat;
  animation: sweep 1.1s var(--ease) infinite;
}
@keyframes sweep { from { background-position: -50% 0; } to { background-position: 150% 0; } }
.find-btn { min-height: 52px; border-radius: var(--radius-lg); padding: 0 var(--space-5); }
.hint { margin: calc(var(--space-2) * -1) 0 0; font-size: var(--fs-sm); }

.section-label { display: flex; align-items: center; gap: 6px; margin-bottom: calc(var(--space-2) * -1); }

.banner { display: flex; gap: var(--space-3); padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg); font-size: var(--fs-sm); line-height: 1.45; }
.banner > svg { flex: none; margin-top: 1px; }
.banner.error { background: color-mix(in oklab, var(--danger) 10%, transparent); color: color-mix(in oklab, var(--danger) 70%, var(--text)); }
.banner.error > svg { color: var(--danger); }
.banner.warn { background: color-mix(in oklab, var(--warning) 12%, transparent); color: var(--text-2); }
.banner.warn > svg { color: var(--warning); }
.banner-body { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; }
.link-btn { display: inline-flex; align-items: center; gap: 4px; padding: 0; border: none; background: none; color: var(--link); font-weight: 600; cursor: pointer; font-size: var(--fs-sm); text-align: left; }
.link-btn:hover { text-decoration: underline; }

.results { display: flex; flex-direction: column; gap: var(--space-2); }
.feed-card {
  display: flex; align-items: center; gap: var(--space-3); width: 100%; padding: var(--space-3); text-align: left;
  border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--surface); cursor: pointer;
  transition: border-color var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.feed-card:hover { border-color: var(--border-strong); background: var(--surface-2); }
.feed-card.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent), var(--shadow-sm); background: var(--accent-softer); }
.feed-card.owned { opacity: 0.75; }
.kind-ico { display: grid; place-items: center; width: 44px; height: 44px; flex: none; border-radius: var(--radius-md); background: var(--accent-soft); color: var(--accent); }
.kind-ico.podcast { background: color-mix(in oklab, var(--link) 14%, transparent); color: var(--link); }
.fc-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.fc-title { font-weight: 600; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fc-url { font-family: var(--font-mono); font-size: var(--fs-xs); color: var(--text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fc-badges { display: flex; gap: 4px; flex: none; }
.badge { height: 20px; padding: 0 7px; border-radius: 6px; display: inline-flex; align-items: center; font-size: 11px; font-weight: 650; letter-spacing: 0.02em; color: var(--text-2); background: var(--surface-2); border: 1px solid var(--border); }
.owned-badge { color: var(--success); background: color-mix(in oklab, var(--success) 12%, transparent); border-color: transparent; }
.radio { width: 22px; height: 22px; flex: none; display: grid; place-items: center; border-radius: 50%; border: 1.5px solid var(--border-strong); color: var(--accent-contrast); transition: background var(--dur-fast) var(--ease); }
.on .radio { background: var(--accent); border-color: var(--accent); }
.owned .radio { visibility: hidden; }
@media (max-width: 520px) { .kind-badge { display: none; } }

.skel { cursor: default; }
.sk { display: block; border-radius: 6px; background: var(--skeleton); animation: shimmer 1.3s ease-in-out infinite; }
.sk-ico { width: 44px; height: 44px; border-radius: var(--radius-md); }
.sk-lines { flex: 1; display: flex; flex-direction: column; gap: 8px; }
.sk-l1 { height: 12px; width: 50%; }
.sk-l2 { height: 10px; width: 75%; }
@keyframes shimmer { 50% { opacity: 0.45; } }

.options { display: flex; flex-direction: column; gap: var(--space-4); padding-top: var(--space-2); border-top: 1px dashed var(--border); }
.field { display: flex; flex-direction: column; gap: var(--space-2); }
.field-label { font-size: var(--fs-sm); font-weight: 600; color: var(--text-2); }

.starters { display: flex; flex-direction: column; gap: var(--space-3); margin-top: var(--space-1); }
.starter-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: var(--space-2); }
.starter {
  display: flex; align-items: center; gap: var(--space-3); padding: var(--space-2) var(--space-2) var(--space-2) var(--space-2);
  border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--surface); cursor: pointer; text-align: left;
  transition: border-color var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease), box-shadow var(--dur-fast) var(--ease);
}
.starter:hover:not(:disabled) { border-color: var(--border-strong); box-shadow: var(--shadow-sm); transform: translateY(-1px); }
.starter:disabled { cursor: default; }
.st-body { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.st-title { font-weight: 600; font-size: var(--fs-sm); color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.st-blurb { display: flex; align-items: center; gap: 4px; min-width: 0; font-size: var(--fs-xs); color: var(--text-3); }
.st-pod { flex: none; }
.st-blurb-text { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.st-add { display: grid; place-items: center; width: 32px; height: 32px; flex: none; border-radius: 50%; background: var(--surface-2); color: var(--text-2); transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease); }
.starter:hover:not(.added) .st-add { background: var(--accent); color: var(--accent-contrast); }
.starter.added .st-add { background: color-mix(in oklab, var(--success) 14%, transparent); color: var(--success); }

/* progress */
.progress { display: flex; flex-direction: column; align-items: center; text-align: center; padding: var(--space-6) var(--space-2) var(--space-4); }
.orb { position: relative; width: 120px; height: 120px; display: grid; place-items: center; margin-bottom: var(--space-5); }
.orb-core { position: relative; z-index: 1; width: 72px; height: 72px; border-radius: 50%; display: grid; place-items: center; background: var(--accent); color: var(--accent-contrast); box-shadow: 0 10px 30px color-mix(in oklab, var(--accent) 40%, transparent); }
.ring { position: absolute; inset: 24px; border-radius: 50%; border: 2px solid var(--accent); opacity: 0; animation: ripple 2.4s var(--ease) infinite; }
.r2 { animation-delay: 0.8s; }
.r3 { animation-delay: 1.6s; }
@keyframes ripple { 0% { transform: scale(0.9); opacity: 0.55; } 100% { transform: scale(1.9); opacity: 0; } }
.p-title { margin: 0; font-family: var(--font-reading); font-weight: 600; font-size: var(--fs-xl); line-height: 1.25; }
.p-title em { font-style: italic; color: var(--accent); }
.p-msg { margin: var(--space-2) 0 var(--space-4); color: var(--text-2); min-height: 1.5em; }
.bar { width: min(280px, 80%); height: 6px; border-radius: 999px; background: var(--surface-2); overflow: hidden; border: 1px solid var(--border); }
.bar span { display: block; height: 100%; background: var(--accent); border-radius: 999px; transition: width 500ms linear; }
.p-hint { margin-top: var(--space-4); font-size: var(--fs-xs); }

/* done */
.done { display: flex; flex-direction: column; gap: var(--space-4); }
.done-hero {
  display: flex; flex-direction: column; align-items: center; text-align: center; padding: var(--space-6) var(--space-4) var(--space-5);
  border-radius: var(--radius-xl);
  background: radial-gradient(120% 90% at 50% 0%, color-mix(in oklab, var(--tint) 24%, transparent), transparent 70%), var(--surface-2);
}
.done-art { position: relative; animation: pop var(--dur-slow) var(--ease-spring); }
.done-art :deep(.feed-art) { box-shadow: 0 14px 40px color-mix(in oklab, var(--tint) 40%, transparent); }
.done-check { position: absolute; right: -8px; bottom: -8px; width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; background: var(--success); color: var(--accent-contrast); border: 3px solid var(--surface); }
@keyframes pop { from { transform: scale(0.7); opacity: 0; } }
.done-title { margin: var(--space-4) 0 4px; font-family: var(--font-reading); font-size: var(--fs-xl); font-weight: 600; line-height: 1.2; }
.done-meta { margin: 0; display: inline-flex; align-items: center; gap: 6px; color: var(--text-2); font-size: var(--fs-sm); }

.suggest { display: flex; flex-direction: column; gap: var(--space-3); padding: var(--space-4); border: 1px solid var(--border); border-radius: var(--radius-lg); }
.suggest-head { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: var(--fs-sm); }
.suggest-head svg { color: var(--accent); }
.suggest-list { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.sg { display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 12px; border-radius: 999px; border: 1px dashed var(--border-strong); background: var(--surface); color: var(--text); font-size: var(--fs-sm); font-weight: 550; cursor: pointer; }
.sg:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); border-style: solid; }
.sg.added { border-style: solid; border-color: transparent; background: color-mix(in oklab, var(--success) 12%, transparent); color: var(--success); cursor: default; }
.sg-new { font-size: 10px; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 700; color: var(--accent); }
.small { font-size: var(--fs-sm); margin: 0; }

@media (max-width: 520px) {
  .url-row { flex-direction: column; }
  .find-btn { width: 100%; min-height: 46px; }
  .starter-grid { grid-template-columns: 1fr 1fr; }
  .starter { flex-direction: column; align-items: flex-start; gap: var(--space-2); position: relative; padding: var(--space-3); }
  .st-add { position: absolute; top: 8px; right: 8px; width: 28px; height: 28px; }
  .st-body { width: 100%; }
}
</style>
