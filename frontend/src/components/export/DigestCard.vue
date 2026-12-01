<script setup lang="ts">
// Shareable static "Today" page: a single self-contained HTML digest.
import { computed, ref } from 'vue'
import { Check, ChevronDown, Download, Globe, Moon, Search, Sun, SunMoon } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { DigestOptions, ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import FeedArt from '@/components/ui/FeedArt.vue'
import MSegmented from '@/components/feeds/ui/MSegmented.vue'
import { collectionIcon } from '@/components/feeds/icons'
import { triggerDownload } from '@/components/feeds/util'

const library = useLibraryStore()
const ui = useUiStore()

const colIds = ref<Set<ID>>(new Set())
const subIds = ref<Set<ID>>(new Set())
type Win = '24h' | 'midnight' | '3d' | 'week'
const win = ref<Win>('24h')
const theme = ref<'auto' | 'light' | 'dark'>('auto')
const title = ref('')
const feedsOpen = ref(false)
const feedSearch = ref('')

function toggle(which: 'col' | 'sub', id: ID) {
  const set = which === 'col' ? colIds : subIds
  const s = new Set(set.value)
  if (s.has(id)) s.delete(id)
  else s.add(id)
  set.value = s
}

const shownSubs = computed(() => {
  const t = feedSearch.value.trim().toLowerCase()
  return library.subscriptions
    .filter((s) => !t || s.title.toLowerCase().includes(t))
    .slice()
    .sort((a, b) => a.title.localeCompare(b.title))
})

const sinceIso = (w: Win): string => {
  const now = new Date()
  let d: Date
  if (w === 'midnight') d = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  else if (w === '3d') d = new Date(now.getTime() - 3 * 86400_000)
  else if (w === 'week') d = new Date(now.getTime() - 7 * 86400_000)
  else d = new Date(now.getTime() - 86400_000)
  return d.toISOString().replace(/\.\d{3}Z$/, 'Z')
}

const defaultTitle = computed(() => {
  const d = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })
  return win.value === 'week' ? `My week in reading` : win.value === '3d' ? 'The last few days' : `Today — ${d}`
})

const selectionSummary = computed(() => {
  const parts: string[] = []
  if (colIds.value.size) parts.push(`${colIds.value.size} ${colIds.value.size === 1 ? 'collection' : 'collections'}`)
  if (subIds.value.size) parts.push(`${subIds.value.size} ${subIds.value.size === 1 ? 'feed' : 'feeds'}`)
  return parts.length ? parts.join(' + ') : 'All your feeds'
})

function download() {
  const o: DigestOptions = {
    collection_ids: colIds.value.size ? [...colIds.value] : undefined,
    subscription_ids: subIds.value.size ? [...subIds.value] : undefined,
    since: sinceIso(win.value),
    title: title.value.trim() || defaultTitle.value,
    theme: theme.value,
  }
  triggerDownload(api.exports.digestUrl(o))
  ui.toast('Generating your page — it will download in a moment', 'info')
}

const winOptions: { value: Win; label: string }[] = [
  { value: '24h', label: 'Last 24h' },
  { value: 'midnight', label: 'Since midnight' },
  { value: '3d', label: '3 days' },
  { value: 'week', label: 'Week' },
]
const themeOptions = [
  { value: 'auto' as const, label: 'Auto', icon: SunMoon },
  { value: 'light' as const, label: 'Light', icon: Sun },
  { value: 'dark' as const, label: 'Dark', icon: Moon },
]
</script>

<template>
  <article class="xcard digest">
    <div class="art" aria-hidden="true">
      <div class="page-wrap">
      <div class="page">
        <div class="page-bar"><span /><span /><span /></div>
        <div class="page-hero" />
        <div class="page-line w80" />
        <div class="page-line w60" />
        <div class="page-cards"><span /><span /></div>
      </div>
      <span class="globe"><Globe :size="20" /></span>
      </div>
    </div>

    <div class="body">
      <span class="eyebrow">Shareable page · HTML</span>
      <h3>Publish a “Today” page</h3>
      <p class="muted lead">
        Turn the latest stories into a gorgeous single-page digest. The file is <strong>completely self-contained</strong> —
        styles, images and keyboard navigation are baked in — so you can email it, drop it in a shared folder, or host it on any static site.
      </p>

      <div class="field">
        <span class="label">Collections <span class="muted">· {{ selectionSummary }}</span></span>
        <div v-if="library.collections.length" class="chips">
          <button
            v-for="c in library.collections"
            :key="c.id"
            type="button"
            class="ch"
            :class="{ on: colIds.has(c.id) }"
            :aria-pressed="colIds.has(c.id)"
            :style="{ '--c': c.color || 'var(--accent)' }"
            @click="toggle('col', c.id)"
          >
            <Check v-if="colIds.has(c.id)" :size="13" :stroke-width="3" />
            <component :is="collectionIcon(c.icon)" v-else :size="13" />
            {{ c.name }}
          </button>
        </div>
        <span v-else class="muted small">No collections yet — pick individual feeds below, or include everything.</span>
      </div>

      <div class="feeds">
        <button type="button" class="feeds-toggle" :aria-expanded="feedsOpen" @click="feedsOpen = !feedsOpen">
          <span>Individual feeds <span v-if="subIds.size" class="pill">{{ subIds.size }}</span></span>
          <ChevronDown :size="16" :class="{ flip: feedsOpen }" />
        </button>
        <div v-if="feedsOpen" class="feeds-panel">
          <label class="fsearch">
            <Search :size="14" />
            <input v-model="feedSearch" type="search" placeholder="Filter feeds" aria-label="Filter feeds" />
          </label>
          <div class="flist scroll-y">
            <button
              v-for="s in shownSubs"
              :key="s.id"
              type="button"
              role="checkbox"
              class="frow"
              :aria-checked="subIds.has(s.id)"
              :class="{ on: subIds.has(s.id) }"
              @click="toggle('sub', s.id)"
            >
              <span class="cb"><Check v-if="subIds.has(s.id)" :size="11" :stroke-width="3" /></span>
              <FeedArt :src="s.image_url" :title="s.title" :color="s.image_color" :size="24" rounded="sm" />
              <span class="ftitle">{{ s.title }}</span>
            </button>
            <p v-if="!shownSubs.length" class="muted small pad">No feeds match.</p>
          </div>
        </div>
      </div>

      <div class="field">
        <span class="label">Time window</span>
        <MSegmented v-model="win" :options="winOptions" label="Time window" size="sm" />
      </div>

      <div class="grid2">
        <label class="field">
          <span class="label">Title</span>
          <input v-model="title" class="input" :placeholder="defaultTitle" maxlength="120" />
        </label>
        <div class="field">
          <span class="label">Theme</span>
          <MSegmented v-model="theme" :options="themeOptions" label="Theme" size="sm" block />
        </div>
      </div>

      <div class="foot">
        <span class="muted small">Downloads a single <code>.html</code> file.</span>
        <button class="btn btn-primary" :disabled="!library.subscriptions.length" @click="download"><Download :size="16" /> Download page</button>
      </div>
    </div>
  </article>
