<script setup lang="ts">
// Edit a subscription: title, artwork, collections, fetch interval, retention, feed info, unsubscribe.
import { computed, ref, watch } from 'vue'
import {
  CircleAlert, Copy, ExternalLink, ImagePlus, Podcast, RefreshCw, RotateCcw, Rss, Trash2, Upload,
} from 'lucide-vue-next'
import type { ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Spinner from '@/components/ui/Spinner.vue'
import CollectionPicker from './CollectionPicker.vue'
import ConfirmDialog from './ui/ConfirmDialog.vue'
import {
  INTERVAL_OPTIONS, RETENTION_OPTIONS, absoluteTime, errorMessage, formatLabel, hostOf, relativeTime,
} from './util'

const props = defineProps<{ open: boolean; subscriptionId: ID | null }>()
const emit = defineEmits<{ close: [] }>()

const library = useLibraryStore()
const ui = useUiStore()

const sub = computed(() => (props.subscriptionId != null ? library.subById.get(props.subscriptionId) ?? null : null))

const title = ref('')
const collectionIds = ref<ID[]>([])
const interval = ref<string>('default')
const retention = ref<string>('default')
const saving = ref(false)
const uploading = ref(false)
const resetting = ref(false)
const refreshing = ref(false)
const dragOver = ref(false)
const preview = ref<string | null>(null)
const confirmOpen = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const enc = (v: number | null) => (v == null ? 'default' : String(v))
const dec = (v: string) => (v === 'default' ? null : Number(v))

function loadForm() {
  const s = sub.value
  if (!s) return
  title.value = s.custom_title ?? ''
  collectionIds.value = [...s.collection_ids]
  interval.value = enc(s.fetch_interval_minutes)
  retention.value = enc(s.retention_days)
}
watch(
  () => [props.open, props.subscriptionId] as const,
  ([o]) => {
    if (o) {
      loadForm()
      clearPreview()
    }
  },
  { immediate: true },
)

const dirty = computed(() => {
  const s = sub.value
  if (!s) return false
  const sameCols = s.collection_ids.length === collectionIds.value.length && s.collection_ids.every((c) => collectionIds.value.includes(c))
  return (
    (s.custom_title ?? '') !== title.value.trim() ||
    !sameCols ||
    enc(s.fetch_interval_minutes) !== interval.value ||
    enc(s.retention_days) !== retention.value
  )
})

async function save() {
  const s = sub.value
  if (!s) return
  saving.value = true
  try {
    await library.updateSubscription(s.id, {
      custom_title: title.value.trim() || null,
      collection_ids: collectionIds.value,
      fetch_interval_minutes: dec(interval.value),
      retention_days: dec(retention.value),
    })
    ui.toast('Changes saved', 'success')
    emit('close')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not save changes'), 'error')
  } finally {
    saving.value = false
  }
}

function clearPreview() {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = null
}

const ACCEPT = ['image/png', 'image/jpeg', 'image/webp', 'image/gif']
async function upload(f: File | undefined | null) {
  const s = sub.value
  if (!f || !s) return
  if (!ACCEPT.includes(f.type)) {
    ui.toast('Please choose a PNG, JPG, WebP or GIF image', 'error')
    return
  }
  if (f.size > 10 * 1024 * 1024) {
    ui.toast('Images must be 10 MB or smaller', 'error')
    return
  }
  clearPreview()
  preview.value = URL.createObjectURL(f)
  uploading.value = true
  try {
    await library.uploadArtwork(s.id, f)
    ui.toast('Artwork updated', 'success')
  } catch (e) {
    ui.toast(errorMessage(e, 'Upload failed'), 'error')
  } finally {
    uploading.value = false
    clearPreview()
  }
}
function onFile(e: Event) {
  const input = e.target as HTMLInputElement
  upload(input.files?.[0])
  input.value = ''
}
function onDrop(e: DragEvent) {
  dragOver.value = false
  upload(e.dataTransfer?.files?.[0])
}

async function resetArtwork() {
  const s = sub.value
  if (!s) return
  resetting.value = true
  try {
    await library.removeArtwork(s.id)
    ui.toast('Restored the feed’s artwork', 'success')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not reset artwork'), 'error')
  } finally {
    resetting.value = false
  }
}

async function refreshNow() {
  const s = sub.value
  if (!s) return
  refreshing.value = true
  try {
    const r = await library.refreshSubscription(s.id)
    ui.toast(r.last_error ? `Refresh failed: ${r.last_error}` : 'Feed refreshed', r.last_error ? 'error' : 'success')
  } catch (e) {
    ui.toast(errorMessage(e, 'Refresh failed'), 'error')
  } finally {
    refreshing.value = false
  }
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ui.toast('Copied to clipboard', 'success')
  } catch {
    ui.toast('Could not copy', 'error')
  }
}

