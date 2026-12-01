<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Brush,
  Copy,
  Download,
  Layers,
  Moon,
  Palette,
  Pencil,
  Plus,
  Sparkles,
  Sun,
  Trash2,
  Type,
  Upload,
} from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import RangeSlider from '@/components/ui/RangeSlider.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import type { AppearanceSettings, BuiltinFontId, CustomTheme, Density, RadiusStyle } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import {
  allThemes,
  builtinThemes,
  computeAppearance,
  customToDef,
  FONTS,
  newThemeId,
  resolveTheme,
  systemPrefersDark,
  type ThemeDef,
} from '@/theme'
import AccentPicker from './AccentPicker.vue'
import CustomThemeEditor from './CustomThemeEditor.vue'
import FontPicker from './FontPicker.vue'
import LivePreview from './LivePreview.vue'
import SettingRow from './SettingRow.vue'
import SettingsCard from './SettingsCard.vue'
import ThemeCard from './ThemeCard.vue'
import ThemeIOModal from './ThemeIOModal.vue'
import ThemeMini from './ThemeMini.vue'
import { cloneJson, saveSettings, saveSettingsDebounced } from './save'

const session = useSessionStore()
const ui = useUiStore()
const a = computed(() => session.appearance)

function patch(p: Partial<AppearanceSettings>) {
  return saveSettings({ appearance: p })
}
function patchLive(key: string, p: Partial<AppearanceSettings>) {
  saveSettingsDebounced(`appearance.${key}`, { appearance: p })
}

// ---------------------------------------------------------------- themes
const customDefs = computed(() => (a.value.custom_themes ?? []).map(customToDef))
const autoLight = computed(() => resolveTheme('auto', a.value, false))
const autoDark = computed(() => resolveTheme('auto', a.value, true))
const effective = computed(() => resolveTheme(a.value.theme, a.value))
const lightChoices = computed(() => allThemes(a.value).filter((t) => !t.dark || t.id === a.value.auto_light))
const darkChoices = computed(() => allThemes(a.value).filter((t) => t.dark || t.id === a.value.auto_dark))

function selectTheme(id: string) {
  if (id !== a.value.theme) void patch({ theme: id })
}

/** Built-in theme's suggested fonts that differ from the user's current fonts. */
const suggestion = computed(() => {
  const t = effective.value
  if (t.custom) return null
  const ui = t.ui_font && t.ui_font !== a.value.ui_font ? t.ui_font : null
  const reading = t.reading_font && t.reading_font !== a.value.reading_font ? t.reading_font : null
  if (!ui && !reading) return null
  return { theme: t, ui, reading }
})
function applySuggestion() {
  const s = suggestion.value
  if (!s) return
  const p: Partial<AppearanceSettings> = {}
  if (s.ui) p.ui_font = s.ui
  if (s.reading) p.reading_font = s.reading
  void patch(p)
}
const suggestionText = computed(() => {
  const s = suggestion.value
  if (!s) return ''
  const names = [s.ui && `${FONTS[s.ui].name} for the interface`, s.reading && `${FONTS[s.reading].name} for reading`].filter(Boolean)
  return names.join(' and ')
})

// ---------------------------------------------------------------- custom themes
const editorOpen = ref(false)
const editorTheme = ref<CustomTheme | null>(null)
const editorIsNew = ref(false)
const ioOpen = ref(false)
const ioMode = ref<'import' | 'export'>('import')
const ioTheme = ref<CustomTheme | null>(null)
const deleting = ref<CustomTheme | null>(null)

