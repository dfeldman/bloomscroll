<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Plug,
  RefreshCw,
  ServerCrash,
  Sparkles,
  Tags,
  XCircle,
  Zap,
} from 'lucide-vue-next'
import EmptyState from '@/components/ui/EmptyState.vue'
import RangeSlider from '@/components/ui/RangeSlider.vue'
import Spinner from '@/components/ui/Spinner.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { api } from '@/api/client'
import type { AiStatus, AiTestResult } from '@/api/types'
import { useUiStore } from '@/stores/ui'
import SettingRow from './SettingRow.vue'
import SettingsCard from './SettingsCard.vue'
import { formatNumber } from './save'
import { refreshAiStatus } from '@/composables/useAiStatus'
import { loadSystemSettings, patchSystem, patchSystemDebounced, systemError, systemLoading, systemSettings } from './systemSettings'

const ui = useUiStore()
const s = computed(() => systemSettings.value)

const PRESETS = [
  { name: 'OpenRouter', url: 'https://openrouter.ai/api/v1', hint: 'Hundreds of models, one key' },
  { name: 'OpenAI', url: 'https://api.openai.com/v1', hint: 'GPT models' },
  { name: 'Ollama', url: 'http://localhost:11434/v1', hint: 'Local, private' },
  { name: 'LM Studio', url: 'http://localhost:1234/v1', hint: 'Local, private' },
]
const MODEL_SUGGESTIONS = [
  'anthropic/claude-haiku-5.5',
  'anthropic/claude-sonnet-4.5',
  'openai/gpt-4o-mini',
  'google/gemini-2.0-flash-001',
  'meta-llama/llama-3.1-8b-instruct',
  'mistralai/mistral-small',
  'gpt-4o-mini',
  'llama3.2',
  'qwen2.5:7b',
]

const baseUrl = ref('')
const model = ref('')
const keyDraft = ref('')
const keyOriginal = ref('')
const showKey = ref(false)
const status = ref<AiStatus | null>(null)
const testing = ref(false)
const testResult = ref<AiTestResult | null>(null)
const backlogBusy = ref(false)

watch(
  s,
  (v) => {
    if (!v) return
    baseUrl.value = v.ai_base_url
    model.value = v.ai_model
    if (keyDraft.value === keyOriginal.value) keyDraft.value = v.ai_api_key
    keyOriginal.value = v.ai_api_key
  },
  { immediate: true },
)

async function loadStatus() {
  try {
    status.value = await api.ai.status()
    refreshAiStatus() // keep the app-wide flag (reader "Summarize" button) in sync
  } catch {
    status.value = null
  }
}

onMounted(() => {
  void loadSystemSettings(true)
  void loadStatus()
})

const keyChanged = computed(() => keyDraft.value !== keyOriginal.value && !keyDraft.value.startsWith('••••'))

async function commitBaseUrl() {
  const v = baseUrl.value.trim()
  if (s.value && v && v !== s.value.ai_base_url) {
    await patchSystem({ ai_base_url: v })
    void loadStatus()
  }
}
async function usePreset(url: string) {
  baseUrl.value = url
  await commitBaseUrl()
}
async function commitModel() {
  const v = model.value.trim()
  if (s.value && v && v !== s.value.ai_model) {
    await patchSystem({ ai_model: v })
    void loadStatus()
  }
}
async function commitKey() {
  if (!keyChanged.value) return
  const ok = await patchSystem({ ai_api_key: keyDraft.value.trim() })
  if (ok) {
    keyOriginal.value = systemSettings.value?.ai_api_key ?? ''
    keyDraft.value = keyOriginal.value
    showKey.value = false
    void loadStatus()
  }
}
async function clearKey() {
  keyDraft.value = ''
  const ok = await patchSystem({ ai_api_key: '' })
  if (ok) {
    keyOriginal.value = ''
    void loadStatus()
  }
}

