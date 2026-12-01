// OWNED BY FE-THEME. Contract: export installTheme(): void — called once after pinia is installed.
// It watches useSessionStore().appearance and applies CSS variables/attributes on <html>, and caches
// the resolved result in localStorage 'bloomscroll.themeCache' as
// { vars: Record<string,string>, attrs: Record<string,string> } for the pre-paint script in index.html.
import { watch } from 'vue'
import { useSessionStore } from '@/stores/session'
import { applyAppearance, applyCache, bindMediaListeners, readCache } from './engine'
import { auditPalette } from './generate'
import { builtinThemes } from './themes'

export * from './color'
export * from './fonts'
export * from './themes'
export * from './generate'
export * from './io'
export {
  CACHE_KEY,
  activeThemeId,
  allThemes,
  applyAppearance,
  computeAppearance,
  customToDef,
  findTheme,
  paletteToVars,
  resolveTheme,
  scopedThemeStyle,
  systemPrefersDark,
  type ResolvedAppearance,
  type ThemeCache,
} from './engine'

let installed = false

export function installTheme(): void {
  if (installed) return
  installed = true

  // 1. Re-apply whatever the pre-paint script applied (idempotent; also restores the meta theme-color).
  const cache = readCache()
  if (cache) applyCache(cache)

  bindMediaListeners()

  // 2. Follow the session's appearance settings. Not immediate when a cache exists, so the cached
  //    theme isn't replaced by defaults while settings are still loading (or the backend is down).
  const session = useSessionStore()
  watch(() => session.appearance, (a) => a && applyAppearance(a), { deep: true, immediate: !cache })

  if (import.meta.env.DEV) {
    for (const t of builtinThemes) {
      const issues = auditPalette(t.palette)
      if (issues.length) console.warn(`[theme] "${t.id}" has contrast issues:`, issues)
    }
  }
}
