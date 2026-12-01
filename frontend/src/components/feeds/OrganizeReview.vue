<script setup lang="ts">
// AI "Suggest organization" → review proposed memberships → apply selectively.
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { Check, CircleAlert, FolderPlus, PartyPopper, RotateCcw, Settings, Sparkles } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ID, Subscription } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import FeedArt from '@/components/ui/FeedArt.vue'
import Spinner from '@/components/ui/Spinner.vue'
import { collectionIcon, guessIcon, randomSwatch } from './icons'
import { errorMessage, isApiError, plural } from './util'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const library = useLibraryStore()
const ui = useUiStore()

interface Change {
  key: string
  kind: 'existing' | 'new'
  collectionId?: ID
  name: string
  checked: boolean
}
interface Row {
  sub: Subscription
  changes: Change[]
}

const state = ref<'loading' | 'review' | 'empty' | 'disabled' | 'error' | 'applying'>('loading')
const errorText = ref('')
const rows = ref<Row[]>([])

async function run() {
  state.value = 'loading'
  rows.value = []
  try {
    const { suggestions } = await api.ai.organize(false)
    const out: Row[] = []
    for (const s of suggestions) {
      const sub = library.subById.get(s.subscription_id)
      if (!sub) continue
      const changes: Change[] = []
      for (const cid of s.collection_ids) {
        if (sub.collection_ids.includes(cid)) continue
        const c = library.collectionById.get(cid)
        if (!c) continue
        changes.push({ key: `c${cid}`, kind: 'existing', collectionId: cid, name: c.name, checked: true })
      }
      for (const name of s.new_collections) {
        const existing = library.collections.find((c) => c.name.toLowerCase() === name.trim().toLowerCase())
        if (existing) {
          if (!sub.collection_ids.includes(existing.id) && !changes.some((x) => x.collectionId === existing.id))
            changes.push({ key: `c${existing.id}`, kind: 'existing', collectionId: existing.id, name: existing.name, checked: true })
        } else if (name.trim()) {
          changes.push({ key: `n${name.trim().toLowerCase()}`, kind: 'new', name: name.trim(), checked: true })
        }
      }
      if (changes.length) out.push({ sub, changes })
    }
    out.sort((a, b) => a.sub.title.localeCompare(b.sub.title))
    rows.value = out
    state.value = out.length ? 'review' : 'empty'
  } catch (e) {
    if (isApiError(e, 'ai_disabled')) state.value = 'disabled'
    else {
      errorText.value = errorMessage(e, 'The AI request failed')
      state.value = 'error'
    }
  }
}

watch(
  () => props.open,
  (o) => o && run(),
  { immediate: true },
)

const newCollections = computed(() => {
  const m = new Map<string, { name: string; count: number }>()
  for (const r of rows.value)
    for (const c of r.changes)
      if (c.kind === 'new') {
        const k = c.name.toLowerCase()
        const e = m.get(k) ?? { name: c.name, count: 0 }
        if (c.checked) e.count++
        m.set(k, e)
      }
  return [...m.values()]
})
const checkedCount = computed(() => rows.value.reduce((n, r) => n + r.changes.filter((c) => c.checked).length, 0))
const totalCount = computed(() => rows.value.reduce((n, r) => n + r.changes.length, 0))
function setAll(v: boolean) {
  rows.value.forEach((r) => r.changes.forEach((c) => (c.checked = v)))
}
function toggleNewGroup(name: string) {
  const k = name.toLowerCase()
  const items = rows.value.flatMap((r) => r.changes.filter((c) => c.kind === 'new' && c.name.toLowerCase() === k))
  const v = !items.every((c) => c.checked)
  items.forEach((c) => (c.checked = v))
}
function groupChecked(name: string) {
  const k = name.toLowerCase()
  return rows.value.some((r) => r.changes.some((c) => c.kind === 'new' && c.name.toLowerCase() === k && c.checked))
}
function colorFor(c: Change) {
  return c.collectionId != null ? library.collectionById.get(c.collectionId)?.color ?? null : randomSwatch(c.name)
}
function iconFor(c: Change) {
  return c.collectionId != null ? collectionIcon(library.collectionById.get(c.collectionId)?.icon) : collectionIcon(guessIcon(c.name))
}

async function apply() {
  state.value = 'applying'
  const toNew = new Map<string, { name: string; ids: ID[] }>()
  const toExisting = new Map<ID, ID[]>()
  for (const r of rows.value)
    for (const c of r.changes) {
      if (!c.checked) continue
      if (c.kind === 'existing' && c.collectionId != null) toExisting.set(c.collectionId, [...(toExisting.get(c.collectionId) ?? []), r.sub.id])
      else {
        const k = c.name.toLowerCase()
        const e = toNew.get(k) ?? { name: c.name, ids: [] }
        e.ids.push(r.sub.id)
        toNew.set(k, e)
      }
    }
  let failures = 0
  for (const { name, ids } of toNew.values()) {
    try {
      await api.collections.create({ name, color: randomSwatch(name), icon: guessIcon(name), subscription_ids: ids })
    } catch {
      failures++
    }
  }
  const results = await Promise.allSettled([...toExisting.entries()].map(([cid, ids]) => api.collections.addSubscriptions(cid, ids)))
  failures += results.filter((r) => r.status === 'rejected').length
  try {
    await library.load()
  } catch {
    /* ignore */
  }
  const feeds = new Set(rows.value.filter((r) => r.changes.some((c) => c.checked)).map((r) => r.sub.id)).size
  if (failures) ui.toast(`Organized with ${plural(failures, 'error')}`, 'error')
  else ui.toast(`Organized ${plural(feeds, 'feed')}${toNew.size ? ` · ${plural(toNew.size, 'new collection')}` : ''}`, 'success')
  emit('close')
}
</script>

