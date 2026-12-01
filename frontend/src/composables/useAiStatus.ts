/**
 * Shared, lazily-fetched AI availability flag. The reader uses it to hide AI affordances
 * ("Summarize with AI") when the admin hasn't enabled/configured AI. Settings → AI can call
 * `refreshAiStatus()` after saving so the rest of the app picks up the change.
 */
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import type { AiStatus } from '@/api/types'

const status = ref<AiStatus | null>(null)
let inflight: Promise<void> | null = null

export function refreshAiStatus(): Promise<void> {
  inflight = api.ai
    .status()
    .then((s) => {
      status.value = s
    })
    .catch(() => {
      /* leave previous value; AI affordances stay hidden when unknown */
    })
  return inflight
}

export function useAiStatus() {
  if (!status.value && !inflight) refreshAiStatus()
  return {
    status,
    aiEnabled: computed(() => !!status.value?.enabled && !!status.value?.configured),
  }
}