async function test() {
  testing.value = true
  testResult.value = null
  try {
    const body: { base_url?: string; api_key?: string; model?: string } = {}
    if (baseUrl.value.trim()) body.base_url = baseUrl.value.trim()
    if (model.value.trim()) body.model = model.value.trim()
    if (keyChanged.value) body.api_key = keyDraft.value.trim()
    testResult.value = await api.ai.test(body)
  } catch (e) {
    testResult.value = { ok: false, model: model.value, message: (e as Error).message || 'Request failed', latency_ms: 0 }
  } finally {
    testing.value = false
  }
}

async function tagBacklog() {
  backlogBusy.value = true
  try {
    const r = await api.ai.tagBacklog(50)
    ui.toast(r.queued ? `Tagging ${r.queued} recent item${r.queued === 1 ? '' : 's'} in the background` : 'Nothing left to tag', 'success')
    setTimeout(loadStatus, 2500)
  } catch (e) {
    ui.toast((e as Error).message || 'Could not queue tagging', 'error')
  } finally {
    backlogBusy.value = false
  }
}

async function toggleEnabled(v: boolean) {
  await patchSystem({ ai_enabled: v })
  void loadStatus()
}
</script>

<template>
  <div class="stack-lg">
    <div v-if="systemLoading && !s" class="center card"><Spinner :size="22" /></div>
    <EmptyState v-else-if="systemError && !s" :icon="ServerCrash" title="Couldn’t load AI settings" :message="systemError">
      <button type="button" class="btn btn-sm" @click="loadSystemSettings(true)"><RefreshCw :size="14" /> Try again</button>
    </EmptyState>

    <template v-else-if="s">
      <section class="hero" :class="{ on: s.ai_enabled }">
        <span class="hero-icon"><Sparkles :size="22" /></span>
        <div class="hero-text">
          <h2>AI assistance</h2>
          <p>Auto-tag articles, write short summaries and suggest collections, using any OpenAI-compatible endpoint — including fully local models.</p>
        </div>
        <ToggleSwitch :model-value="s.ai_enabled" aria-label="Enable AI features" @update:model-value="toggleEnabled" />
      </section>

      <SettingsCard :icon="Plug" title="Connection" description="Applies to everyone on this server.">
        <div class="field">
          <label class="field-label" for="ai-url">Base URL</label>
          <div class="presets">
            <button
              v-for="p in PRESETS"
              :key="p.url"
              type="button"
              class="preset"
              :class="{ active: baseUrl.trim() === p.url }"
              :title="p.url"
              @click="usePreset(p.url)"
            >
              <span class="preset-name">{{ p.name }}</span>
              <span class="preset-hint">{{ p.hint }}</span>
            </button>
          </div>
          <input
            id="ai-url"
            v-model="baseUrl"
            class="input mono"
            type="url"
            spellcheck="false"
            placeholder="https://openrouter.ai/api/v1"
            @blur="commitBaseUrl"
            @keydown.enter="commitBaseUrl"
          />
        </div>

        <div class="field">
          <label class="field-label" for="ai-key">API key</label>
          <div class="key-row">
            <div class="key-input">
              <KeyRound :size="16" class="key-icon" />
              <input
                id="ai-key"
                v-model="keyDraft"
                class="input mono"
                :type="showKey ? 'text' : 'password'"
                autocomplete="off"
                spellcheck="false"
                placeholder="Not needed for local models"
                @focus="keyDraft.startsWith('••••') && ($event.target as HTMLInputElement).select()"
                @keydown.enter="commitKey"
              />
              <button type="button" class="icon-btn eye" :aria-label="showKey ? 'Hide key' : 'Show key'" @click="showKey = !showKey">
                <EyeOff v-if="showKey" :size="16" /><Eye v-else :size="16" />
              </button>
            </div>
            <button v-if="keyChanged" type="button" class="btn btn-primary" @click="commitKey">Save key</button>
            <button v-else-if="keyOriginal" type="button" class="btn btn-ghost btn-danger" @click="clearKey">Remove</button>
          </div>
          <span class="field-hint">
            {{ keyOriginal ? 'A key is saved. It’s stored on the server and never shown in full.' : 'No key saved.' }}
          </span>
        </div>

        <div class="field">
          <label class="field-label" for="ai-model">Model</label>
          <input
            id="ai-model"
            v-model="model"
            class="input mono"
            list="ai-model-suggestions"
            spellcheck="false"
            placeholder="anthropic/claude-haiku-5.5"
            @change="commitModel"
            @keydown.enter="commitModel"
          />
          <datalist id="ai-model-suggestions">
            <option v-for="m in MODEL_SUGGESTIONS" :key="m" :value="m" />
          </datalist>
        </div>

        <div class="test">
          <button type="button" class="btn" :disabled="testing" @click="test">
            <Spinner v-if="testing" :size="14" /><Zap v-else :size="16" /> Test connection
          </button>
          <Transition name="fade">
            <div v-if="testResult" class="test-result" :class="testResult.ok ? 'ok' : 'bad'" role="status">
              <CheckCircle2 v-if="testResult.ok" :size="16" />
              <XCircle v-else :size="16" />
              <span>
                <strong>{{ testResult.ok ? 'Connected' : 'Failed' }}</strong>
                <template v-if="testResult.ok"> · {{ testResult.model }} · {{ testResult.latency_ms }} ms</template>
                <span class="test-msg">{{ testResult.message }}</span>
              </span>
            </div>
          </Transition>
        </div>
      </SettingsCard>

      <SettingsCard :icon="Bot" title="Automation" :description="s.ai_enabled ? undefined : 'Turn on AI assistance to use these.'">
        <div :class="{ dim: !s.ai_enabled }">
          <SettingRow label="Auto-tag new items" description="Adds topic tags to new articles as they arrive.">
            <ToggleSwitch :model-value="s.ai_auto_tag" :disabled="!s.ai_enabled" aria-label="Auto-tag new items" @update:model-value="patchSystem({ ai_auto_tag: $event })" />
          </SettingRow>
          <SettingRow label="Auto-summarize new items" description="Writes a two-sentence summary for each new article. Uses more tokens.">
            <ToggleSwitch
              :model-value="s.ai_auto_summarize"
              :disabled="!s.ai_enabled"
              aria-label="Auto-summarize new items"
              @update:model-value="patchSystem({ ai_auto_summarize: $event })"
            />
          </SettingRow>
          <SettingRow label="Tags per item" stacked>
            <RangeSlider
              :model-value="s.ai_max_tags_per_item"
              :min="1"
              :max="10"
              :step="1"
              :disabled="!s.ai_enabled"
              :format="(v: number) => `Up to ${v}`"
              @update:model-value="patchSystemDebounced('ai_max_tags_per_item', $event)"
            />
          </SettingRow>
        </div>
      </SettingsCard>

      <SettingsCard :icon="Tags" title="Activity">
        <template #actions>
          <button type="button" class="icon-btn" aria-label="Reload AI status" title="Reload" @click="loadStatus"><RefreshCw :size="16" /></button>
        </template>
        <div v-if="status" class="ai-stats">
          <div class="stat">
            <span class="num">{{ formatNumber(status.pending_tagging) }}</span>
            <span class="lbl">Waiting for tags</span>
          </div>
          <div class="stat">
            <span class="num">{{ formatNumber(status.pending_summaries) }}</span>
            <span class="lbl">Waiting for summaries</span>
          </div>
          <div class="stat">
            <span class="num sm" :class="status.configured ? 'good' : 'warn'">{{ status.configured ? 'Configured' : 'Not configured' }}</span>
            <span class="lbl">{{ status.enabled ? 'Enabled' : 'Disabled' }}</span>
          </div>
        </div>
        <p v-else class="muted">Status unavailable.</p>
        <div v-if="status?.last_error" class="last-error">
          <AlertTriangle :size="16" />
          <span><strong>Last error:</strong> {{ status.last_error }}</span>
        </div>
        <div class="ops">
          <button type="button" class="btn" :disabled="!s.ai_enabled || backlogBusy" @click="tagBacklog">
            <Spinner v-if="backlogBusy" :size="14" /><Tags v-else :size="16" /> Tag recent backlog
          </button>
        </div>
      </SettingsCard>
    </template>
  </div>
