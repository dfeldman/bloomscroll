// Theme engine: resolves AppearanceSettings into CSS custom properties + root attributes on <html>.
import { ref } from 'vue'
import type { AppearanceSettings, CustomTheme, ThemePalette } from '@/api/types'
import { DEFAULT_USER_SETTINGS } from '@/api/types'
import { fontStack } from './fonts'
import { deriveAccent, PALETTE_KEYS } from './generate'
import { builtinThemeMap, builtinThemes, type ThemeDef } from './themes'

export const CACHE_KEY = 'bloomscroll.themeCache'
const MANAGED_ATTRS = ['data-theme', 'data-dark', 'data-density', 'data-radius', 'data-reduce-motion', 'data-tint-artwork']

export interface ThemeCache {
  vars: Record<string, string>
  attrs: Record<string, string>
}

const darkQuery = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null
const motionQuery = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null

/** Reactive: whether the OS currently prefers a dark colour scheme. */
export const systemPrefersDark = ref(!!darkQuery?.matches)
/** Reactive: the id of the theme currently applied (after resolving 'auto'). */
export const activeThemeId = ref<string | null>(null)

export function customToDef(c: CustomTheme): ThemeDef {
  return {
    id: c.id,
    name: c.name || 'Untitled theme',
    description: 'Custom theme',
    dark: !!c.dark,
    palette: c.palette,
    ui_font: c.ui_font,
    reading_font: c.reading_font,
    custom: true,
  }
}

/** All selectable themes: built-ins followed by the user's custom themes. */
export function allThemes(appearance?: Pick<AppearanceSettings, 'custom_themes'> | null): ThemeDef[] {
  return [...builtinThemes, ...(appearance?.custom_themes ?? []).map(customToDef)]
}

export function findTheme(id: string | null | undefined, appearance?: Pick<AppearanceSettings, 'custom_themes'> | null): ThemeDef | null {
  if (!id) return null
  if (builtinThemeMap[id]) return builtinThemeMap[id]
  const c = appearance?.custom_themes?.find((t) => t.id === id)
  return c ? customToDef(c) : null
}

/**
 * Resolve a theme id ('auto' | built-in | custom) to a concrete theme. Unknown ids fall back to
 * daylight / midnight according to the OS colour scheme.
 */
export function resolveTheme(
  id: string,
  appearance?: Partial<Pick<AppearanceSettings, 'auto_light' | 'auto_dark' | 'custom_themes'>> | null,
  prefersDark: boolean = systemPrefersDark.value,
): ThemeDef {
  const a = { custom_themes: [], ...appearance } as Pick<AppearanceSettings, 'custom_themes'> & Partial<AppearanceSettings>
  let target = id
  if (id === 'auto') target = prefersDark ? (a.auto_dark ?? 'midnight') : (a.auto_light ?? 'daylight')
  return findTheme(target, a) ?? builtinThemeMap[prefersDark ? 'midnight' : 'daylight']!
}

export function paletteToVars(p: ThemePalette): Record<string, string> {
  const out: Record<string, string> = {}
  for (const k of PALETTE_KEYS) if (p[k]) out[`--${k}`] = p[k]
  return out
}

/**
 * Style object for rendering something in a *different* theme inside the page (theme preview cards).
 * Re-declares the palette plus the derived tokens that tokens.css computes at :root.
 */
export function scopedThemeStyle(p: ThemePalette, fonts?: { ui?: string; reading?: string }): Record<string, string> {
  const s: Record<string, string> = {
    ...paletteToVars(p),
    '--accent-soft': `color-mix(in oklab, ${p.accent} 14%, transparent)`,
    '--accent-softer': `color-mix(in oklab, ${p.accent} 7%, transparent)`,
    '--header-bg': `color-mix(in oklab, ${p.bg} 78%, transparent)`,
    '--skeleton': `color-mix(in oklab, ${p.text} 7%, transparent)`,
    color: p.text,
    background: p.bg,
  }
  if (fonts?.ui) s['--font-ui'] = fontStack(fonts.ui)
  if (fonts?.reading) s['--font-reading'] = fontStack(fonts.reading, 'newsreader')
  return s
}

export interface ResolvedAppearance extends ThemeCache {
  theme: ThemeDef
  palette: ThemePalette
}

/** Pure: compute the vars & attrs for an appearance (no DOM access). */
export function computeAppearance(a: AppearanceSettings, prefersDark: boolean = systemPrefersDark.value): ResolvedAppearance {
  const d = DEFAULT_USER_SETTINGS.appearance
  const theme = resolveTheme(a.theme || 'auto', a, prefersDark)
  const palette = a.accent ? deriveAccent(theme.palette, a.accent) : theme.palette
  // Custom themes may bundle fonts which override the appearance fonts.
  const uiFont = (theme.custom && theme.ui_font) || a.ui_font || d.ui_font
  const readingFont = (theme.custom && theme.reading_font) || a.reading_font || d.reading_font
  const clampN = (v: unknown, lo: number, hi: number, dflt: number) => {
    const n = typeof v === 'number' && Number.isFinite(v) ? v : dflt
    return Math.min(hi, Math.max(lo, n))
  }
  const vars: Record<string, string> = {
    ...paletteToVars(palette),
    '--font-ui': fontStack(uiFont, 'inter'),
    '--font-reading': fontStack(readingFont, 'newsreader'),
    '--font-scale': String(clampN(a.font_scale, 0.75, 1.6, d.font_scale)),
    '--reading-width': `${clampN(a.reading_width, 40, 110, d.reading_width)}ch`,
    '--reading-line-height': String(clampN(a.line_height, 1.2, 2.2, d.line_height)),
  }
  const attrs: Record<string, string> = {
    'data-theme': theme.id,
    'data-dark': theme.dark ? 'true' : 'false',
    'data-density': a.density || d.density,
    'data-radius': a.radius || d.radius,
    'data-tint-artwork': a.tint_with_artwork === false ? 'false' : 'true',
  }
  if (a.reduce_motion) attrs['data-reduce-motion'] = ''
  return { theme, palette, vars, attrs }
}

