<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AlertTriangle, CheckCircle2, ChevronDown, Moon, Sun, Wand2 } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import type { BuiltinFontId, CustomTheme, ThemePalette } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import {
  allThemes,
  auditPalette,
  contrast,
  FONT_IDS,
  FONTS,
  generatePalette,
  hexOf,
  isDark,
  isValidColor,
  PALETTE_GROUPS,
  parseColor,
  wcagGrade,
  withAlpha,
} from '@/theme'
import ThemeMini from './ThemeMini.vue'
import { cloneJson } from './save'

const props = defineProps<{ open: boolean; theme: CustomTheme | null; isNew?: boolean }>()
const emit = defineEmits<{ close: []; save: [CustomTheme] }>()

const session = useSessionStore()
const draft = ref<CustomTheme | null>(null)
const showGenerator = ref(false)
const seeds = ref({ bg: '#f6f3ee', text: '#1d1a16', accent: '#e8590c' })
const textDrafts = ref<Record<string, string>>({})

watch(
  () => [props.open, props.theme] as const,
  ([open, t]) => {
    if (open && t) {
      draft.value = cloneJson(t)
      seeds.value = { bg: hexOf(t.palette.bg), text: hexOf(t.palette.text), accent: hexOf(t.palette.accent) }
      textDrafts.value = { ...t.palette }
      showGenerator.value = false
    }
  },
  { immediate: true },
)

const baseOptions = computed(() => allThemes(session.appearance).filter((t) => t.id !== draft.value?.id))

function setPalette(p: ThemePalette) {
  if (!draft.value) return
  draft.value.palette = { ...p }
  textDrafts.value = { ...p }
}

function startFrom(id: string) {
  const t = baseOptions.value.find((x) => x.id === id)
  if (!t || !draft.value) return
  setPalette(t.palette)
  draft.value.dark = t.dark
  seeds.value = { bg: hexOf(t.palette.bg), text: hexOf(t.palette.text), accent: hexOf(t.palette.accent) }
}

function generate() {
  if (!draft.value) return
  const dark = isDark(seeds.value.bg)
  setPalette(generatePalette({ ...seeds.value, dark }))
  draft.value.dark = dark
}

function setToken(key: keyof ThemePalette, value: string) {
  if (!draft.value) return
  draft.value.palette[key] = value
  textDrafts.value[key] = value
}

function onPicker(key: keyof ThemePalette, hex: string) {
  if (!draft.value) return
  const orig = parseColor(draft.value.palette[key])
  setToken(key, orig && orig.a < 1 ? withAlpha(hex, orig.a) : hex)
}

function onText(key: keyof ThemePalette, value: string) {
  textDrafts.value[key] = value
  if (draft.value && isValidColor(value)) draft.value.palette[key] = value.trim()
}

const textKeys = new Set<keyof ThemePalette>(['text', 'text-2', 'text-3', 'link'])
function ratioFor(key: keyof ThemePalette): number | null {
  if (!draft.value) return null
  const p = draft.value.palette
  if (textKeys.has(key)) return contrast(p[key], key === 'link' ? p.bg : p.surface)
  if (key === 'accent-contrast') return contrast(p['accent-contrast'], p.accent)
  return null
}

const issues = computed(() => (draft.value ? auditPalette(draft.value.palette) : []))
const fontOptions = computed(() => [{ id: '', name: 'Use my font setting' }, ...FONT_IDS.map((id) => ({ id, name: FONTS[id].name }))])

function setFont(which: 'ui_font' | 'reading_font', v: string) {
  if (!draft.value) return
  if (v) draft.value[which] = v as BuiltinFontId
  else delete draft.value[which]
}

const canSave = computed(() => !!draft.value && draft.value.name.trim().length > 0)
function save() {
  if (!draft.value || !canSave.value) return
  emit('save', { ...cloneJson(draft.value), name: draft.value.name.trim() })
}
</script>