async function unsubscribe() {
  const s = sub.value
  if (!s) return
  try {
    await library.removeSubscription(s.id)
    ui.toast(`Unsubscribed from ${s.title}`, 'info')
    emit('close')
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not unsubscribe'), 'error')
    throw e
  }
}

const languageName = computed(() => {
  const l = sub.value?.language
  if (!l) return null
  try {
    return new Intl.DisplayNames([navigator.language || 'en'], { type: 'language' }).of(l) ?? l
  } catch {
    return l
  }
})
</script>

<template>
  <BaseModal :open="open && !!sub" :title="sub ? 'Edit subscription' : undefined" size="lg" @close="emit('close')">
    <div v-if="sub" class="edit" :style="{ '--tint': sub.image_color || 'var(--accent)' }">
      <!-- Hero / artwork -->
      <section class="hero">
        <div
          class="art-drop"
          :class="{ over: dragOver, busy: uploading }"
          role="button"
          tabindex="0"
          aria-label="Upload custom artwork"
          @click="fileInput?.click()"
          @keydown.enter.prevent="fileInput?.click()"
          @keydown.space.prevent="fileInput?.click()"
          @dragenter.prevent="dragOver = true"
          @dragover.prevent="dragOver = true"
          @dragleave.prevent="dragOver = false"
          @drop.prevent="onDrop"
        >
          <img v-if="preview" :src="preview" alt="" class="art-preview" />
          <FeedArt v-else :src="sub.image_url" :title="sub.title" :color="sub.image_color" :size="148" rounded="lg" />
          <span class="art-overlay">
            <Spinner v-if="uploading" :size="22" />
            <template v-else>
              <ImagePlus :size="22" />
              <span>{{ dragOver ? 'Drop image' : 'Change' }}</span>
            </template>
          </span>
          <input ref="fileInput" type="file" accept="image/png,image/jpeg,image/webp,image/gif" class="sr-only" @change="onFile" />
        </div>
        <div class="hero-body">
          <span class="kind-pill">
            <component :is="sub.kind === 'podcast' ? Podcast : Rss" :size="13" />
            {{ sub.kind === 'podcast' ? 'Podcast' : 'Article feed' }}
            <template v-if="formatLabel(sub.format)"> · {{ formatLabel(sub.format) }}</template>
          </span>
          <h3 class="hero-title">{{ title.trim() || sub.feed_title || sub.title }}</h3>
          <p v-if="sub.description" class="hero-desc">{{ sub.description }}</p>
          <div class="art-actions">
            <button class="btn btn-sm" type="button" :disabled="uploading" @click="fileInput?.click()">
              <Upload :size="14" /> Upload artwork
            </button>
            <button v-if="sub.has_custom_image" class="btn btn-sm btn-ghost" type="button" :disabled="resetting" @click="resetArtwork">
              <Spinner v-if="resetting" :size="12" /><RotateCcw v-else :size="14" /> Use feed artwork
            </button>
          </div>
          <p class="muted tiny">Drag an image onto the artwork · PNG, JPG, WebP or GIF up to 10 MB</p>
        </div>
      </section>

      <div v-if="sub.last_error" class="err-banner" role="alert">
        <CircleAlert :size="18" />
        <div>
          <strong>This feed is having trouble</strong>
          <p>{{ sub.last_error }}</p>
          <span class="muted tiny">{{ sub.error_count }} failed {{ sub.error_count === 1 ? 'attempt' : 'attempts' }} · last success {{ relativeTime(sub.last_success_at) }}</span>
        </div>
        <button class="btn btn-sm" :disabled="refreshing" @click="refreshNow">
          <Spinner v-if="refreshing" :size="12" /><RefreshCw v-else :size="14" /> Retry
        </button>
      </div>

      <!-- Form -->
      <section class="group">
        <label class="field">
          <span class="field-label">Display title</span>
          <input v-model="title" class="input" :placeholder="sub.feed_title || hostOf(sub.url)" maxlength="200" />
          <span class="muted tiny">Leave empty to use the feed’s own title.</span>
        </label>
        <div class="field">
          <span class="field-label">Collections</span>
          <CollectionPicker v-model="collectionIds" />
        </div>
        <div class="two">
          <label class="field">
            <span class="field-label">Check for updates</span>
            <select v-model="interval" class="select">
              <option v-for="o in INTERVAL_OPTIONS" :key="o.label" :value="enc(o.value)">{{ o.label }}</option>
            </select>
          </label>
          <label class="field">
            <span class="field-label">Keep items for</span>
            <select v-model="retention" class="select">
              <option v-for="o in RETENTION_OPTIONS" :key="o.label" :value="enc(o.value)">{{ o.label }}</option>
            </select>
          </label>
        </div>
        <p class="muted tiny">Update frequency and retention apply to this feed for everyone who subscribes to it.</p>
      </section>

      <!-- Info -->
      <section class="group">
        <div class="eyebrow">Feed details</div>
        <dl class="info">
          <div class="info-row wide">
            <dt>Feed URL</dt>
            <dd class="url-dd">
              <code>{{ sub.url }}</code>
              <button class="icon-btn sm" type="button" aria-label="Copy feed URL" @click="copy(sub.url)"><Copy :size="15" /></button>
            </dd>
          </div>
          <div v-if="sub.site_url" class="info-row wide">
            <dt>Website</dt>
            <dd><a :href="sub.site_url" target="_blank" rel="noopener">{{ hostOf(sub.site_url) }} <ExternalLink :size="12" /></a></dd>
          </div>
          <div class="info-row"><dt>Format</dt><dd>{{ formatLabel(sub.format) ?? '—' }} <span v-if="sub.format" class="muted">({{ sub.format }})</span></dd></div>
          <div class="info-row"><dt>Language</dt><dd>{{ languageName ?? '—' }}</dd></div>
          <div class="info-row"><dt>Items</dt><dd class="num">{{ library.unreadForSub(sub.id) }} unread · {{ sub.total_count }} total</dd></div>
          <div v-if="sub.author" class="info-row"><dt>Author</dt><dd>{{ sub.author }}</dd></div>
          <div class="info-row"><dt>Last fetched</dt><dd :title="absoluteTime(sub.last_fetched_at)">{{ relativeTime(sub.last_fetched_at) }}</dd></div>
          <div class="info-row"><dt>Last success</dt><dd :title="absoluteTime(sub.last_success_at)">{{ relativeTime(sub.last_success_at) }}</dd></div>
          <div class="info-row"><dt>Next fetch</dt><dd :title="absoluteTime(sub.next_fetch_at)">{{ relativeTime(sub.next_fetch_at) }}</dd></div>
          <div class="info-row"><dt>Errors</dt><dd :class="{ bad: sub.error_count > 0 }">{{ sub.error_count }}</dd></div>
          <div class="info-row"><dt>Subscribed</dt><dd>{{ absoluteTime(sub.created_at) }}</dd></div>
        </dl>
        <button class="btn btn-sm refresh-btn" type="button" :disabled="refreshing" @click="refreshNow">
          <Spinner v-if="refreshing" :size="12" /><RefreshCw v-else :size="14" /> Refresh now
        </button>
      </section>

      <!-- Danger -->
      <section class="danger">
        <div>
          <strong>Unsubscribe</strong>
          <p class="muted tiny">Removes this {{ sub.kind === 'podcast' ? 'podcast' : 'feed' }} and its items from your library.</p>
        </div>
        <button class="btn btn-danger" type="button" @click="confirmOpen = true"><Trash2 :size="15" /> Unsubscribe</button>
      </section>
    </div>

    <template #footer>
      <button class="btn btn-ghost" @click="emit('close')">{{ dirty ? 'Cancel' : 'Close' }}</button>
      <button class="btn btn-primary" :disabled="!dirty || saving" @click="save">
        <Spinner v-if="saving" :size="14" /> Save changes
      </button>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="confirmOpen"
    :title="`Unsubscribe from ${sub?.title ?? 'feed'}?`"
    message="Its items will disappear from your timeline. You can always subscribe again later."
    confirm-label="Unsubscribe"
    :action="unsubscribe"
    @close="confirmOpen = false"
  />