</template>

<style scoped src="./xcard.css"></style>
<style scoped>
.digest { --hue: var(--accent); }
.page { width: 140px; padding: 8px; border-radius: 12px; background: var(--surface); border: 1px solid var(--border-strong); box-shadow: var(--shadow-md); display: flex; flex-direction: column; gap: 6px; transform: rotate(3deg); transition: transform var(--dur-slow) var(--ease-spring); }
.xcard:hover .page { transform: rotate(0deg) translateY(-4px); }
.page-bar { display: flex; gap: 3px; }
.page-bar span { width: 6px; height: 6px; border-radius: 50%; background: var(--border-strong); }
.page-hero { height: 44px; border-radius: 6px; background: linear-gradient(135deg, var(--hue), color-mix(in oklab, var(--hue) 40%, var(--link))); }
.page-line { height: 6px; border-radius: 3px; background: var(--skeleton); }
.w80 { width: 80%; }
.w60 { width: 60%; }
.page-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
.page-cards span { height: 26px; border-radius: 5px; background: color-mix(in oklab, var(--hue) 14%, var(--surface-2)); }
.page-wrap { position: relative; }
.globe { position: absolute; right: -18px; bottom: -14px; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; background: var(--surface); color: var(--hue); box-shadow: var(--shadow-md); }

.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.ch { display: inline-flex; align-items: center; gap: 6px; min-height: 32px; padding: 0 12px 0 10px; border-radius: 999px; border: 1px solid var(--border-strong); background: var(--surface); color: var(--text-2); font-size: var(--fs-sm); font-weight: 550; cursor: pointer; }
.ch svg { color: var(--c); }
.ch.on { background: color-mix(in oklab, var(--c) 15%, var(--surface)); border-color: color-mix(in oklab, var(--c) 55%, transparent); color: var(--text); }

.feeds { border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; }
.feeds-toggle { width: 100%; display: flex; align-items: center; justify-content: space-between; min-height: 44px; padding: 0 var(--space-4); border: none; background: var(--surface-2); color: var(--text-2); font-size: var(--fs-sm); font-weight: 600; cursor: pointer; }
.feeds-toggle svg { transition: transform var(--dur) var(--ease); }
.flip { transform: rotate(180deg); }
.pill { display: inline-grid; place-items: center; min-width: 20px; height: 20px; padding: 0 6px; margin-left: 6px; border-radius: 999px; background: var(--accent); color: var(--accent-contrast); font-size: 11px; }
.feeds-panel { border-top: 1px solid var(--border); }
.fsearch { display: flex; align-items: center; gap: 6px; padding: 0 var(--space-3); color: var(--text-3); border-bottom: 1px solid var(--border); }
.fsearch input { flex: 1; min-height: 38px; border: none; background: transparent; outline: none; font-size: var(--fs-sm); }
.flist { max-height: 240px; padding: 4px; }
.frow { width: 100%; display: flex; align-items: center; gap: var(--space-3); min-height: 40px; padding: 0 var(--space-2); border: none; border-radius: var(--radius-md); background: transparent; cursor: pointer; text-align: left; color: var(--text); }
.frow:hover { background: var(--surface-hover); }
.cb { width: 18px; height: 18px; flex: none; border-radius: 5px; border: 1.5px solid var(--border-strong); display: grid; place-items: center; color: var(--accent-contrast); }
.frow.on .cb { background: var(--accent); border-color: var(--accent); }
.ftitle { font-size: var(--fs-sm); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pad { padding: var(--space-3); margin: 0; }
code { font-family: var(--font-mono); font-size: 0.92em; }
</style>