function createTheme(base?: ThemeDef) {
  const b = base ?? effective.value
  const palette = base ? b.palette : computeAppearance(a.value).palette
  editorTheme.value = { id: newThemeId(), name: `${b.name} Remix`, dark: b.dark, palette: { ...palette } }
  editorIsNew.value = true
  editorOpen.value = true
}
function editTheme(t: CustomTheme) {
  editorTheme.value = t
  editorIsNew.value = false
  editorOpen.value = true
}
function saveCustom(list: CustomTheme[], extra: Partial<AppearanceSettings> = {}) {
  return patch({ custom_themes: list, ...extra })
}
function onEditorSave(t: CustomTheme) {
  const list = [...(a.value.custom_themes ?? [])]
  const i = list.findIndex((x) => x.id === t.id)
  if (i >= 0) list[i] = t
  else list.push(t)
  void saveCustom(list, editorIsNew.value ? { theme: t.id } : {})
  editorOpen.value = false
  ui.toast(editorIsNew.value ? `Created “${t.name}”` : `Saved “${t.name}”`, 'success')
}
function duplicate(t: CustomTheme) {
  const copy: CustomTheme = { ...cloneJson(t), id: newThemeId(), name: `${t.name} copy` }
  void saveCustom([...(a.value.custom_themes ?? []), copy])
}
function confirmDelete() {
  const t = deleting.value
  if (!t) return
  const list = (a.value.custom_themes ?? []).filter((x) => x.id !== t.id)
  const extra: Partial<AppearanceSettings> = {}
  if (a.value.theme === t.id) extra.theme = 'auto'
  if (a.value.auto_light === t.id) extra.auto_light = 'daylight'
  if (a.value.auto_dark === t.id) extra.auto_dark = 'midnight'
  void saveCustom(list, extra)
  deleting.value = null
  ui.toast(`Deleted “${t.name}”`, 'info')
}
function openExport(t: CustomTheme) {
  ioMode.value = 'export'
  ioTheme.value = t
  ioOpen.value = true
}
function openImport() {
  ioMode.value = 'import'
  ioTheme.value = null
  ioOpen.value = true
}
function onImport(t: CustomTheme) {
  void saveCustom([...(a.value.custom_themes ?? []), t], { theme: t.id })
  ioOpen.value = false
  ui.toast(`Imported “${t.name}”`, 'success')
}

// ---------------------------------------------------------------- typography & layout
const densityOptions: { value: Density; label: string }[] = [
  { value: 'compact', label: 'Compact' },
  { value: 'comfortable', label: 'Comfy' },
  { value: 'spacious', label: 'Spacious' },
]
const radiusOptions: { value: RadiusStyle; label: string }[] = [
  { value: 'sharp', label: 'Sharp' },
  { value: 'soft', label: 'Soft' },
  { value: 'round', label: 'Round' },
]
const effectiveAccent = computed(() => effective.value.palette.accent)
</script>