</template>

<style scoped>
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); }
.center { display: grid; place-items: center; padding: var(--space-6); }
.hero {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-4);
  padding: var(--space-5);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  background:
    radial-gradient(120% 140% at 0% 0%, var(--accent-soft), transparent 60%),
    var(--surface);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}
.hero-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 48px;
  height: 48px;
  border-radius: var(--radius-lg);
  background: var(--surface-2);
  color: var(--text-3);
  border: 1px solid var(--border);
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease);
}
.hero.on .hero-icon { background: var(--accent); color: var(--accent-contrast); border-color: transparent; }
.hero-text { flex: 1; min-width: 0; }
.hero-text h2 { margin: 0; font-size: var(--fs-xl); font-family: var(--font-reading); font-weight: 600; letter-spacing: -0.01em; }
.hero-text p { margin: 4px 0 0; color: var(--text-2); font-size: var(--fs-sm); line-height: 1.5; }
@container settings (max-width: 520px) {
  .hero { flex-wrap: wrap; padding: var(--space-4); }
  .hero-text { flex-basis: calc(100% - 64px); }
}
.field { display: flex; flex-direction: column; gap: 6px; padding: var(--space-3) 0; border-top: 1px solid var(--border); }
.field:first-child { border-top: none; padding-top: 0; }
.field-label { font-weight: 560; font-size: var(--fs-md); }
.field-hint { font-size: var(--fs-xs); color: var(--text-3); }
.mono { font-family: var(--font-mono); font-size: var(--fs-sm); }
.presets { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
@container settings (min-width: 860px) { .presets { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.preset {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 1px;
  padding: var(--space-2) var(--space-3);
  min-height: 48px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  text-align: left;
  cursor: pointer;
  color: var(--text);
}
.preset:hover { border-color: var(--border-strong); }
.preset.active { border-color: var(--accent); background: var(--accent-softer); box-shadow: inset 0 0 0 1px var(--accent); }
.preset-name { font-size: var(--fs-sm); font-weight: 600; }
.preset-hint { font-size: var(--fs-xs); color: var(--text-3); }
.key-row { display: flex; gap: var(--space-2); align-items: center; flex-wrap: wrap; }
.key-input { position: relative; flex: 1 1 240px; min-width: 0; }
.key-input .input { padding-left: 36px; padding-right: 44px; }
.key-icon { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--text-3); pointer-events: none; }
.eye { position: absolute; right: 0; top: 50%; transform: translateY(-50%); }
.test { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3); padding-top: var(--space-3); border-top: 1px solid var(--border); }
.test-result {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  flex: 1 1 240px;
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-md);
  font-size: var(--fs-sm);
  border: 1px solid var(--border);
}
.test-result svg { flex: none; margin-top: 2px; }
.test-result.ok { background: color-mix(in oklab, var(--success) 9%, var(--surface)); }
.test-result.ok svg { color: var(--success); }
.test-result.bad { background: color-mix(in oklab, var(--danger) 8%, var(--surface)); }
.test-result.bad svg { color: var(--danger); }
.test-msg { display: block; color: var(--text-2); font-size: var(--fs-xs); margin-top: 2px; word-break: break-word; }
.dim { opacity: 0.6; transition: opacity var(--dur) var(--ease); }
.ai-stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: var(--space-2); }
.stat { display: flex; flex-direction: column; padding: var(--space-3); border-radius: var(--radius-md); background: var(--surface-2); border: 1px solid var(--border); }
.num { font-size: var(--fs-xl); font-weight: 650; font-variant-numeric: tabular-nums; }
.num.sm { font-size: var(--fs-md); padding: 4px 0; }
.num.good { color: var(--success); }
.num.warn { color: var(--warning); }
.lbl { font-size: var(--fs-xs); color: var(--text-3); }
.last-error {
  display: flex;
  gap: var(--space-2);
  margin-top: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: color-mix(in oklab, var(--danger) 8%, var(--surface));
  border: 1px solid color-mix(in oklab, var(--danger) 25%, transparent);
  font-size: var(--fs-sm);
  word-break: break-word;
}
.last-error svg { flex: none; color: var(--danger); margin-top: 2px; }
.ops { display: flex; gap: var(--space-2); margin-top: var(--space-4); }
.fade-enter-active, .fade-leave-active { transition: opacity var(--dur) var(--ease); }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
