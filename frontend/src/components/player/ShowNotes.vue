<script setup lang="ts">
// Episode show notes (server-sanitized HTML) with clickable timestamps. OWNED BY FE-POD.
import { nextTick, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { ID, ItemSummary } from '@/api/types'
import Skeleton from '@/components/ui/Skeleton.vue'
import { usePlayerStore } from '@/stores/player'

const props = withDefaults(defineProps<{ itemId: ID; item?: ItemSummary | null; timestamps?: boolean }>(), {
  item: null,
  timestamps: true,
})

const html = ref<string | null>(null)
const loading = ref(false)
const failed = ref(false)
const root = ref<HTMLElement | null>(null)
const player = usePlayerStore()
let full: ItemSummary | null = null

async function load(id: ID) {
  failed.value = false
  const cached = notesCache.get(id)
  if (cached != null) {
    html.value = cached
    await nextTick()
    linkify()
    return
  }
  loading.value = true
  html.value = null
  try {
    const it = await api.items.get(id)
    if (id !== props.itemId) return
    full = it
    const content = it.content_html || ''
    notesCache.set(id, content)
    html.value = content
    await nextTick()
    linkify()
  } catch {
    if (id === props.itemId) failed.value = true
  } finally {
    if (id === props.itemId) loading.value = false
  }
}
watch(() => props.itemId, (id) => load(id), { immediate: true })

const TS = /\b(?:(\d{1,2}):)?([0-5]?\d):([0-5]\d)\b/g

/** Wrap hh:mm:ss / mm:ss text in buttons that seek the episode. */
function linkify() {
  const el = root.value
  if (!el || !props.timestamps) return
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
  const nodes: Text[] = []
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n as Text
    if (t.parentElement?.closest('a, button, code, pre')) continue
    TS.lastIndex = 0
    if (TS.test(t.data)) nodes.push(t)
  }
  for (const t of nodes) {
    const frag = document.createDocumentFragment()
    let last = 0
    TS.lastIndex = 0
    for (let m = TS.exec(t.data); m; m = TS.exec(t.data)) {
      const secs = (Number(m[1] ?? 0) * 3600) + Number(m[2]) * 60 + Number(m[3])
      if (m.index > last) frag.append(t.data.slice(last, m.index))
      const b = document.createElement('button')
      b.type = 'button'
      b.className = 'ts-link'
      b.dataset.t = String(secs)
      b.textContent = m[0]
      b.title = `Jump to ${m[0]}`
      frag.append(b)
      last = m.index + m[0].length
    }
    if (last < t.data.length) frag.append(t.data.slice(last))
    t.replaceWith(frag)
  }
}

function onClick(e: MouseEvent) {
  const b = (e.target as HTMLElement).closest<HTMLElement>('.ts-link')
  if (!b) return
  e.preventDefault()
  const t = Number(b.dataset.t)
  if (!Number.isFinite(t)) return
  if (player.isCurrent(props.itemId)) {
    player.seek(t)
    if (!player.playing) player.resume()
    return
  }
  const it = props.item ?? full
  if (!it) return
  player.play(it)
  // Seek once the new episode is current (pending seek is applied after metadata loads).
  setTimeout(() => player.seek(t), 0)
}
</script>

<script lang="ts">
const notesCache = new Map<number, string>()
</script>

<template>
  <div class="notes">
    <div v-if="loading" class="notes-loading" aria-busy="true">
      <Skeleton :lines="4" height="0.9em" />
      <Skeleton :lines="3" height="0.9em" style="margin-top: 1.4em" />
    </div>
    <p v-else-if="failed" class="notes-empty">
      Couldn’t load show notes. <button class="retry" type="button" @click="load(itemId)">Try again</button>
    </p>
    <p v-else-if="html != null && !html.trim()" class="notes-empty">No show notes for this episode.</p>
    <!-- content_html is sanitized server-side (nh3) -->
    <div v-else-if="html" ref="root" class="prose notes-body" @click="onClick" v-html="html" />
  </div>
</template>

<style scoped>
.notes { min-width: 0; }
.notes-empty { margin: 0; color: var(--text-3); font-size: var(--fs-sm); }
.retry { border: none; background: none; padding: 0; color: var(--link); cursor: pointer; font-weight: 600; }
.notes-body {
  font-family: var(--font-reading); font-size: calc(var(--fs-reading) * 0.92); line-height: var(--reading-line-height);
  color: var(--text); overflow-wrap: anywhere;
}
/* Fallback styling in case no global .prose is defined. */
.notes-body :deep(p) { margin: 0 0 0.9em; }
.notes-body :deep(p:last-child) { margin-bottom: 0; }
.notes-body :deep(a) { color: var(--link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; }
.notes-body :deep(img) { max-width: 100%; height: auto; border-radius: var(--radius-md); }
.notes-body :deep(h1), .notes-body :deep(h2), .notes-body :deep(h3), .notes-body :deep(h4) {
  font-size: 1.05em; font-weight: 650; margin: 1.3em 0 0.5em; line-height: 1.3;
}
.notes-body :deep(ul), .notes-body :deep(ol) { padding-left: 1.3em; margin: 0 0 0.9em; }
.notes-body :deep(li) { margin: 0.2em 0; }
.notes-body :deep(blockquote) { margin: 0 0 0.9em; padding-left: 1em; border-left: 3px solid var(--border-strong); color: var(--text-2); }
.notes-body :deep(hr) { border: none; border-top: 1px solid var(--border); margin: 1.4em 0; }
.notes-body :deep(.ts-link) {
  display: inline; padding: 0 0.3em; margin: 0 0.05em; border: none; border-radius: var(--radius-sm);
  background: var(--accent-soft); color: var(--accent); font: inherit; font-family: var(--font-ui); font-size: 0.85em;
  font-weight: 650; font-variant-numeric: tabular-nums; cursor: pointer;
}
.notes-body :deep(.ts-link:hover) { background: color-mix(in oklab, var(--accent) 22%, transparent); }
</style>