<template>
  <div class="appearance">
    <div class="area-themes stack-lg">
      <SettingsCard :icon="Palette" title="Theme" description="Pick a look. Auto follows your device’s light and dark mode.">
        <template #actions>
          <button type="button" class="btn btn-sm" @click="createTheme()"><Plus :size="14" /> New theme</button>
        </template>
        <div class="gallery" role="radiogroup" aria-label="Theme">
          <ThemeCard
            name="Auto"
            :description="`${autoLight.name} / ${autoDark.name}`"
            :palette="autoLight.palette"
            :split-palette="autoDark.palette"
            :selected="a.theme === 'auto'"
            :reading-font="FONTS[a.reading_font]?.id"
            :badge="a.theme === 'auto' ? (systemPrefersDark ? 'Dark now' : 'Light now') : undefined"
            @select="selectTheme('auto')"
          />
          <ThemeCard
            v-for="t in builtinThemes"
            :key="t.id"
            :name="t.name"
            :description="t.description"
            :palette="t.palette"
            :dark="t.dark"
            :reading-font="t.reading_font ?? a.reading_font"
            :selected="a.theme === t.id"
            @select="selectTheme(t.id)"
          />
          <ThemeCard
            v-for="t in customDefs"
            :key="t.id"
            :name="t.name"
            description="Custom"
            :palette="t.palette"
            :dark="t.dark"
            :reading-font="t.reading_font ?? a.reading_font"
            :selected="a.theme === t.id"
            badge="Custom"
            @select="selectTheme(t.id)"
          />
        </div>

        <Transition name="fade">
          <div v-if="suggestion" class="suggest">
            <Sparkles :size="16" />
            <span><strong>{{ suggestion.theme.name }}</strong> pairs beautifully with {{ suggestionText }}.</span>
            <button type="button" class="btn btn-sm" @click="applySuggestion">Use theme fonts</button>
          </div>
        </Transition>

        <div class="auto-pair">
          <div class="auto-col">
            <span class="auto-label"><Sun :size="14" /> In light mode, Auto uses</span>
            <div class="chips-scroll" role="radiogroup" aria-label="Auto light theme">
              <button
                v-for="t in lightChoices"
                :key="t.id"
                type="button"
                role="radio"
                class="t-chip"
                :class="{ active: a.auto_light === t.id }"
                :aria-checked="a.auto_light === t.id"
                @click="patch({ auto_light: t.id })"
              >
                <span class="t-swatch" :style="{ '--sb': t.palette.bg, '--sa': t.palette.accent, '--st': t.palette.text }" />
                {{ t.name }}
              </button>
            </div>
          </div>
          <div class="auto-col">
            <span class="auto-label"><Moon :size="14" /> In dark mode, Auto uses</span>
            <div class="chips-scroll" role="radiogroup" aria-label="Auto dark theme">
              <button
                v-for="t in darkChoices"
                :key="t.id"
                type="button"
                role="radio"
                class="t-chip"
                :class="{ active: a.auto_dark === t.id }"
                :aria-checked="a.auto_dark === t.id"
                @click="patch({ auto_dark: t.id })"
              >
                <span class="t-swatch" :style="{ '--sb': t.palette.bg, '--sa': t.palette.accent, '--st': t.palette.text }" />
                {{ t.name }}
              </button>
            </div>
          </div>
        </div>
      </SettingsCard>

      <SettingsCard :icon="Brush" title="Accent colour" description="Tints unread dots, buttons, links and progress. Text on it stays legible automatically.">
        <AccentPicker
          :model-value="a.accent"
          :theme-accent="effectiveAccent"
          @input="patchLive('accent', { accent: $event })"
          @update:model-value="patch({ accent: $event })"
        />
      </SettingsCard>
    </div>

    <div class="area-preview">
      <LivePreview />
    </div>

    <div class="area-rest stack-lg">
      <SettingsCard :icon="Type" title="Typography" description="Choose faces for the interface and for reading, then tune the rhythm.">
        <div class="stack">
          <div class="sub">
            <h3 class="sub-title">Interface font</h3>
            <FontPicker :model-value="a.ui_font" label="Interface font" @update:model-value="patch({ ui_font: $event as BuiltinFontId })" />
          </div>
          <div class="sub">
            <h3 class="sub-title">Reading font</h3>
            <FontPicker :model-value="a.reading_font" label="Reading font" @update:model-value="patch({ reading_font: $event as BuiltinFontId })" />
          </div>
          <div class="sliders">
            <RangeSlider
              :model-value="a.font_scale"
              :min="0.85"
              :max="1.4"
              :step="0.05"
              label="Text size"
              :ticks="[1]"
              :format="(v: number) => `${Math.round(v * 100)}%`"
              @update:model-value="patchLive('font_scale', { font_scale: Math.round($event * 100) / 100 })"
            />
            <RangeSlider
              :model-value="a.reading_width"
              :min="52"
              :max="90"
              :step="1"
              label="Reading width"
              :ticks="[68]"
              :format="(v: number) => `${v} characters`"
              @update:model-value="patchLive('reading_width', { reading_width: $event })"
            />
            <RangeSlider
              :model-value="a.line_height"
              :min="1.3"
              :max="2.0"
              :step="0.05"
              label="Line spacing"
              :ticks="[1.65]"
              :format="(v: number) => v.toFixed(2)"
              @update:model-value="patchLive('line_height', { line_height: Math.round($event * 100) / 100 })"
            />
          </div>
        </div>
      </SettingsCard>

      <SettingsCard :icon="Layers" title="Layout & motion">
        <SettingRow label="Density" description="How much breathing room lists and cards get.">
          <SegmentedControl :model-value="a.density" :options="densityOptions" size="sm" aria-label="Density" @update:model-value="patch({ density: $event })" />
        </SettingRow>
        <SettingRow label="Corners" description="Shape of cards, buttons and artwork.">
          <SegmentedControl :model-value="a.radius" :options="radiusOptions" size="sm" aria-label="Corner radius" @update:model-value="patch({ radius: $event })" />
        </SettingRow>
        <SettingRow label="Reduce motion" description="Turn off animations and transitions.">
          <ToggleSwitch :model-value="a.reduce_motion" aria-label="Reduce motion" @update:model-value="patch({ reduce_motion: $event })" />
        </SettingRow>
        <SettingRow label="Tint with artwork" description="Wash headers and the player in colours from feed artwork.">
          <ToggleSwitch :model-value="a.tint_with_artwork" aria-label="Tint with artwork" @update:model-value="patch({ tint_with_artwork: $event })" />
        </SettingRow>
      </SettingsCard>

      <SettingsCard :icon="Palette" title="Your themes" description="Build your own palette, or import one someone shared.">
        <template #actions>
          <button type="button" class="btn btn-sm" @click="openImport"><Upload :size="14" /> Import</button>
          <button type="button" class="btn btn-sm btn-primary" @click="createTheme()"><Plus :size="14" /> Create</button>
        </template>
        <div v-if="!a.custom_themes?.length" class="empty-custom">
          <div class="empty-minis">
            <div v-for="t in builtinThemes.slice(0, 3)" :key="t.id" class="empty-mini"><ThemeMini :palette="t.palette" /></div>
          </div>
          <p class="muted">No custom themes yet. Start from the current theme, or generate one from three colours.</p>
        </div>
        <ul v-else class="custom-list">
          <li v-for="t in a.custom_themes" :key="t.id" class="custom-row" :class="{ active: a.theme === t.id }">
            <button type="button" class="custom-pick" :aria-label="`Use ${t.name}`" @click="selectTheme(t.id)">
              <span class="custom-mini"><ThemeMini :palette="t.palette" /></span>
              <span class="custom-text">
                <span class="custom-name">{{ t.name }}</span>
                <span class="muted">{{ t.dark ? 'Dark' : 'Light' }}{{ a.theme === t.id ? ' · In use' : '' }}</span>
              </span>
            </button>
            <div class="custom-actions">
              <button type="button" class="icon-btn" title="Edit" aria-label="Edit theme" @click="editTheme(t)"><Pencil :size="16" /></button>
              <button type="button" class="icon-btn" title="Duplicate" aria-label="Duplicate theme" @click="duplicate(t)"><Copy :size="16" /></button>
              <button type="button" class="icon-btn" title="Export" aria-label="Export theme" @click="openExport(t)"><Download :size="16" /></button>
              <button type="button" class="icon-btn danger" title="Delete" aria-label="Delete theme" @click="deleting = t"><Trash2 :size="16" /></button>
            </div>
          </li>
        </ul>
      </SettingsCard>
    </div>

    <CustomThemeEditor :open="editorOpen" :theme="editorTheme" :is-new="editorIsNew" @close="editorOpen = false" @save="onEditorSave" />
    <ThemeIOModal :open="ioOpen" :mode="ioMode" :theme="ioTheme" @close="ioOpen = false" @import="onImport" />
    <BaseModal :open="!!deleting" title="Delete theme?" size="sm" @close="deleting = null">
      <p class="confirm-text">“{{ deleting?.name }}” will be removed. Export it first if you might want it back.</p>
      <template #footer>
        <button type="button" class="btn btn-ghost" @click="deleting = null">Cancel</button>
        <button type="button" class="btn btn-danger" @click="confirmDelete"><Trash2 :size="16" /> Delete</button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.appearance {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: 'themes' 'preview' 'rest';
  gap: var(--space-4);
}
@container settings (min-width: 1150px) {
  .appearance {
    grid-template-columns: minmax(0, 1fr) 340px;
    grid-template-areas: 'themes preview' 'rest preview';
    align-items: start;
  }
  .area-preview { position: sticky; top: calc(var(--header-height) + var(--space-4)); }
}
.area-themes { grid-area: themes; }
.area-preview { grid-area: preview; }
.area-rest { grid-area: rest; }
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); min-width: 0; }

