// Import / export of themes as portable JSON.
import type { BuiltinFontId, CustomTheme, ThemePalette } from '@/api/types'
import { isDark } from './color'
import { FONTS } from './fonts'
import { completePalette } from './generate'

export const THEME_FORMAT = 'bloomscroll-theme'

export function newThemeId(): string {
  return `custom-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
}

export function themeToJson(t: { name: string; dark: boolean; palette: ThemePalette; ui_font?: BuiltinFontId; reading_font?: BuiltinFontId }): string {
  const out: Record<string, unknown> = { format: THEME_FORMAT, version: 1, name: t.name, dark: t.dark, palette: t.palette }
  if (t.ui_font) out.ui_font = t.ui_font
  if (t.reading_font) out.reading_font = t.reading_font
  return JSON.stringify(out, null, 2)
}

const isFont = (v: unknown): v is BuiltinFontId => typeof v === 'string' && v in FONTS

/** Parse a theme JSON string into a new CustomTheme (fresh id). Throws Error with a friendly message. */
export function parseThemeJson(text: string): CustomTheme {
  let data: any
  try {
    data = JSON.parse(text)
  } catch {
    throw new Error('That isn’t valid JSON.')
  }
  if (!data || typeof data !== 'object') throw new Error('Expected a theme object.')
  const palette = data.palette && typeof data.palette === 'object' ? data.palette : data
  if (typeof palette.bg !== 'string' && typeof palette.text !== 'string') {
    throw new Error('No palette found — a theme needs at least "bg" and "text" colours.')
  }
  const dark = typeof data.dark === 'boolean' ? data.dark : typeof palette.bg === 'string' ? isDark(palette.bg) : false
  const theme: CustomTheme = {
    id: newThemeId(),
    name: typeof data.name === 'string' && data.name.trim() ? data.name.trim().slice(0, 60) : 'Imported theme',
    dark,
    palette: completePalette(palette, dark),
  }
  if (isFont(data.ui_font)) theme.ui_font = data.ui_font
  if (isFont(data.reading_font)) theme.reading_font = data.reading_font
  return theme
}

export function slugify(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'theme'
}