// ---------------------------------------------------------------- DOM application

let fadeStyleInjected = false
let fadeTimer: ReturnType<typeof setTimeout> | null = null

function injectFadeStyle() {
  if (fadeStyleInjected || typeof document === 'undefined') return
  const el = document.createElement('style')
  el.dataset.bloomscroll = 'theme-fade'
  el.textContent = `
html[data-theme-fading], html[data-theme-fading] *, html[data-theme-fading] *::before, html[data-theme-fading] *::after {
  transition: background-color 320ms cubic-bezier(0.2, 0.7, 0.2, 1), color 320ms cubic-bezier(0.2, 0.7, 0.2, 1),
    border-color 320ms cubic-bezier(0.2, 0.7, 0.2, 1), fill 320ms ease, stroke 320ms ease, box-shadow 320ms ease !important;
}`
  document.head.appendChild(el)
  fadeStyleInjected = true
}

function crossFade(root: HTMLElement) {
  injectFadeStyle()
  root.setAttribute('data-theme-fading', '')
  if (fadeTimer) clearTimeout(fadeTimer)
  fadeTimer = setTimeout(() => {
    root.removeAttribute('data-theme-fading')
    fadeTimer = null
  }, 380)
}

function setMetaThemeColor(color: string) {
  let meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'theme-color'
    document.head.appendChild(meta)
  }
  meta.content = color
}

let appliedVarKeys = new Set<string>()

/** Write vars & attrs to <html>. */
export function applyCache(cache: ThemeCache, opts: { fade?: boolean } = {}) {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  if (opts.fade) crossFade(root)
  // Drop variables a previous theme set that this one doesn't define, so nothing stale lingers
  // (e.g. switching to a custom theme with a partial palette).
  for (const k of appliedVarKeys) if (!(k in cache.vars)) root.style.removeProperty(k)
  for (const [k, v] of Object.entries(cache.vars)) root.style.setProperty(k, v)
  appliedVarKeys = new Set(Object.keys(cache.vars))
  for (const attr of MANAGED_ATTRS) {
    if (attr in cache.attrs) root.setAttribute(attr, cache.attrs[attr]!)
    else root.removeAttribute(attr)
  }
  const bg = cache.vars['--bg']
  if (bg) setMetaThemeColor(bg)
}

function writeCache(cache: ThemeCache) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(cache))
  } catch {
    /* storage unavailable */
  }
}

export function readCache(): ThemeCache | null {
  try {
    const raw = localStorage.getItem(CACHE_KEY)
    if (!raw) return null
    const c = JSON.parse(raw)
    return c && typeof c === 'object' && c.vars && c.attrs ? (c as ThemeCache) : null
  } catch {
    return null
  }
}

let lastAppearance: AppearanceSettings | null = null
let lastSignature = ''
let lastPaletteSignature = ''

/** Apply an AppearanceSettings object to the document (and cache it for the pre-paint script). */
export function applyAppearance(a: AppearanceSettings): ResolvedAppearance {
  lastAppearance = a
  const resolved = computeAppearance(a)
  const cache: ThemeCache = { vars: resolved.vars, attrs: resolved.attrs }
  const signature = JSON.stringify(cache)
  if (signature !== lastSignature) {
    // Cross-fade only when colours change (not for font/size tweaks) and never on the first apply.
    const paletteSignature = JSON.stringify(resolved.palette) + resolved.attrs['data-dark']
    const reduce = !!a.reduce_motion || !!motionQuery?.matches
    const fade = !reduce && lastPaletteSignature !== '' && paletteSignature !== lastPaletteSignature
    applyCache(cache, { fade })
    writeCache(cache)
    lastSignature = signature
    lastPaletteSignature = paletteSignature
  }
  activeThemeId.value = resolved.theme.id
  return resolved
}

let mediaListenersBound = false
export function bindMediaListeners() {
  if (mediaListenersBound || !darkQuery) return
  mediaListenersBound = true
  const onChange = () => {
    if (systemPrefersDark.value === darkQuery.matches) return
    systemPrefersDark.value = darkQuery.matches
    if (lastAppearance && lastAppearance.theme === 'auto') applyAppearance(lastAppearance)
  }
  if (darkQuery.addEventListener) darkQuery.addEventListener('change', onChange)
  else darkQuery.addListener(onChange)
  // Belt and braces: some environments don't emit 'change' (e.g. while the tab was hidden).
  document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && onChange())
  window.addEventListener('focus', onChange)
}