.gallery {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(138px, 1fr));
  gap: var(--space-4) var(--space-3);
  padding: var(--space-2) 2px;
}
@container settings (min-width: 600px) {
  .gallery { grid-template-columns: repeat(auto-fill, minmax(168px, 1fr)); }
}

.suggest {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  margin-top: var(--space-4);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--accent-softer);
  border: 1px solid var(--accent-soft);
  font-size: var(--fs-sm);
  color: var(--text-2);
}
.suggest > svg { color: var(--accent); flex: none; }
.suggest > span { flex: 1 1 200px; }
.suggest strong { color: var(--text); }

.auto-pair {
  display: grid;
  gap: var(--space-3);
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--border);
}
@container settings (min-width: 1000px) {
  .auto-pair { grid-template-columns: 1fr 1fr; }
}
.auto-col { display: flex; flex-direction: column; gap: var(--space-2); min-width: 0; }
.auto-label { display: inline-flex; align-items: center; gap: 6px; font-size: var(--fs-sm); font-weight: 600; color: var(--text-2); }
.chips-scroll {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding: 2px 2px 6px;
  scrollbar-width: thin;
  mask-image: linear-gradient(90deg, #000 calc(100% - 24px), transparent);
}
.t-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex: none;
  height: 36px;
  padding: 0 12px 0 6px;
  border: 1px solid var(--border);
  border-radius: 99px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}
