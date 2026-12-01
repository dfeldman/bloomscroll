// DOM / browser helpers shared by the reading components. OWNED BY FE-READ.
import type { ItemSummary } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'

export type ScrollTarget = HTMLElement | Window

/** Nearest scrolling ancestor (or the window when the document itself scrolls). */
export function getScrollParent(el: HTMLElement | null | undefined): ScrollTarget {
  let n: HTMLElement | null = el ?? null
  while (n && n !== document.body && n !== document.documentElement) {
    const oy = getComputedStyle(n).overflowY
    if ((oy === 'auto' || oy === 'scroll' || oy === 'overlay') && n.scrollHeight > n.clientHeight + 1) return n
    n = n.parentElement
  }
  return window
}

export function getScrollTop(t: ScrollTarget): number {
  return t instanceof Window ? window.scrollY : t.scrollTop
}

export function setScrollTop(t: ScrollTarget, top: number) {
  if (t instanceof Window) window.scrollTo({ top })
  else t.scrollTop = top
}

/** Visible rect of the scroll target in viewport coordinates. */
export function scrollRect(t: ScrollTarget): { top: number; bottom: number; height: number } {
  if (t instanceof Window) return { top: 0, bottom: window.innerHeight, height: window.innerHeight }
  const r = t.getBoundingClientRect()
  return { top: Math.max(0, r.top), bottom: Math.min(window.innerHeight, r.bottom), height: r.height }
}

export function prefersReducedMotion(): boolean {
  return (
    document.documentElement.hasAttribute('data-reduce-motion') ||
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  )
}

export function openOriginal(item: Pick<ItemSummary, 'url'>, forceNewTab = false) {
  if (!item.url) return
  const session = useSessionStore()
  if (forceNewTab || session.reading.open_links_in_new_tab) window.open(item.url, '_blank', 'noopener,noreferrer')
  else window.location.href = item.url
}

export async function shareItem(item: Pick<ItemSummary, 'url' | 'title'>) {
  const ui = useUiStore()
  const url = item.url || window.location.href
  const nav = navigator as Navigator & { share?: (d: ShareData) => Promise<void> }
  const touch = window.matchMedia?.('(pointer: coarse)').matches
  if (touch && nav.share) {
    try {
      await nav.share({ title: item.title ?? undefined, url })
      return
    } catch (e) {
      if ((e as Error)?.name === 'AbortError') return
    }
  }
  try {
    await navigator.clipboard.writeText(url)
    ui.toast('Link copied', 'success')
  } catch {
    ui.toast('Couldn’t copy link', 'error')
  }
}

/** True when the article body already starts with an image (so a hero would duplicate it). */
export function contentHasLeadImage(html: string | null | undefined): boolean {
  if (!html) return false
  const head = html.slice(0, 1600)
  const img = head.search(/<(img|picture|figure|video|iframe)\b/i)
  if (img < 0) return false
  // Count text before the first image — if very little, it's a lead image.
  const textBefore = head.slice(0, img).replace(/<[^>]+>/g, '').trim()
  return textBefore.length < 280
}

export function isTypingTarget(t: EventTarget | null): boolean {
  const el = t as HTMLElement | null
  if (!el || !el.tagName) return false
  const tag = el.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable
}

/** Is a plain left click (no modifier → handle in-app; with modifier → let the browser open a tab). */
export function isPlainClick(e: MouseEvent): boolean {
  return e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey
}
