// Shared "instant save" plumbing for the settings page: a global save status for the
// "Saving… / Saved" indicator, plus helpers for (debounced) user-settings and system-settings saves.
import { ref } from 'vue'
import type { DeepPartial, UserSettings } from '@/api/types'
import { deepMerge, useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

export type SaveState = 'idle' | 'saving' | 'saved' | 'error'
export const saveState = ref<SaveState>('idle')

let inflight = 0
let idleTimer: ReturnType<typeof setTimeout> | null = null
let lastErrorToast = 0

/** Track a save promise in the global indicator. Re-throws on failure after toasting. */
export async function trackSave<T>(p: Promise<T>, errorMessage = "Couldn't save — is the server running?"): Promise<T> {
  inflight++
  saveState.value = 'saving'
  if (idleTimer) clearTimeout(idleTimer)
  try {
    const r = await p
    inflight--
    if (inflight === 0) {
      saveState.value = 'saved'
      idleTimer = setTimeout(() => (saveState.value = 'idle'), 1800)
    }
    return r
  } catch (e) {
    inflight--
    saveState.value = 'error'
    idleTimer = setTimeout(() => (saveState.value = 'idle'), 4000)
    if (Date.now() - lastErrorToast > 4000) {
      lastErrorToast = Date.now()
      useUiStore().toast(errorMessage, 'error')
    }
    throw e
  }
}

/** Save a partial user-settings patch now (optimistic). Never throws. */
export function saveSettings(patch: DeepPartial<UserSettings>): Promise<void> {
  const session = useSessionStore()
  return trackSave(session.updateSettings(patch)).catch(() => undefined)
}

const timers = new Map<string, ReturnType<typeof setTimeout>>()
const pendingPatches = new Map<string, DeepPartial<UserSettings>>()

/**
 * Apply a patch locally right away (so the theme engine and previews update live while dragging),
 * and persist it after `ms` of quiet. `key` groups patches that supersede each other.
 */
export function saveSettingsDebounced(key: string, patch: DeepPartial<UserSettings>, ms = 400) {
  const session = useSessionStore()
  session.settings = deepMerge(session.settings, patch)
  pendingPatches.set(key, deepMerge(pendingPatches.get(key) ?? {}, patch))
  const t = timers.get(key)
  if (t) clearTimeout(t)
  saveState.value = 'saving'
  timers.set(
    key,
    setTimeout(() => {
      timers.delete(key)
      const p = pendingPatches.get(key)
      pendingPatches.delete(key)
      if (p) void saveSettings(p)
    }, ms),
  )
}

/** Flush pending debounced saves (e.g. when leaving the page). */
export function flushPendingSaves() {
  for (const [key, t] of timers) {
    clearTimeout(t)
    const p = pendingPatches.get(key)
    if (p) void saveSettings(p)
  }
  timers.clear()
  pendingPatches.clear()
}

/** Deep clone that also works on reactive proxies (structuredClone does not). */
export function cloneJson<T>(v: T): T {
  return JSON.parse(JSON.stringify(v)) as T
}

// ---------------------------------------------------------------- small formatting helpers

export function humanBytes(n: number | null | undefined): string {
  if (n == null || !Number.isFinite(n)) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let v = n
  let i = 0
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024
    i++
  }
  return `${v >= 100 || i === 0 ? Math.round(v) : v.toFixed(1)} ${units[i]}`
}

export function relativeTime(iso: string | null | undefined): string {
  if (!iso) return 'Never'
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return '—'
  const diff = (t - Date.now()) / 1000
  const abs = Math.abs(diff)
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' })
  if (abs < 45) return diff < 0 ? 'Just now' : 'In a moment'
  if (abs < 3600) return rtf.format(Math.round(diff / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), 'hour')
  return rtf.format(Math.round(diff / 86400), 'day')
}

export function formatNumber(n: number | null | undefined): string {
  return n == null ? '—' : new Intl.NumberFormat().format(n)
}
