// Global reading shortcuts for the timeline and reader. OWNED BY FE-READ.
//
//   useKeyboard({ next, prev, open, star, ... })
//
// Installed while the calling component is mounted. Ignored while typing in a field, while a
// modal dialog is open, or when a modifier (Cmd/Ctrl/Alt) is held. Built-in: `?` opens the
// shortcuts sheet, `g` then a/t/s/p navigates to All / Today / Starred / Podcasts.
import { onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUiStore } from '@/stores/ui'
import { isTypingTarget } from '@/components/items/dom'

export interface KeyHandlers {
  next?: () => void
  prev?: () => void
  open?: () => void
  openOriginal?: () => void
  star?: () => void
  toggleRead?: () => void
  markAllRead?: () => void
  refresh?: () => void
  view?: (n: 1 | 2 | 3 | 4) => void
  search?: () => void
  close?: () => boolean | void
  /** Space — return true if handled (prevents native page scroll). */
  space?: (shift: boolean) => boolean
}

/** Shortcut reference (for help sheets). */
export const SHORTCUTS: { keys: string[]; label: string }[] = [
  { keys: ['j'], label: 'Next article' },
  { keys: ['k'], label: 'Previous article' },
  { keys: ['o', 'Enter'], label: 'Open article' },
  { keys: ['v'], label: 'Open original in new tab' },
  { keys: ['s'], label: 'Star / unstar' },
  { keys: ['m'], label: 'Toggle read / unread' },
  { keys: ['Shift', 'A'], label: 'Mark all as read' },
  { keys: ['r'], label: 'Refresh' },
  { keys: ['1', '2', '3', '4'], label: 'List / Cards / Magazine / Continuous' },
  { keys: ['g', 'a'], label: 'Go to All' },
  { keys: ['g', 't'], label: 'Go to Today' },
  { keys: ['g', 's'], label: 'Go to Starred' },
  { keys: ['g', 'p'], label: 'Go to Podcasts' },
  { keys: ['/'], label: 'Search' },
  { keys: ['?'], label: 'Show shortcuts' },
  { keys: ['Esc'], label: 'Close reader' },
]

function modalOpen(): boolean {
  return !!document.querySelector('[aria-modal="true"]')
}

export function useKeyboard(h: KeyHandlers) {
  const ui = useUiStore()
  const router = useRouter()
  let gPending = false
  let gTimer: ReturnType<typeof setTimeout> | undefined

  function onKey(e: KeyboardEvent) {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return
    if (e.key === 'Escape') {
      if (ui.shortcutsOpen || modalOpen()) return
      if (isTypingTarget(e.target)) {
        ;(e.target as HTMLElement).blur()
        return
      }
      if (h.close?.()) e.preventDefault()
      return
    }
    if (isTypingTarget(e.target) || ui.shortcutsOpen || ui.addFeedOpen || modalOpen()) return

    if (gPending) {
      gPending = false
      clearTimeout(gTimer)
      const dest: Record<string, string> = { a: '/', t: '/today', s: '/starred', p: '/podcasts' }
      const to = dest[e.key.toLowerCase()]
      if (to) {
        e.preventDefault()
        router.push(to)
      }
      return
    }

    const run = (fn?: () => unknown) => {
      if (!fn) return
      e.preventDefault()
      fn()
    }

    switch (e.key) {
      case 'j':
        return run(h.next)
      case 'k':
        return run(h.prev)
      case 'o':
      case 'Enter': {
        // Let Enter activate focused buttons/links natively
        const t = e.target as HTMLElement | null
        if (e.key === 'Enter' && t && (t.tagName === 'BUTTON' || t.tagName === 'A')) return
        return run(h.open)
      }
      case 'v':
        return run(h.openOriginal)
      case 's':
        return run(h.star)
      case 'm':
        return run(h.toggleRead)
      case 'A':
        if (e.shiftKey) return run(h.markAllRead)
        return
      case 'r':
        return run(h.refresh)
      case '1':
      case '2':
      case '3':
      case '4':
        if (h.view) {
          e.preventDefault()
          h.view(Number(e.key) as 1 | 2 | 3 | 4)
        }
        return
      case '/':
        return run(h.search)
      case '?':
        e.preventDefault()
        ui.shortcutsOpen = true
        return
      case 'g':
        gPending = true
        clearTimeout(gTimer)
        gTimer = setTimeout(() => (gPending = false), 900)
        return
      case ' ': {
        const t = e.target as HTMLElement | null
        if (t && (t.tagName === 'BUTTON' || t.tagName === 'A')) return
        if (h.space?.(e.shiftKey)) e.preventDefault()
        return
      }
    }
  }

  onMounted(() => document.addEventListener('keydown', onKey))
  onBeforeUnmount(() => {
    document.removeEventListener('keydown', onKey)
    clearTimeout(gTimer)
  })
}
