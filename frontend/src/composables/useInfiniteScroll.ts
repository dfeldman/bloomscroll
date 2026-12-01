// Infinite scroll via an IntersectionObserver sentinel. OWNED BY FE-READ.
//
//   const sentinel = ref<HTMLElement | null>(null)
//   useInfiniteScroll(sentinel, () => store.loadMore(), { enabled: computed(() => store.hasMore && !store.loadingMore) })
//
// The observer uses the viewport as root, which works whether the page or an inner container
// scrolls (intersection is clipped by scrolling ancestors). While the sentinel stays visible and
// `enabled` is true, `onLoad` is called again each time `enabled` flips back to true.
import { onBeforeUnmount, ref, watch, type Ref } from 'vue'

export function useInfiniteScroll(
  target: Ref<HTMLElement | null>,
  onLoad: () => unknown,
  opts: { enabled?: Ref<boolean>; rootMargin?: string } = {},
) {
  const visible = ref(false)
  let io: IntersectionObserver | null = null

  function disconnect() {
    io?.disconnect()
    io = null
  }

  watch(
    target,
    (el) => {
      disconnect()
      visible.value = false
      if (!el || typeof IntersectionObserver === 'undefined') return
      io = new IntersectionObserver(
        (entries) => {
          for (const e of entries) visible.value = e.isIntersecting
        },
        { rootMargin: opts.rootMargin ?? '0px 0px 1200px 0px' },
      )
      io.observe(el)
    },
    { immediate: true, flush: 'post' },
  )

  watch(
    () => visible.value && (opts.enabled?.value ?? true),
    (go) => {
      if (go) onLoad()
    },
    { immediate: true },
  )

  onBeforeUnmount(disconnect)
  return { visible }
}
