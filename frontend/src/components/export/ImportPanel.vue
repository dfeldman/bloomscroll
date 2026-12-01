<script setup lang="ts">
// Manage → Import: OPML drag & drop import with a result summary.
import { ref } from 'vue'
import { ArrowRight, CircleAlert, CircleCheckBig, CloudUpload, FileUp, FolderPlus, RotateCcw, SkipForward } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ImportResult } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import Spinner from '@/components/ui/Spinner.vue'
import { errorMessage, plural } from '@/components/feeds/util'

const emit = defineEmits<{ goto: [tab: string] }>()
const library = useLibraryStore()
const ui = useUiStore()

const over = ref(false)
const busy = ref(false)
const fileName = ref('')
const result = ref<ImportResult | null>(null)
const error = ref<string | null>(null)
const showErrors = ref(false)
const input = ref<HTMLInputElement | null>(null)
let depth = 0

async function importFile(f: File | undefined | null) {
  if (!f) return
  if (!/\.(opml|xml|txt)$/i.test(f.name) && !/xml|opml/.test(f.type)) {
    ui.toast('That doesn’t look like an OPML file', 'error')
    return
  }
  fileName.value = f.name
  busy.value = true
  error.value = null
  result.value = null
  try {
    const r = await api.exports.importOpml(f)
    result.value = r
    showErrors.value = false
    ui.toast(r.imported ? `Imported ${plural(r.imported, 'feed')}` : 'Nothing new to import', r.imported ? 'success' : 'info')
    library.load().catch(() => {})
    // Feeds are fetched in the background; pick up titles/artwork after a short while.
    if (r.imported) setTimeout(() => library.load().catch(() => {}), 15_000)
  } catch (e) {
    error.value = errorMessage(e, 'Import failed')
  } finally {
    busy.value = false
  }
}
function onPick(e: Event) {
  const el = e.target as HTMLInputElement
  importFile(el.files?.[0])
  el.value = ''
}
function onEnter() {
  depth++
  over.value = true
}
function onLeave() {
  depth = Math.max(0, depth - 1)
  if (!depth) over.value = false
}
function onDrop(e: DragEvent) {
  depth = 0
  over.value = false
  importFile(e.dataTransfer?.files?.[0])
}
function again() {
  result.value = null
  error.value = null
}
</script>

<template>
  <div class="imp">
    <section class="intro">
      <h2>Bring your feeds with you</h2>
      <p class="muted">
        Every feed reader can export an <strong>OPML</strong> file — Feedly, Inoreader, NetNewsWire, Reeder, Pocket Casts, Overcast and more.
        Folders become collections; feeds in several folders join several collections.
      </p>
    </section>

    <div
      v-if="!result"
      class="drop"
      :class="{ over, busy }"
      role="button"
      tabindex="0"
      aria-label="Choose an OPML file to import"
      @click="!busy && input?.click()"
      @keydown.enter.prevent="!busy && input?.click()"
      @keydown.space.prevent="!busy && input?.click()"
      @dragenter.prevent="onEnter"
      @dragover.prevent
      @dragleave.prevent="onLeave"
      @drop.prevent="onDrop"
    >
      <div class="drop-art">
        <span class="sheet s1" /><span class="sheet s2" />
        <span class="drop-ico">
          <Spinner v-if="busy" :size="28" />
          <CloudUpload v-else :size="30" />
        </span>
      </div>
      <template v-if="busy">
        <h3>Importing {{ fileName }}…</h3>
        <p class="muted">Adding feeds and building collections.</p>
      </template>
      <template v-else>
        <h3>{{ over ? 'Drop to import' : 'Drop an OPML file here' }}</h3>
        <p class="muted">or <span class="fake-link">browse your files</span> · .opml or .xml</p>
      </template>
      <input ref="input" type="file" accept=".opml,.xml,text/xml,application/xml,text/x-opml" class="sr-only" @change="onPick" />
    </div>

    <div v-if="error" class="banner" role="alert">
      <CircleAlert :size="18" />
      <div><strong>Import failed.</strong> {{ error }}</div>
      <button class="btn btn-sm" @click="input?.click()"><FileUp :size="14" /> Choose another file</button>
    </div>

    <section v-if="result" class="result">
      <div class="res-head">
        <span class="res-ico"><CircleCheckBig :size="26" /></span>
        <div>
          <h3>Import complete</h3>
          <p class="muted">{{ fileName }} · new feeds are being fetched in the background and will fill in over the next minute.</p>
        </div>
      </div>
      <div class="stats">
        <div class="stat good">
          <span class="num">{{ result.imported }}</span>
          <span class="lbl"><CircleCheckBig :size="14" /> imported</span>
        </div>
        <div class="stat">
          <span class="num">{{ result.skipped }}</span>
          <span class="lbl"><SkipForward :size="14" /> already subscribed</span>
        </div>
        <div class="stat">
          <span class="num">{{ result.collections_created }}</span>
          <span class="lbl"><FolderPlus :size="14" /> collections created</span>
        </div>
        <div class="stat" :class="{ bad: result.errors.length }">
          <span class="num">{{ result.errors.length }}</span>
          <span class="lbl"><CircleAlert :size="14" /> errors</span>
        </div>
      </div>
      <div v-if="result.errors.length" class="errs">
        <button type="button" class="errs-toggle" :aria-expanded="showErrors" @click="showErrors = !showErrors">
          {{ showErrors ? 'Hide' : 'Show' }} {{ plural(result.errors.length, 'problem') }}
        </button>
        <ul v-if="showErrors">
          <li v-for="(e, i) in result.errors" :key="i">
            <code>{{ e.url }}</code>
            <span>{{ e.message }}</span>
          </li>
        </ul>
      </div>
      <div class="res-actions">
        <button class="btn" @click="again"><RotateCcw :size="15" /> Import another file</button>
        <button class="btn btn-primary" @click="emit('goto', 'feeds')">View your feeds <ArrowRight :size="16" /></button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.imp { display: flex; flex-direction: column; gap: var(--space-5); max-width: 760px; }
