// Collection icon helpers (backed by the shared set in components/ui/icons.ts) and colour swatches.
// Other agents may import `collectionIcon()` to render a collection's icon consistently.
import type { Component } from 'vue'
import { ICON_CHOICES, resolveIcon } from '@/components/ui/icons'
import { Folder } from 'lucide-vue-next'

/** Icon names offered by the collection icon picker — the shared set the sidebar renders. */
export const ICON_NAMES: string[] = ICON_CHOICES.map((c) => c.name)

export function collectionIcon(name: string | null | undefined): Component {
  if (!name) return Folder
  return resolveIcon(name) ?? Folder
}

/** Collection colour swatches (data values stored on the collection, applied via inline style). */
export const COLOR_SWATCHES = [
  '#e8590c', '#e03131', '#d6336c', '#ae3ec9', '#7048e8', '#4263eb',
  '#1c7ed6', '#0c8599', '#099268', '#2f9e44', '#66a80f', '#f08c00',
  '#a0522d', '#868e96',
]

export function randomSwatch(seed?: string): string {
  if (!seed) return COLOR_SWATCHES[Math.floor(Math.random() * COLOR_SWATCHES.length)]!
  let h = 0
  for (const c of seed) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return COLOR_SWATCHES[h % COLOR_SWATCHES.length]!
}

/** Guess a fitting icon for a collection name (used by quick-create flows). */
export function guessIcon(name: string): string {
  const n = name.toLowerCase()
  const rules: [RegExp, string][] = [
    [/news|world|daily|politic/, 'newspaper'],
    [/tech|gadget|hardware/, 'cpu'],
    [/code|dev|program|software|web/, 'code'],
    [/\bai\b|machine|robot|ml\b/, 'cpu'],
    [/science|research|lab/, 'flask-conical'],
    [/space|astro|nasa/, 'rocket'],
    [/business|work|startup|career/, 'briefcase'],
    [/financ|money|market|econom|invest/, 'trending-up'],
    [/design|art|creative/, 'palette'],
    [/book|read|literat|writ/, 'book-open'],
    [/photo/, 'camera'],
    [/film|movie|tv|cinema/, 'film'],
    [/music|audio/, 'music'],
    [/podcast|show|listen/, 'podcast'],
    [/game|gaming/, 'gamepad-2'],
    [/sport|football|soccer|nba|f1/, 'trophy'],
    [/fitness|health|run/, 'heart-pulse'],
    [/food|cook|recipe/, 'utensils'],
    [/travel|trip/, 'plane'],
    [/nature|climate|garden|green/, 'leaf'],
    [/home|diy|house/, 'house'],
    [/family|kid|parent/, 'baby'],
    [/blog|friend|people|personal/, 'users'],
    [/learn|school|educat/, 'graduation-cap'],
    [/idea|inspir/, 'lightbulb'],
    [/secur|privacy/, 'shield'],
  ]
  for (const [re, icon] of rules) if (re.test(n)) return icon
  return 'folder'
}
