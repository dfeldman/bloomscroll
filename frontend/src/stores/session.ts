// FROZEN CONTRACT — users, current user and per-user settings.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, getUserId, setUserId } from '@/api/client'
import { DEFAULT_USER_SETTINGS, type DeepPartial, type User, type UserSettings } from '@/api/types'

function isObj(v: unknown): v is Record<string, any> {
  return !!v && typeof v === 'object' && !Array.isArray(v)
}

/** Deep merge (arrays replaced). Returns a new object. */
export function deepMerge<T>(base: T, patch: any): T {
  if (!isObj(base) || !isObj(patch)) return (patch === undefined ? base : patch) as T
  const out: any = { ...base }
  for (const [k, v] of Object.entries(patch)) out[k] = isObj(v) && isObj(out[k]) ? deepMerge(out[k], v) : v
  return out
}

export const useSessionStore = defineStore('session', () => {
  const users = ref<User[]>([])
  const user = ref<User | null>(null)
  const settings = ref<UserSettings>(structuredClone(DEFAULT_USER_SETTINGS))
  const loaded = ref(false)

  const appearance = computed(() => settings.value.appearance)
  const reading = computed(() => settings.value.reading)
  const podcast = computed(() => settings.value.podcast)

  async function load() {
    users.value = await api.users.list()
    const saved = getUserId()
    if (saved == null || !users.value.some((u) => u.id === saved)) setUserId(users.value[0]?.id ?? null)
    user.value = await api.users.me()
    const s = await api.users.getSettings()
    settings.value = deepMerge(structuredClone(DEFAULT_USER_SETTINGS), s)
    loaded.value = true
  }

  async function switchUser(id: number) {
    setUserId(id)
    // Simplest robust approach: full reload so every store starts clean for the new user.
    window.location.assign('/')
  }

  /** Optimistically merge locally, then persist. */
  async function updateSettings(patch: DeepPartial<UserSettings>) {
    settings.value = deepMerge(settings.value, patch)
    try {
      const s = await api.users.updateSettings(patch)
      settings.value = deepMerge(structuredClone(DEFAULT_USER_SETTINGS), s)
    } catch (e) {
      console.error('Failed to save settings', e)
      throw e
    }
  }

  async function refreshUsers() {
    users.value = await api.users.list()
  }

  return { users, user, settings, loaded, appearance, reading, podcast, load, switchUser, updateSettings, refreshUsers }
})
