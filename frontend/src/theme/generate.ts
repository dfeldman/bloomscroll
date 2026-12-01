// Palette generation from a few seed colours, accent derivations, and contrast auditing.
import type { ThemePalette } from '@/api/types'
import { bestTextOn, contrast, ensureContrast, hexOf, isDark, mix, parseColor, withAlpha } from './color'

export const PALETTE_KEYS: (keyof ThemePalette)[] = [
  'bg', 'bg-elevated', 'surface', 'surface-2', 'surface-hover', 'border', 'border-strong',
  'text', 'text-2', 'text-3', 'accent', 'accent-contrast', 'link', 'unread', 'danger', 'success', 'warning',
]

export const PALETTE_GROUPS: { label: string; keys: { key: keyof ThemePalette; label: string; hint: string }[] }[] = [
  {
    label: 'Surfaces',
    keys: [
      { key: 'bg', label: 'Background', hint: 'Page background' },
      { key: 'bg-elevated', label: 'Chrome', hint: 'Sidebar and toolbars' },
      { key: 'surface', label: 'Surface', hint: 'Cards and panels' },
      { key: 'surface-2', label: 'Inset surface', hint: 'Secondary panels' },
      { key: 'surface-hover', label: 'Hover', hint: 'Hovered rows and buttons' },
      { key: 'border', label: 'Hairline', hint: 'Subtle borders' },
      { key: 'border-strong', label: 'Border', hint: 'Inputs and strong dividers' },
    ],
  },
  {
    label: 'Text',
    keys: [
      { key: 'text', label: 'Primary text', hint: 'Headlines and body' },
      { key: 'text-2', label: 'Secondary text', hint: 'Descriptions' },
      { key: 'text-3', label: 'Muted text', hint: 'Metadata, timestamps' },
      { key: 'link', label: 'Links', hint: 'Inline links in articles' },
    ],
  },
  {
    label: 'Accents',
    keys: [
      { key: 'accent', label: 'Accent', hint: 'Primary buttons, active nav' },
      { key: 'accent-contrast', label: 'On accent', hint: 'Text on the accent colour' },
      { key: 'unread', label: 'Unread dot', hint: 'Unread indicators' },
    ],
  },
  {
    label: 'States',
    keys: [
      { key: 'danger', label: 'Danger', hint: 'Destructive actions, errors' },
      { key: 'success', label: 'Success', hint: 'Confirmations' },
      { key: 'warning', label: 'Warning', hint: 'Cautions' },
    ],
  },
]

export interface PaletteSeeds {
  bg: string
  text: string
  accent: string
  dark?: boolean
}

/** Build a complete, legible palette from background, text and accent colours. */
export function generatePalette(seeds: PaletteSeeds): ThemePalette {
  const bg = hexOf(seeds.bg, '#f6f3ee')
  const dark = seeds.dark ?? isDark(bg)
  let text = hexOf(seeds.text, dark ? '#eeeeee' : '#1d1a16')
  text = ensureContrast(text, bg, 7)
  const accent = hexOf(seeds.accent, '#e8590c')

  const surface = dark ? mix(bg, text, 0.06) : mix(bg, '#ffffff', 0.8)
  const surface2 = dark ? mix(bg, text, 0.035) : mix(bg, '#ffffff', 0.45)
  const elevated = dark ? mix(bg, text, 0.025) : mix(bg, text, 0.035)
  const hover = dark ? mix(bg, text, 0.1) : mix(bg, text, 0.055)

  const surfaces = [bg, surface, elevated]
  const legibleOn = (c: string, ratio: number) => surfaces.reduce((acc, s) => ensureContrast(acc, s, ratio), c)

  const text2 = legibleOn(mix(text, bg, 0.32), 4.6)
  const text3 = legibleOn(mix(text, bg, 0.52), 2.8)
  const state = (light: string, darkVariant: string) => legibleOn(dark ? darkVariant : light, 3)

  return {
    bg,
    'bg-elevated': elevated,
    surface,
    'surface-2': surface2,
    'surface-hover': hover,
    border: withAlpha(text, dark ? 0.09 : 0.1),
    'border-strong': withAlpha(text, dark ? 0.17 : 0.2),
    text,
    'text-2': text2,
    'text-3': text3,
    accent,
    'accent-contrast': bestTextOn(accent, ['#ffffff', mix(bg, '#000000', dark ? 0.3 : 0.88), text]),
    link: legibleOn(accent, 4.5),
    unread: legibleOn(accent, 3),
    danger: state('#d6336c', '#fb7199'),
    success: state('#2f9e44', '#5fd38d'),
    warning: state('#d97a00', '#f5b544'),
  }
}

/** Derive accent-dependent tokens (accent-contrast, link, unread) for an accent override. */
export function deriveAccent(p: ThemePalette, accent: string): ThemePalette {
  const a = hexOf(accent, p.accent)
  const surfaces = [p.bg, p.surface]
  const legible = (c: string, r: number) => surfaces.reduce((acc, s) => ensureContrast(acc, s, r), c)
  return {
    ...p,
    accent: a,
    'accent-contrast': bestTextOn(a, ['#ffffff', '#14110d', p.text, p.bg]),
    link: legible(a, 4.5),
    unread: legible(a, 3),
  }
}

/** Fill missing/invalid keys of a partial palette (e.g. from an imported theme). */
export function completePalette(partial: Partial<Record<string, unknown>>, dark?: boolean): ThemePalette {
  const str = (k: string) => (typeof partial[k] === 'string' && parseColor(partial[k] as string) ? (partial[k] as string) : null)
  const base = generatePalette({
    bg: str('bg') ?? (dark ? '#14161c' : '#f6f3ee'),
    text: str('text') ?? (dark ? '#ecebf2' : '#1d1a16'),
    accent: str('accent') ?? '#e8590c',
    dark,
  })
  const out = { ...base }
  for (const k of PALETTE_KEYS) {
    const v = str(k)
    if (v) out[k] = v
  }
  return out
}

export interface ContrastIssue {
  pair: string
  ratio: number
  min: number
}

/** Check the readable pairs of a palette. text, text-2 and links need 4.5:1 (AA); text on the
 *  accent (short, semibold button labels) needs 3:1. */
export function auditPalette(p: ThemePalette): ContrastIssue[] {
  const issues: ContrastIssue[] = []
  const check = (fg: keyof ThemePalette, bg: keyof ThemePalette, min: number) => {
    const ratio = contrast(p[fg], p[bg])
    if (ratio < min) issues.push({ pair: `${fg} on ${bg}`, ratio: +ratio.toFixed(2), min })
  }
  for (const bg of ['bg', 'surface', 'bg-elevated', 'surface-2'] as const) {
    check('text', bg, 4.5)
    check('text-2', bg, 4.5)
  }
  check('accent-contrast', 'accent', 3)
  check('link', 'bg', 4.5)
  check('link', 'surface', 4.5)
  return issues
}
