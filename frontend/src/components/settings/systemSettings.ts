// Shared loader/saver for global SystemSettings (used by the System and AI tabs).
import { ref } from 'vue'
import { api } from '@/api/client'
import type { SystemSettings } from '@/api/types'
import { trackSave } from './save'

export const systemSettings = ref<SystemSettings | null>(null)
export const systemLoading = ref(false)
export const systemError = ref<string | null>(null)

export async function loadSystemSettings(force = false) {
  if (systemSettings.value && !force) return
  systemLoading.value = true
  systemError.value = null
  try {
    systemSettings.value = await api.system.getSettings()
  } catch (e) {
    systemError.value = (e as Error).message || 'Could not reach the server'
  } finally {
    systemLoading.value = false
  }
}

/** Optimistically patch system settings and persist. Reverts on failure. */
export async function patchSystem(p: Partial<SystemSettings>): Promise<boolean> {
  const before = systemSettings.value ? { ...systemSettings.value } : null
  if (systemSettings.value) systemSettings.value = { ...systemSettings.value, ...p }
  try {
    systemSettings.value = await trackSave(api.system.updateSettings(p))
    return true
  } catch {
    if (before) systemSettings.value = before
    return false
  }
}

const timers = new Map<string, ReturnType<typeof setTimeout>>()
/** Update locally now, persist after a pause (for sliders / number inputs). */
export function patchSystemDebounced(key: keyof SystemSettings, value: SystemSettings[keyof SystemSettings], ms = 500) {
  if (systemSettings.value) systemSettings.value = { ...systemSettings.value, [key]: value }
  const t = timers.get(key)
  if (t) clearTimeout(t)
  timers.set(
    key,
    setTimeout(() => {
      timers.delete(key)
      void patchSystem({ [key]: value } as Partial<SystemSettings>)
    }, ms),
  )
}