<template>
  <BaseModal :open="open" :title="isNew ? 'Create theme' : 'Edit theme'" size="lg" @close="emit('close')">
    <div v-if="draft" class="editor">
      <div class="ed-main">
        <div class="ed-basics">
          <label class="field">
            <span class="field-label">Name</span>
            <input v-model="draft.name" class="input" maxlength="60" placeholder="My theme" />
          </label>
          <div class="ed-basics-row">
            <label class="field grow">
              <span class="field-label">Start from</span>
              <select class="select" value="" @change="startFrom(($event.target as HTMLSelectElement).value)">
                <option value="" disabled>Copy colours from…</option>
                <option v-for="t in baseOptions" :key="t.id" :value="t.id">{{ t.name }}{{ t.custom ? ' (custom)' : '' }}</option>
              </select>
            </label>
            <div class="field">
              <span class="field-label">Mode</span>
              <SegmentedControl
                :model-value="draft.dark ? 'dark' : 'light'"
                :options="[
                  { value: 'light', label: 'Light', icon: Sun },
                  { value: 'dark', label: 'Dark', icon: Moon },
                ]"
                aria-label="Theme mode"
                @update:model-value="draft.dark = $event === 'dark'"
              />
            </div>
          </div>
        </div>

        <div class="gen" :class="{ open: showGenerator }">
          <button type="button" class="gen-toggle" :aria-expanded="showGenerator" @click="showGenerator = !showGenerator">
            <Wand2 :size="16" />
            <span>Generate from 3 colours</span>
            <ChevronDown :size="16" class="chev" />
          </button>
          <div v-if="showGenerator" class="gen-body">
            <p class="muted gen-hint">Pick a background, text and accent — every other token is derived and contrast-checked.</p>
            <div class="gen-seeds">
              <label v-for="k in (['bg', 'text', 'accent'] as const)" :key="k" class="seed">
                <span class="seed-swatch" :style="{ background: seeds[k] }">
                  <input v-model="seeds[k]" type="color" :aria-label="`Seed ${k}`" />
                </span>
                <span class="seed-label">{{ k === 'bg' ? 'Background' : k === 'text' ? 'Text' : 'Accent' }}</span>
                <code>{{ seeds[k] }}</code>
              </label>
            </div>
            <button type="button" class="btn btn-primary btn-sm" @click="generate"><Wand2 :size="14" /> Generate palette</button>
          </div>
        </div>

        <section v-for="g in PALETTE_GROUPS" :key="g.label" class="group">
          <h3 class="eyebrow">{{ g.label }}</h3>
          <div class="tokens">
            <div v-for="t in g.keys" :key="t.key" class="token">
              <label class="tok-swatch" :style="{ '--c': draft.palette[t.key] }" :title="`Pick ${t.label}`">
                <input
                  type="color"
                  :aria-label="t.label"
                  :value="hexOf(draft.palette[t.key])"
                  @input="onPicker(t.key, ($event.target as HTMLInputElement).value)"
                />
              </label>
              <div class="tok-text">
                <span class="tok-label">{{ t.label }}</span>
                <span class="tok-hint">{{ t.hint }}</span>
              </div>
              <input
                class="input tok-input"
                :class="{ invalid: !isValidColor(textDrafts[t.key] ?? '') }"
                :value="textDrafts[t.key]"
                spellcheck="false"
                :aria-label="`${t.label} value`"
                @input="onText(t.key, ($event.target as HTMLInputElement).value)"
                @blur="textDrafts[t.key] = draft.palette[t.key]"
              />
              <span
                v-if="ratioFor(t.key) !== null"
                class="tok-ratio"
                :class="wcagGrade(ratioFor(t.key)!).replace(' ', '-').toLowerCase()"
                :title="`Contrast ${ratioFor(t.key)!.toFixed(2)}:1`"
              >
                {{ ratioFor(t.key)!.toFixed(1) }}
              </span>
            </div>
          </div>
        </section>

        <section class="group">
          <h3 class="eyebrow">Bundled fonts (optional)</h3>
          <div class="ed-basics-row">
            <label class="field grow">
              <span class="field-label">Interface font</span>
              <select class="select" :value="draft.ui_font ?? ''" @change="setFont('ui_font', ($event.target as HTMLSelectElement).value)">
                <option v-for="f in fontOptions" :key="f.id" :value="f.id">{{ f.name }}</option>
              </select>
            </label>
            <label class="field grow">
              <span class="field-label">Reading font</span>
              <select class="select" :value="draft.reading_font ?? ''" @change="setFont('reading_font', ($event.target as HTMLSelectElement).value)">
                <option v-for="f in fontOptions" :key="f.id" :value="f.id">{{ f.name }}</option>
              </select>
            </label>
          </div>
        </section>
      </div>

      <aside class="ed-side">
        <div class="ed-preview">
          <ThemeMini
            :palette="draft.palette"
            :reading-font="draft.reading_font ?? session.appearance.reading_font"
            :ui-font="draft.ui_font ?? session.appearance.ui_font"
            :headline="draft.name || 'Untitled theme'"
            large
          />
        </div>
        <div class="report" :class="{ ok: !issues.length }">
          <template v-if="!issues.length">
            <CheckCircle2 :size="16" />
            <span>All text passes WCAG AA contrast.</span>
          </template>
          <template v-else>
            <AlertTriangle :size="16" />
            <div>
              <strong>Low contrast</strong>
              <ul>
                <li v-for="i in issues" :key="i.pair">{{ i.pair }} — {{ i.ratio }}:1 (needs {{ i.min }})</li>
              </ul>
            </div>
          </template>
        </div>
      </aside>
    </div>

    <template #footer>
      <button type="button" class="btn btn-ghost" @click="emit('close')">Cancel</button>
      <button type="button" class="btn btn-primary" :disabled="!canSave" @click="save">{{ isNew ? 'Create theme' : 'Save changes' }}</button>
    </template>
  </BaseModal>
</template>

