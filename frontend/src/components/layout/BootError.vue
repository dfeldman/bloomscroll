<script setup lang="ts">
/** Friendly full-screen error when the API can't be reached during boot. Auto-retries with a countdown. */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RefreshCw, ChevronDown } from 'lucide-vue-next'
import { ApiError } from '@/api/client'

const props = defineProps<{ error: unknown; retrying?: boolean }>()
const emit = defineEmits<{ retry: [] }>()

const AUTO = 15
const left = ref(AUTO)
let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  timer = setInterval(() => {
    if (props.retrying) return
    left.value--
    if (left.value <= 0) {
      left.value = AUTO
      emit('retry')
    }
  }, 1000)
})
onBeforeUnmount(() => clearInterval(timer))

const offline = computed(() => typeof navigator !== 'undefined' && navigator.onLine === false)
// A real server error carries a JSON error code; proxies / gateways (backend down) give http_error or 502–504.
const isServer = computed(
  () => props.error instanceof ApiError && props.error.status >= 500 && props.error.code !== 'http_error' && ![502, 503, 504].includes(props.error.status),
)
const headline = computed(() =>
  offline.value ? 'You’re offline' : isServer.value ? 'The server hit a snag' : 'Can’t reach your BloomScroll server',
)
const detail = computed(() => {
  const e = props.error
  if (e instanceof ApiError) return `${e.status} · ${e.code} — ${e.message}`
  if (e instanceof Error) return e.message
  return String(e)
})
const showDetail = ref(false)
function retryNow() {
  left.value = AUTO
  emit('retry')
}
</script>

<template>
  <div class="boot-error">
    <div class="card-ish">
      <svg class="illus" viewBox="0 0 120 96" fill="none" aria-hidden="true">
        <path class="ground" d="M10 82c18-6 32-6 50 0s32 6 50 0" />
        <path class="stem" d="M60 82C60 70 58 60 64 50" />
        <path class="leaf" d="M61 68c-8-1-13-6-14-12 7 0 12 4 14 12Z" />
        <g class="bud" transform="rotate(28 64 50)">
          <path d="M64 50c-6-4-7-12 0-20 7 8 6 16 0 20Z" />
          <path class="bud-2" d="M64 50c-9-1-14-8-12-17 8 3 12 10 12 17Z" />
          <path class="bud-2" d="M64 50c9-1 14-8 12-17-8 3-12 10-12 17Z" />
        </g>
        <circle class="zz" cx="86" cy="26" r="2" />
        <circle class="zz" cx="94" cy="18" r="3" />
      </svg>
      <h1>{{ headline }}</h1>
      <p>
        BloomScroll couldn’t load your library. Make sure the backend is running
        (<code>cd backend &amp;&amp; .venv/bin/python run.py</code>) and this page can reach it.
      </p>
      <div class="actions">
        <button class="btn btn-primary btn-lg" :disabled="retrying" @click="retryNow">
          <RefreshCw :size="17" :class="{ spin: retrying }" />
          {{ retrying ? 'Trying…' : 'Try again' }}
        </button>
      </div>
      <p class="auto muted tabular">{{ retrying ? 'Connecting…' : `Retrying automatically in ${left}s` }}</p>
      <button class="detail-toggle" :aria-expanded="showDetail" @click="showDetail = !showDetail">
        Technical details <ChevronDown :size="14" :class="{ open: showDetail }" />
      </button>
      <pre v-if="showDetail" class="detail">{{ detail }}</pre>
    </div>
  </div>
</template>

<style scoped>
.boot-error {
  min-height: 100vh; min-height: 100dvh; display: grid; place-items: center; padding: var(--space-5);
  padding-top: calc(var(--space-5) + var(--safe-top)); padding-bottom: calc(var(--space-5) + var(--safe-bottom));
  background: radial-gradient(70% 50% at 50% 30%, var(--accent-softer), transparent 70%), var(--bg);
}
.card-ish { max-width: 460px; text-align: center; display: flex; flex-direction: column; align-items: center; animation: in var(--dur-slow) var(--ease) both; }
.illus { width: 150px; height: 120px; margin-bottom: var(--space-4); color: var(--accent); }
.ground { stroke: var(--border-strong); stroke-width: 2; stroke-linecap: round; }
.stem { stroke: var(--text-3); stroke-width: 2.4; stroke-linecap: round; }
.leaf { fill: var(--text-3); opacity: 0.6; }
.bud path { fill: currentColor; opacity: 0.9; }
.bud .bud-2 { opacity: 0.4; }
.zz { fill: var(--text-3); opacity: 0.5; }
h1 { margin: 0 0 var(--space-3); font-family: var(--font-reading); font-size: var(--fs-2xl); font-weight: 600; line-height: 1.15; letter-spacing: -0.02em; }
p { margin: 0; color: var(--text-2); line-height: 1.6; }
code { font-family: var(--font-mono); font-size: 0.82em; padding: 0.1em 0.35em; border-radius: var(--radius-sm); background: color-mix(in oklab, var(--text) 7%, transparent); white-space: nowrap; }
.actions { margin-top: var(--space-5); }
.auto { margin-top: var(--space-3); font-size: var(--fs-sm); }
.detail-toggle { margin-top: var(--space-4); display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; color: var(--text-3); font-size: var(--fs-xs); cursor: pointer; }
.detail-toggle svg { transition: transform var(--dur) var(--ease); }
.detail-toggle svg.open { transform: rotate(180deg); }
.detail { margin: var(--space-2) 0 0; max-width: 100%; padding: var(--space-3); border-radius: var(--radius-md); background: var(--surface-2); border: 1px solid var(--border); font: 12px/1.5 var(--font-mono); color: var(--text-2); white-space: pre-wrap; text-align: left; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes in { from { opacity: 0; transform: translateY(8px); } }
</style>