.intro h2 { margin: 0 0 var(--space-2); font-family: var(--font-reading); font-size: var(--fs-2xl); font-weight: 600; letter-spacing: -0.01em; }
.intro p { margin: 0; max-width: 62ch; line-height: 1.6; }
.drop {
  display: flex; flex-direction: column; align-items: center; text-align: center; gap: var(--space-1);
  padding: var(--space-7) var(--space-5); border-radius: var(--radius-xl); cursor: pointer;
  border: 2px dashed var(--border-strong);
  background: radial-gradient(80% 100% at 50% 0%, var(--accent-softer), transparent 70%), var(--surface);
  transition: border-color var(--dur) var(--ease), background var(--dur) var(--ease), transform var(--dur) var(--ease);
}
.drop:hover { border-color: color-mix(in oklab, var(--accent) 50%, var(--border-strong)); }
.drop.over { border-color: var(--accent); background: var(--accent-soft); transform: scale(1.01); }
.drop.busy { cursor: progress; }
.drop h3 { margin: var(--space-4) 0 0; font-size: var(--fs-lg); font-weight: 650; }
.drop p { margin: 0; font-size: var(--fs-sm); }
.fake-link { color: var(--link); font-weight: 600; }
.drop-art { position: relative; width: 96px; height: 84px; display: grid; place-items: center; }
.sheet { position: absolute; width: 56px; height: 68px; border-radius: 10px; background: var(--surface-2); border: 1px solid var(--border-strong); box-shadow: var(--shadow-sm); transition: transform var(--dur-slow) var(--ease-spring); }
.s1 { transform: rotate(-12deg) translateX(-18px); }
.s2 { transform: rotate(10deg) translateX(18px); }
.drop:hover .s1, .drop.over .s1 { transform: rotate(-18deg) translateX(-26px); }
.drop:hover .s2, .drop.over .s2 { transform: rotate(16deg) translateX(26px); }
.drop-ico { position: relative; width: 64px; height: 64px; border-radius: 18px; display: grid; place-items: center; background: var(--accent); color: var(--accent-contrast); box-shadow: 0 10px 28px color-mix(in oklab, var(--accent) 40%, transparent); }

.banner { display: flex; align-items: center; gap: var(--space-3); flex-wrap: wrap; padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg); background: color-mix(in oklab, var(--danger) 10%, transparent); font-size: var(--fs-sm); }
.banner > svg { color: var(--danger); flex: none; }
.banner > div { flex: 1; min-width: 200px; }

.result { display: flex; flex-direction: column; gap: var(--space-5); padding: var(--space-5); border-radius: var(--radius-xl); background: var(--surface); border: 1px solid var(--border); box-shadow: var(--shadow-sm); animation: rise var(--dur-slow) var(--ease); }
@keyframes rise { from { opacity: 0; transform: translateY(8px); } }
.res-head { display: flex; gap: var(--space-4); align-items: flex-start; }
.res-head h3 { margin: 0; font-family: var(--font-reading); font-size: var(--fs-xl); font-weight: 600; }
.res-head p { margin: 4px 0 0; font-size: var(--fs-sm); }
.res-ico { width: 52px; height: 52px; flex: none; border-radius: 50%; display: grid; place-items: center; background: color-mix(in oklab, var(--success) 15%, transparent); color: var(--success); }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: var(--space-3); }
.stat { display: flex; flex-direction: column; gap: 4px; padding: var(--space-4); border-radius: var(--radius-lg); background: var(--surface-2); border: 1px solid var(--border); }
.num { font-size: var(--fs-2xl); font-weight: 700; font-variant-numeric: tabular-nums; letter-spacing: -0.02em; line-height: 1; }
.lbl { display: flex; align-items: center; gap: 5px; font-size: var(--fs-xs); color: var(--text-3); font-weight: 550; }
.stat.good .num { color: var(--success); }
.stat.bad .num { color: var(--danger); }
.errs-toggle { border: none; background: none; padding: 0; color: var(--link); font-weight: 600; cursor: pointer; font-size: var(--fs-sm); }
.errs ul { list-style: none; margin: var(--space-3) 0 0; padding: 0; border: 1px solid var(--border); border-radius: var(--radius-md); max-height: 260px; overflow: auto; }
.errs li { display: flex; flex-direction: column; gap: 2px; padding: var(--space-2) var(--space-3); border-bottom: 1px solid var(--border); font-size: var(--fs-xs); }
.errs li:last-child { border-bottom: none; }
.errs code { font-family: var(--font-mono); color: var(--text-2); overflow-wrap: anywhere; }
.errs span { color: var(--danger); }
.res-actions { display: flex; gap: var(--space-2); justify-content: flex-end; flex-wrap: wrap; }
@media (max-width: 640px) {
  .stats { grid-template-columns: 1fr 1fr; }
  .drop { padding: var(--space-6) var(--space-4); }
  .res-actions .btn { flex: 1; }
}
</style>
