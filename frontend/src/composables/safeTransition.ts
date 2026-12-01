/**
 * Frame-independent swap transitions.
 *
 * Vue's CSS-class transitions wait for requestAnimationFrame + `transitionend`. Background / hidden
 * tabs pause rAF, so a `<Transition mode="out-in">` could sit forever with the old content gone and
 * the new content not yet inserted (blank page), and a plain enter could stay stuck at `enter-from`
 * (opacity 0). These hooks follow the pattern of App.vue's boot transition instead: the visual is a
 * Web Animation, completion is driven by a plain timer, and the animation is cancelled on completion
 * so a stalled timeline can never leave an element invisible. Leaves are instant (the outgoing
 * element is removed at once), so no `mode` is needed and old/new never overlap.
 *
 *   <Transition :css="false" @enter="swapEnter" @leave="swapLeave"> … </Transition>
 *
 * Skipped entirely when the document is hidden or motion is reduced (OS setting or the app's
 * `:root[data-reduce-motion]`).
 */

export function motionAllowed(): boolean {
  if (typeof document === 'undefined' || document.hidden) return false
  if (document.documentElement.hasAttribute('data-reduce-motion')) return false
  return !(typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches)
}

function fadeIn(el: Element, done: () => void, duration: number, dy: number) {
  const node = el as HTMLElement
  if (!motionAllowed() || typeof node.animate !== 'function') return done()
  // dy = 0 animates opacity only: even a transform animation to `none` would make the element a
  // containing block for position:fixed descendants while it runs (route views rely on fixed bars).
  const frames: Keyframe[] = dy
    ? [{ opacity: 0, transform: `translateY(${dy}px)` }, { opacity: 1, transform: 'none' }]
    : [{ opacity: 0 }, { opacity: 1 }]
  const anim = node.animate(frames, { duration, easing: 'cubic-bezier(0.2, 0.7, 0.2, 1)' })
  setTimeout(() => {
    anim.cancel()
    done()
  }, duration + 20)
}

/** Fade (and lift `dy` px) in over `duration` ms. */
export function makeSwapEnter(duration = 220, dy = 6) {
  return (el: Element, done: () => void) => fadeIn(el, done, duration, dy)
}

/** Default page/tab swap: 220ms fade + 6px lift. */
export const swapEnter = makeSwapEnter()
/** Subtle swap for small elements (pills, header title/search). */
export const swapEnterFast = makeSwapEnter(150, 3)
/** Remove the outgoing element immediately. */
export const swapLeave = (_el: Element, done: () => void) => done()
