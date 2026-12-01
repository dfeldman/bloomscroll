<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Copy, Download, FileUp, Upload } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import type { CustomTheme } from '@/api/types'
import { useUiStore } from '@/stores/ui'
import { parseThemeJson, slugify, themeToJson } from '@/theme'
import ThemeMini from './ThemeMini.vue'

const props = defineProps<{ open: boolean; mode: 'import' | 'export'; theme?: CustomTheme | null }>()
const emit = defineEmits<{ close: []; import: [CustomTheme] }>()
const ui = useUiStore()

const text = ref('')
const error = ref<string | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)

watch(
  () => [props.open, props.mode, props.theme] as const,
  ([open, mode, t]) => {
    if (!open) return
    error.value = null
    text.value = mode === 'export' && t ? themeToJson(t) : ''
  },
  { immediate: true },
)

const parsed = computed<CustomTheme | null>(() => {
  if (props.mode !== 'import' || !text.value.trim()) return null
  try {
    return parseThemeJson(text.value)
  } catch {
    return null
  }
})

async function copy() {
  try {
    await navigator.clipboard.writeText(text.value)
    ui.toast('Theme JSON copied', 'success')
  } catch {
    ui.toast('Couldn’t access the clipboard — select the text and copy it', 'error')
  }
}

function download() {
  if (!props.theme) return
  const blob = new Blob([text.value], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${slugify(props.theme.name)}.bloomscroll-theme.json`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function onFile(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  if (f.size > 200_000) {
    error.value = 'That file is too large to be a theme.'
    return
  }
  text.value = await f.text()
  error.value = null
  ;(e.target as HTMLInputElement).value = ''
}

function doImport() {
  try {
    emit('import', parseThemeJson(text.value))
  } catch (e) {
    error.value = (e as Error).message
  }
}
</script>

<template>
  <BaseModal :open="open" :title="mode === 'import' ? 'Import a theme' : `Export “${theme?.name ?? ''}”`" size="md" @close="emit('close')">
    <div class="io">
      <p class="muted intro">
        <template v-if="mode === 'import'">Paste theme JSON below or choose a <code>.json</code> file. Missing colours are generated for you.</template>
        <template v-else>Share this JSON with friends or keep it as a backup. Import it on any BloomScroll.</template>
      </p>
      <div v-if="mode === 'import'" class="io-row">
        <button type="button" class="btn btn-sm" @click="fileInput?.click()"><FileUp :size="14" /> Choose file…</button>
        <input ref="fileInput" type="file" accept="application/json,.json" class="sr-only" @change="onFile" />
      </div>
      <textarea
        v-model="text"
        class="input code"
        :readonly="mode === 'export'"
        spellcheck="false"
        rows="12"
        :placeholder="'{\n  &quot;name&quot;: &quot;My theme&quot;,\n  &quot;dark&quot;: false,\n  &quot;palette&quot;: { &quot;bg&quot;: &quot;#ffffff&quot;, &quot;text&quot;: &quot;#111111&quot;, &quot;accent&quot;: &quot;#e8590c&quot; }\n}'"
        @focus="mode === 'export' && ($event.target as HTMLTextAreaElement).select()"
      />
      <p v-if="error" class="err" role="alert">{{ error }}</p>
      <div v-if="parsed" class="io-preview">
        <div class="io-mini"><ThemeMini :palette="parsed.palette" :headline="parsed.name" /></div>
        <div>
          <strong>{{ parsed.name }}</strong>
          <div class="muted">{{ parsed.dark ? 'Dark' : 'Light' }} theme · ready to import</div>
        </div>
      </div>
    </div>
    <template #footer>
      <template v-if="mode === 'export'">
        <button type="button" class="btn" @click="copy"><Copy :size="16" /> Copy</button>
        <button type="button" class="btn btn-primary" @click="download"><Download :size="16" /> Download</button>
      </template>
      <template v-else>
        <button type="button" class="btn btn-ghost" @click="emit('close')">Cancel</button>
        <button type="button" class="btn btn-primary" :disabled="!text.trim()" @click="doImport"><Upload :size="16" /> Import theme</button>
      </template>
    </template>
  </BaseModal>
</template>

<style scoped>
.io { display: flex; flex-direction: column; gap: var(--space-3); }
.intro { margin: 0; font-size: var(--fs-sm); }
.intro code { font-family: var(--font-mono); font-size: 0.9em; }
.code { font-family: var(--font-mono); font-size: var(--fs-xs); line-height: 1.5; min-height: 200px; white-space: pre; }
.err { margin: 0; color: var(--danger); font-size: var(--fs-sm); }
.io-row { display: flex; gap: var(--space-2); }
.io-preview { display: flex; align-items: center; gap: var(--space-3); padding: var(--space-3); border-radius: var(--radius-md); background: var(--surface-2); border: 1px solid var(--border); font-size: var(--fs-sm); }
.io-mini { width: 120px; flex: none; border-radius: var(--radius-sm); overflow: hidden; box-shadow: 0 0 0 1px var(--border-strong); }
</style>
