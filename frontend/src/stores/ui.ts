// FROZEN CONTRACT — transient UI state: toasts, global dialogs, sidebar, expanded player.
import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastKind = 'success' | 'error' | 'info'
export interface Toast {
  id: number
  message: string
  kind: ToastKind
  action?: { label: string; run: () => void }
}

let nextId = 1

export const useUiStore = defineStore('ui', () => {
  const toasts = ref<Toast[]>([])
  const sidebarOpen = ref(false) // mobile drawer
  const sidebarCollapsed = ref(false) // desktop collapse
  const addFeedOpen = ref(false)
  const addFeedInitialUrl = ref<string | null>(null)
  const playerExpanded = ref(false)
  const shortcutsOpen = ref(false)

  function toast(message: string, kind: ToastKind = 'info', action?: Toast['action'], ms = 3500) {
    const t: Toast = { id: nextId++, message, kind, action }
    toasts.value.push(t)
    setTimeout(() => dismiss(t.id), action ? ms * 2 : ms)
    return t.id
  }
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }
  function openAddFeed(url?: string) {
    addFeedInitialUrl.value = url ?? null
    addFeedOpen.value = true
  }
  function closeAddFeed() {
    addFeedOpen.value = false
  }

  return {
    toasts, sidebarOpen, sidebarCollapsed, addFeedOpen, addFeedInitialUrl, playerExpanded, shortcutsOpen,
    toast, dismiss, openAddFeed, closeAddFeed,
  }
})