<template>
  <BaseModal :open="open" title="Suggested organization" size="lg" @close="state !== 'applying' && emit('close')">
    <div v-if="state === 'loading'" class="center">
      <div class="ai-orb"><Sparkles :size="28" /></div>
      <h3>Reading your library…</h3>
      <p class="muted">The AI is looking at each feed’s title and recent posts to propose a tidy set of collections. This can take a little while.</p>
      <div class="skel-rows">
        <span v-for="n in 3" :key="n" class="skel-row"><span class="sk a" /><span class="sk b" /><span class="sk c" /></span>
      </div>
    </div>

    <div v-else-if="state === 'disabled'" class="center">
      <div class="ai-orb off"><Sparkles :size="28" /></div>
      <h3>AI features are turned off</h3>
      <p class="muted">Connect an OpenAI-compatible provider (like OpenRouter) in Settings to get automatic tagging, summaries and collection suggestions.</p>
      <RouterLink class="btn btn-primary" to="/settings?tab=ai" @click="emit('close')"><Settings :size="16" /> Open AI settings</RouterLink>
    </div>

    <div v-else-if="state === 'error'" class="center">
      <div class="ai-orb err"><CircleAlert :size="28" /></div>
      <h3>Couldn’t get suggestions</h3>
      <p class="muted">{{ errorText }}</p>
      <button class="btn" @click="run"><RotateCcw :size="15" /> Try again</button>
    </div>

    <div v-else-if="state === 'empty'" class="center">
      <div class="ai-orb ok"><PartyPopper :size="28" /></div>
      <h3>Already beautifully organized</h3>
      <p class="muted">The AI has no new suggestions — every feed already sits in a collection that fits.</p>
    </div>

    <div v-else class="review" :class="{ busy: state === 'applying' }">
      <p class="intro">
        <Sparkles :size="16" />
        <span>
          {{ plural(rows.length, 'feed') }} could be organized better. Uncheck anything you don’t want — nothing is removed from existing collections.
        </span>
      </p>

      <section v-if="newCollections.length" class="newcols">
        <div class="eyebrow">New collections</div>
        <div class="nc-list">
          <button
            v-for="n in newCollections"
            :key="n.name"
            type="button"
            class="nc"
            :class="{ on: groupChecked(n.name) }"
            :style="{ '--c': randomSwatch(n.name) }"
            @click="toggleNewGroup(n.name)"
          >
            <span class="nc-ico"><component :is="collectionIcon(guessIcon(n.name))" :size="14" /></span>
            {{ n.name }}
            <span class="nc-n">{{ n.count }}</span>
          </button>
        </div>
      </section>

      <div class="list-head">
        <span class="eyebrow">Proposed changes</span>
        <span class="sel">
          <button type="button" class="link" @click="setAll(true)">All</button>
          <span class="muted">·</span>
          <button type="button" class="link" @click="setAll(false)">None</button>
        </span>
      </div>
      <ul class="rows">
        <li v-for="r in rows" :key="r.sub.id" class="row-item">
          <FeedArt :src="r.sub.image_url" :title="r.sub.title" :color="r.sub.image_color" :size="40" rounded="md" />
          <div class="ri-body">
            <span class="ri-title">{{ r.sub.title }}</span>
            <div class="ri-changes">
              <button
                v-for="c in r.changes"
                :key="c.key"
                type="button"
                role="checkbox"
                class="chg"
                :class="{ on: c.checked }"
                :aria-checked="c.checked"
                :style="{ '--c': colorFor(c) || 'var(--accent)' }"
                @click="c.checked = !c.checked"
              >
                <span class="chg-cb"><Check v-if="c.checked" :size="11" :stroke-width="3" /></span>
                <component :is="iconFor(c)" :size="13" class="chg-ico" />
                {{ c.name }}
                <span v-if="c.kind === 'new'" class="chg-new"><FolderPlus :size="11" /> new</span>
              </button>
            </div>
          </div>
        </li>
      </ul>
    </div>

    <template #footer>
      <template v-if="state === 'review' || state === 'applying'">
        <button class="btn btn-ghost" :disabled="state === 'applying'" @click="emit('close')">Cancel</button>
        <button class="btn btn-primary" :disabled="!checkedCount || state === 'applying'" @click="apply">
          <Spinner v-if="state === 'applying'" :size="14" /><Check v-else :size="16" />
          Apply {{ checkedCount }} of {{ totalCount }}
        </button>
      </template>
      <button v-else class="btn" @click="emit('close')">Close</button>
    </template>
  </BaseModal>