<style scoped>
.editor { display: grid; gap: var(--space-5); }
.ed-main { display: flex; flex-direction: column; gap: var(--space-4); min-width: 0; }
.ed-side { display: flex; flex-direction: column; gap: var(--space-3); order: -1; }
@media (min-width: 760px) {
  .editor { grid-template-columns: minmax(0, 1fr) 260px; }
  .ed-side { order: 0; position: sticky; top: 0; align-self: start; }
}
.ed-preview {
  border-radius: var(--radius-md);
  overflow: hidden;
  box-shadow: 0 0 0 1px var(--border-strong), var(--shadow-md);
}
.ed-basics { display: flex; flex-direction: column; gap: var(--space-3); }
.ed-basics-row { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: flex-end; }
.field { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.field.grow { flex: 1 1 180px; }
.field-label { font-size: var(--fs-xs); font-weight: 600; color: var(--text-2); }

.gen { border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--surface-2); overflow: hidden; }
.gen-toggle {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  width: 100%;
  min-height: 44px;
  padding: 0 var(--space-3);
  border: none;
  background: none;
  font-weight: 600;
  cursor: pointer;
  color: var(--text);
}
.gen-toggle svg:first-child { color: var(--accent); }
.chev { margin-left: auto; color: var(--text-3); transition: transform var(--dur) var(--ease); }
.gen.open .chev { transform: rotate(180deg); }
.gen-body { display: flex; flex-direction: column; gap: var(--space-3); align-items: flex-start; padding: 0 var(--space-3) var(--space-3); }
.gen-hint { margin: 0; font-size: var(--fs-sm); }
.gen-seeds { display: flex; flex-wrap: wrap; gap: var(--space-3); }
.seed { display: grid; grid-template-columns: auto auto; grid-template-rows: auto auto; column-gap: var(--space-2); align-items: center; cursor: pointer; }
.seed-swatch {
  grid-row: span 2;
  position: relative;
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  box-shadow: inset 0 0 0 1px var(--border-strong);
  overflow: hidden;
}
.seed-swatch input, .tok-swatch input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; border: none; padding: 0; }
.seed-label { font-size: var(--fs-sm); font-weight: 600; }
.seed code { font-family: var(--font-mono); font-size: var(--fs-xs); color: var(--text-3); }

.group { display: flex; flex-direction: column; gap: var(--space-2); }
.group .eyebrow { margin: 0; }
.tokens { display: flex; flex-direction: column; border: 1px solid var(--border); border-radius: var(--radius-md); overflow: hidden; }
.token {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) minmax(96px, 150px) 40px;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-top: 1px solid var(--border);
  background: var(--surface);
}
.token:first-child { border-top: none; }
.tok-swatch {
  position: relative;
  width: 34px;
  height: 34px;
  border-radius: var(--radius-sm);
  background:
    linear-gradient(var(--c), var(--c)),
    repeating-conic-gradient(var(--surface-hover) 0 25%, var(--surface) 0 50%) 0 0 / 10px 10px;
  box-shadow: inset 0 0 0 1px var(--border-strong);
  overflow: hidden;
  cursor: pointer;
}
.tok-swatch:focus-within { box-shadow: var(--focus-ring); }
.tok-text { display: flex; flex-direction: column; min-width: 0; }
.tok-label { font-size: var(--fs-sm); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tok-hint { font-size: var(--fs-xs); color: var(--text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tok-input { min-height: 34px; font-family: var(--font-mono); font-size: var(--fs-xs); padding: 0 var(--space-2); }
.tok-input.invalid { border-color: var(--danger); }
.tok-ratio {
  justify-self: end;
  min-width: 36px;
  padding: 2px 6px;
  border-radius: 99px;
  text-align: center;
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  background: var(--surface-2);
  color: var(--text-2);
  border: 1px solid var(--border);
}
.tok-ratio.aaa, .tok-ratio.aa { color: var(--success); border-color: color-mix(in oklab, var(--success) 35%, transparent); }
.tok-ratio.aa-large { color: var(--warning); border-color: color-mix(in oklab, var(--warning) 35%, transparent); }
.tok-ratio.fail { color: var(--danger); border-color: color-mix(in oklab, var(--danger) 35%, transparent); }
@media (max-width: 520px) {
  .token { grid-template-columns: auto minmax(0, 1fr) 40px; }
  .tok-input { grid-column: 2 / 4; grid-row: 2; }
  .tok-hint { display: none; }
}

.report {
  display: flex;
  gap: var(--space-2);
  align-items: flex-start;
  padding: var(--space-3);
  border-radius: var(--radius-md);
  font-size: var(--fs-sm);
  background: color-mix(in oklab, var(--warning) 10%, var(--surface));
  border: 1px solid color-mix(in oklab, var(--warning) 30%, transparent);
  color: var(--text);
}
.report svg { flex: none; color: var(--warning); margin-top: 2px; }
.report.ok { background: color-mix(in oklab, var(--success) 9%, var(--surface)); border-color: color-mix(in oklab, var(--success) 28%, transparent); }
.report.ok svg { color: var(--success); }
.report ul { margin: 4px 0 0; padding-left: 16px; color: var(--text-2); font-size: var(--fs-xs); }
</style>