.t-chip:hover { border-color: var(--border-strong); color: var(--text); }
.t-chip.active { border-color: var(--accent); background: var(--accent-softer); color: var(--text); box-shadow: inset 0 0 0 1px var(--accent); }
.t-swatch {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--sb) 0 55%, var(--sa) 55% 100%);
  box-shadow: inset 0 0 0 1px var(--border-strong);
}

.sub { display: flex; flex-direction: column; gap: var(--space-2); }
.sub-title { margin: 0; font-size: var(--fs-sm); font-weight: 600; color: var(--text-2); }
.sliders {
  display: grid;
  gap: var(--space-4);
  margin-top: var(--space-2);
  padding-top: var(--space-4);
  border-top: 1px solid var(--border);
}
@container settings (min-width: 1000px) {
  .sliders { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}

.empty-custom { display: flex; flex-direction: column; align-items: center; gap: var(--space-3); padding: var(--space-4) 0 var(--space-2); text-align: center; }
.empty-custom p { margin: 0; max-width: 42ch; font-size: var(--fs-sm); }
.empty-minis { display: flex; }
.empty-mini {
  width: 92px;
  border-radius: var(--radius-sm);
  overflow: hidden;
  box-shadow: 0 0 0 1px var(--border-strong), var(--shadow-md);
}
.empty-mini:nth-child(1) { transform: rotate(-8deg) translate(14px, 6px); }
.empty-mini:nth-child(2) { z-index: 1; }
.empty-mini:nth-child(3) { transform: rotate(8deg) translate(-14px, 6px); }

.custom-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--space-2); }
.custom-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  flex-wrap: wrap;
}
.custom-row.active { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
.custom-pick {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex: 1 1 200px;
  min-width: 0;
  padding: 0;
  border: none;
  background: none;
  text-align: left;
  cursor: pointer;
  color: var(--text);
}
.custom-mini { width: 76px; flex: none; border-radius: var(--radius-sm); overflow: hidden; box-shadow: 0 0 0 1px var(--border-strong); }
.custom-text { display: flex; flex-direction: column; min-width: 0; font-size: var(--fs-xs); }
.custom-name { font-size: var(--fs-md); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.custom-actions { display: flex; gap: 2px; margin-left: auto; }
.icon-btn.danger:hover { color: var(--danger); }
.confirm-text { margin: 0; color: var(--text-2); }
.fade-enter-active, .fade-leave-active { transition: opacity var(--dur) var(--ease); }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