</template>

<style scoped>
.center { display: flex; flex-direction: column; align-items: center; text-align: center; padding: var(--space-6) var(--space-3) var(--space-5); gap: var(--space-2); }
.center h3 { margin: var(--space-3) 0 0; font-family: var(--font-reading); font-size: var(--fs-xl); font-weight: 600; }
.center p { margin: 0 0 var(--space-3); max-width: 46ch; }
.ai-orb { width: 72px; height: 72px; border-radius: 50%; display: grid; place-items: center; color: var(--accent-contrast); background: linear-gradient(135deg, var(--accent), color-mix(in oklab, var(--accent) 50%, var(--link))); box-shadow: 0 12px 32px color-mix(in oklab, var(--accent) 35%, transparent); animation: breathe 2.4s var(--ease) infinite; }
.ai-orb.off { background: var(--surface-2); color: var(--text-3); box-shadow: none; animation: none; border: 1px solid var(--border); }
.ai-orb.err { background: color-mix(in oklab, var(--danger) 14%, transparent); color: var(--danger); box-shadow: none; animation: none; }
.ai-orb.ok { background: color-mix(in oklab, var(--success) 16%, transparent); color: var(--success); box-shadow: none; animation: none; }
@keyframes breathe { 50% { transform: scale(1.06); } }
.skel-rows { width: 100%; max-width: 440px; display: flex; flex-direction: column; gap: var(--space-2); margin-top: var(--space-3); }
.skel-row { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-2); border-radius: var(--radius-md); background: var(--surface-2); }
.sk { display: block; height: 12px; border-radius: 6px; background: var(--skeleton); animation: shimmer 1.3s ease-in-out infinite; }
.sk.a { width: 32px; height: 32px; border-radius: var(--radius-sm); }
.sk.b { flex: 1; }
.sk.c { width: 70px; height: 22px; border-radius: 999px; }
@keyframes shimmer { 50% { opacity: 0.45; } }

.review { display: flex; flex-direction: column; gap: var(--space-4); padding-top: var(--space-2); transition: opacity var(--dur) var(--ease); }
.review.busy { opacity: 0.6; pointer-events: none; }
.intro { display: flex; gap: var(--space-3); margin: 0; padding: var(--space-3) var(--space-4); border-radius: var(--radius-lg); background: var(--accent-softer); color: var(--text-2); font-size: var(--fs-sm); line-height: 1.5; }
.intro svg { color: var(--accent); flex: none; margin-top: 2px; }
.newcols { display: flex; flex-direction: column; gap: var(--space-2); }
.nc-list { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.nc { display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 6px 0 6px; border-radius: 999px; border: 1px dashed var(--border-strong); background: var(--surface); color: var(--text-3); font-size: var(--fs-sm); font-weight: 550; cursor: pointer; }
.nc.on { border-style: solid; border-color: color-mix(in oklab, var(--c) 50%, transparent); color: var(--text); background: color-mix(in oklab, var(--c) 10%, var(--surface)); }
.nc-ico { width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; background: color-mix(in oklab, var(--c) 18%, transparent); color: var(--c); }
.nc-n { min-width: 22px; height: 22px; padding: 0 6px; border-radius: 999px; display: inline-grid; place-items: center; background: var(--surface-2); font-size: 11px; font-weight: 650; font-variant-numeric: tabular-nums; }
.list-head { display: flex; align-items: center; justify-content: space-between; }
.sel { display: flex; gap: 6px; align-items: center; }
.link { border: none; background: none; padding: 0; color: var(--link); font-weight: 600; cursor: pointer; font-size: var(--fs-sm); }
.rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; border: 1px solid var(--border); border-radius: var(--radius-lg); overflow: hidden; }
.row-item { display: flex; gap: var(--space-3); padding: var(--space-3) var(--space-4); border-bottom: 1px solid var(--border); background: var(--surface); }
.row-item:last-child { border-bottom: none; }
.ri-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.ri-title { font-weight: 600; font-size: var(--fs-sm); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ri-changes { display: flex; flex-wrap: wrap; gap: 6px; }
.chg { display: inline-flex; align-items: center; gap: 6px; min-height: 30px; padding: 0 10px 0 6px; border-radius: 999px; border: 1px solid var(--border); background: var(--surface-2); color: var(--text-3); font-size: var(--fs-xs); font-weight: 600; cursor: pointer; text-decoration: line-through; text-decoration-color: var(--text-3); }
.chg.on { text-decoration: none; color: var(--text); background: color-mix(in oklab, var(--c) 12%, var(--surface)); border-color: color-mix(in oklab, var(--c) 40%, transparent); }
.chg-cb { width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center; border: 1.5px solid var(--border-strong); color: white; }
.chg.on .chg-cb { background: var(--c); border-color: var(--c); }
.chg-ico { color: var(--c); }
.chg-new { display: inline-flex; align-items: center; gap: 2px; font-size: 10px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--accent); }
</style>