</template>

<style scoped>
.edit { display: flex; flex-direction: column; gap: var(--space-5); padding-top: var(--space-2); }
.hero {
  display: flex; gap: var(--space-5); align-items: center; padding: var(--space-5);
  border-radius: var(--radius-xl);
  background: radial-gradient(140% 120% at 0% 0%, color-mix(in oklab, var(--tint) 22%, transparent), transparent 65%), var(--surface-2);
  border: 1px solid var(--border);
}
.art-drop { position: relative; flex: none; border-radius: var(--radius-lg); cursor: pointer; outline-offset: 4px; }
.art-drop :deep(.feed-art) { box-shadow: 0 16px 40px color-mix(in oklab, var(--tint) 35%, transparent), inset 0 0 0 1px rgba(0, 0, 0, 0.06); }
.art-preview { width: 148px; height: 148px; object-fit: cover; border-radius: var(--radius-lg); display: block; }
.art-overlay {
  position: absolute; inset: 0; border-radius: var(--radius-lg); display: flex; flex-direction: column; gap: 4px;
  align-items: center; justify-content: center; color: white; font-size: var(--fs-xs); font-weight: 600;
  background: var(--overlay); opacity: 0; transition: opacity var(--dur) var(--ease);
}
.art-drop:hover .art-overlay, .art-drop:focus-visible .art-overlay, .art-drop.over .art-overlay, .art-drop.busy .art-overlay { opacity: 1; }
.art-drop.over { box-shadow: 0 0 0 3px var(--accent); }
.hero-body { min-width: 0; display: flex; flex-direction: column; gap: var(--space-2); }
.kind-pill { align-self: flex-start; display: inline-flex; align-items: center; gap: 6px; height: 24px; padding: 0 10px; border-radius: 999px; background: var(--surface); border: 1px solid var(--border); font-size: var(--fs-xs); font-weight: 600; color: var(--text-2); }
.hero-title { margin: 0; font-family: var(--font-reading); font-size: var(--fs-2xl); font-weight: 600; line-height: 1.15; letter-spacing: -0.01em; overflow-wrap: anywhere; }
.hero-desc { margin: 0; color: var(--text-2); font-size: var(--fs-sm); display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.art-actions { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-1); }
.tiny { font-size: var(--fs-xs); margin: 0; }

