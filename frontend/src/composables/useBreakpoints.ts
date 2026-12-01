// OWNED BY FE-SHELL.
// Reactive layout breakpoints, shared app-wide (one set of media-query listeners).
//
//   const { isMobile, isTablet, isDesktop, isTouch } = useBreakpoints()
//
//   isMobile  — viewport < 768px   (top app bar + bottom tab bar + drawer)
//   isTablet  — 768px … 1023px     (icon rail + overlay sidebar)
//   isDesktop — ≥ 1024px           (persistent sidebar)
//   isTouch   — primary pointer is coarse (finger)
import { computed, type ComputedRef, type Ref } from 'vue'
import { useMediaQuery } from '@vueuse/core'

export const BREAKPOINTS = { tablet: 768, desktop: 1024 } as const

interface Breakpoints {
  isMobile: ComputedRef<boolean>
  isTablet: ComputedRef<boolean>
  isDesktop: ComputedRef<boolean>
  isTouch: Ref<boolean>
}

let shared: Breakpoints | null = null

export function useBreakpoints(): Breakpoints {
  if (shared) return shared
  const geTablet = useMediaQuery(`(min-width: ${BREAKPOINTS.tablet}px)`)
  const geDesktop = useMediaQuery(`(min-width: ${BREAKPOINTS.desktop}px)`)
  const isTouch = useMediaQuery('(pointer: coarse)')
  shared = {
    isMobile: computed(() => !geTablet.value),
    isTablet: computed(() => geTablet.value && !geDesktop.value),
    isDesktop: computed(() => geDesktop.value),
    isTouch,
  }
  return shared
}
