import type { BuiltinFontId } from '@/api/types'

export interface FontDef {
  id: BuiltinFontId
  name: string
  /** full CSS font-family stack */
  stack: string
  kind: 'sans' | 'serif' | 'mono'
  blurb: string
}

const SANS_FALLBACK = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
const SERIF_FALLBACK = "'Iowan Old Style', 'Palatino Linotype', Georgia, serif"

export const FONTS: Record<BuiltinFontId, FontDef> = {
  inter: { id: 'inter', name: 'Inter', stack: `'Inter Variable', ${SANS_FALLBACK}`, kind: 'sans', blurb: 'Crisp, neutral, screen-native' },
  system: {
    id: 'system',
    name: 'System',
    stack: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
    kind: 'sans',
    blurb: "Your device's native face",
  },
  newsreader: { id: 'newsreader', name: 'Newsreader', stack: `'Newsreader Variable', ${SERIF_FALLBACK}`, kind: 'serif', blurb: 'Editorial, made for long reads' },
  literata: { id: 'literata', name: 'Literata', stack: `'Literata Variable', ${SERIF_FALLBACK}`, kind: 'serif', blurb: 'Bookish and sturdy' },
  fraunces: { id: 'fraunces', name: 'Fraunces', stack: `'Fraunces Variable', ${SERIF_FALLBACK}`, kind: 'serif', blurb: 'Soft, warm "wonky" old-style' },
  mono: { id: 'mono', name: 'JetBrains Mono', stack: "'JetBrains Mono Variable', ui-monospace, 'SF Mono', Menlo, monospace", kind: 'mono', blurb: 'Typewriter precision' },
}

export const FONT_IDS = Object.keys(FONTS) as BuiltinFontId[]

export function fontStack(id: BuiltinFontId | string | undefined | null, fallback: BuiltinFontId = 'inter'): string {
  return (FONTS as Record<string, FontDef>)[id ?? '']?.stack ?? FONTS[fallback].stack
}