.err-banner { display: flex; gap: var(--space-3); align-items: flex-start; padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg); background: color-mix(in oklab, var(--danger) 9%, transparent); }
.err-banner > svg { color: var(--danger); flex: none; margin-top: 2px; }
.err-banner > div { flex: 1; min-width: 0; }
.err-banner strong { font-size: var(--fs-sm); }
.err-banner p { margin: 2px 0 4px; font-size: var(--fs-sm); color: var(--text-2); overflow-wrap: anywhere; }

.group { display: flex; flex-direction: column; gap: var(--space-4); }
.field { display: flex; flex-direction: column; gap: var(--space-2); }
.field-label { font-size: var(--fs-sm); font-weight: 600; color: var(--text-2); }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-4); }

.info { margin: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; background: var(--border); }
.info-row { display: flex; flex-direction: column; gap: 2px; padding: var(--space-3) var(--space-4); background: var(--surface-2); min-width: 0; }
.info-row.wide { grid-column: 1 / -1; }
.info dt { font-size: var(--fs-xs); color: var(--text-3); font-weight: 550; }
.info dd { margin: 0; font-size: var(--fs-sm); color: var(--text); overflow-wrap: anywhere; }
.info dd a { display: inline-flex; align-items: center; gap: 4px; }
.info .num { font-variant-numeric: tabular-nums; }
.info .bad { color: var(--danger); font-weight: 600; }
.url-dd { display: flex; align-items: center; gap: var(--space-2); }
.url-dd code { flex: 1; min-width: 0; font-family: var(--font-mono); font-size: var(--fs-xs); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.icon-btn.sm { width: 32px; height: 32px; }
.refresh-btn { align-self: flex-start; }

.danger { display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); padding: var(--space-4); border: 1px solid color-mix(in oklab, var(--danger) 30%, var(--border)); border-radius: var(--radius-lg); }
.danger strong { font-size: var(--fs-sm); }

@media (max-width: 640px) {
  .hero { flex-direction: column; text-align: center; align-items: center; padding: var(--space-5) var(--space-4); }
  .hero-body { align-items: center; }
  .kind-pill { align-self: center; }
  .art-actions { justify-content: center; }
  .hero-title { font-size: var(--fs-xl); }
  .two { grid-template-columns: 1fr; }
  .info-row { padding: var(--space-2) var(--space-3); }
  .danger { flex-direction: column; align-items: stretch; }
}
</style>
