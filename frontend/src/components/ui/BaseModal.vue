<script setup lang="ts">
/**
 * BaseModal — shared dialog. Props/emits are a CONTRACT (see docs/ARCHITECTURE.md). OWNED BY FE-SHELL.
 * Centered card on desktop; bottom sheet (with grab handle, swipe-down to dismiss) on screens < 640px.
 * Props:
 *   open: boolean
 *   title?: string               header title (omit for a header-less dialog; Esc/backdrop still close)
 *   size?: 'sm'|'md'|'lg'        max widths 420 / 560 / 820px (default 'md')
 * Emits:  close   — on Esc, backdrop click, close button, or swipe-down on mobile
 * Slots:  default (body, scrollable) · footer (right-aligned actions, sticky at bottom)
 * Behaviour: locks page scroll while open, focuses the dialog, restores focus on close, traps Tab.
 */
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(defineProps<{ open: boolean; title?: string; size?: 'sm' | 'md' | 'lg' }>(), { size: 'md' })
const emit = defineEmits<{ close: [] }>()

const dialog = ref<HTMLElement | null>(null)
const dragY = ref(0)
let restoreFocus: HTMLElement | null = null
let openCount = 0 // locks held by this instance

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    e.stopPropagation()
    emit('close')
  } else if (e.key === 'Tab' && dialog.value) {
    const els = Array.from(dialog.value.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => el.offsetParent !== null)
    if (!els.length) return
    const first = els[0]!
    const last = els[els.length - 1]!
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }
}

function lock(on: boolean) {
  const b = document.body
  if (on) {
    openCount++
    const n = Number(b.dataset.modalLocks || 0) + 1
    b.dataset.modalLocks = String(n)
    b.style.overflow = 'hidden'
  } else if (openCount > 0) {
    openCount--
    const n = Math.max(0, Number(b.dataset.modalLocks || 1) - 1)
    b.dataset.modalLocks = String(n)
    if (n === 0) b.style.overflow = ''
  }
}

watch(
  () => props.open,
  async (o) => {
    if (o) {
      restoreFocus = document.activeElement as HTMLElement | null
      document.addEventListener('keydown', onKey)
      lock(true)
      await nextTick()
      const auto = dialog.value?.querySelector<HTMLElement>('[autofocus]')
      ;(auto ?? dialog.value)?.focus({ preventScroll: true })
    } else {
      document.removeEventListener('keydown', onKey)
      lock(false)
      dragY.value = 0
      restoreFocus?.focus?.({ preventScroll: true })
      restoreFocus = null
    }
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  lock(false)
})

// --- swipe-down to dismiss (mobile sheet) ---
let startY = 0
let dragging = false
function onTouchStart(e: TouchEvent) {
  const body = dialog.value?.querySelector('.modal-body')
  if (body && body.scrollTop > 0 && body.contains(e.target as Node)) return
  startY = e.touches[0]!.clientY
  dragging = true
}
function onTouchMove(e: TouchEvent) {
  if (!dragging) return
  dragY.value = Math.max(0, e.touches[0]!.clientY - startY)
}
function onTouchEnd() {
  if (!dragging) return
  dragging = false
  if (dragY.value > 110) emit('close')
  else dragY.value = 0
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
        <div
          ref="dialog"
          class="modal"
          :class="[`modal-${size}`, { dragging: dragY > 0 }]"
          :style="dragY ? { transform: `translateY(${dragY}px)` } : undefined"
          role="dialog"
          aria-modal="true"
          :aria-label="title"
          tabindex="-1"
          @touchstart.passive="onTouchStart"
          @touchmove.passive="onTouchMove"
          @touchend="onTouchEnd"
          @touchcancel="onTouchEnd"
        >
          <div class="grab" aria-hidden="true" />
          <header v-if="title" class="modal-head">
            <h2>{{ title }}</h2>
            <button class="icon-btn close" aria-label="Close" @click="emit('close')"><X :size="18" /></button>
          </header>
          <div class="modal-body scroll-y" :class="{ 'no-head': !title }"><slot /></div>
          <footer v-if="$slots.footer" class="modal-foot"><slot name="footer" /></footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-backdrop {
  position: fixed; inset: 0; z-index: 100; background: var(--overlay);
  display: grid; place-items: center; padding: var(--space-4);
  -webkit-backdrop-filter: blur(6px) saturate(1.1); backdrop-filter: blur(6px) saturate(1.1);
}
.modal {
  position: relative; width: 100%; max-height: min(86vh, 900px); display: flex; flex-direction: column;
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-xl);
  box-shadow: var(--shadow-lg), 0 0 0 1px color-mix(in oklab, var(--text) 4%, transparent);
  outline: none;
}
.modal:focus-visible { box-shadow: var(--shadow-lg); }
.modal-sm { max-width: 420px; }
.modal-md { max-width: 560px; }
.modal-lg { max-width: 820px; }
.grab { display: none; }
.modal-head {
  display: flex; align-items: center; justify-content: space-between; gap: var(--space-3);
  padding: var(--space-4) var(--space-3) var(--space-2) var(--space-5);
}
.modal-head h2 { margin: 0; font-size: var(--fs-lg); font-weight: 650; letter-spacing: -0.01em; }
.close { width: 34px; height: 34px; border-radius: 999px; }
.modal-body { padding: var(--space-2) var(--space-5) var(--space-5); flex: 1 1 auto; min-height: 0; }
.modal-body.no-head { padding-top: var(--space-5); }
.modal-foot {
  display: flex; justify-content: flex-end; flex-wrap: wrap; gap: var(--space-2);
  padding: var(--space-3) var(--space-5) var(--space-4); border-top: 1px solid var(--border);
  background: color-mix(in oklab, var(--surface-2) 60%, var(--surface));
  border-radius: 0 0 var(--radius-xl) var(--radius-xl);
}
.modal-enter-active, .modal-leave-active { transition: opacity var(--dur) var(--ease); }
.modal-enter-active .modal { transition: transform var(--dur-slow) var(--ease-spring), opacity var(--dur) var(--ease); }
.modal-leave-active .modal { transition: transform var(--dur) var(--ease), opacity var(--dur) var(--ease); }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from .modal, .modal-leave-to .modal { transform: translateY(14px) scale(0.97); opacity: 0; }
@media (max-width: 640px) {
  .modal-backdrop { place-items: end stretch; padding: 0; padding-top: var(--safe-top); }
  .modal {
    max-width: none; max-height: 92vh; max-height: 92dvh;
    border-radius: var(--radius-xl) var(--radius-xl) 0 0; border-bottom: 0;
    padding-bottom: var(--safe-bottom);
    transition: transform var(--dur) var(--ease);
  }
  .modal.dragging { transition: none; }
  .grab { display: block; width: 40px; height: 5px; border-radius: 999px; background: var(--border-strong); margin: 8px auto 0; flex: none; }
  .modal-head { padding-top: var(--space-2); }
  .modal-foot { border-radius: 0; }
  .modal-foot > :deep(.btn) { flex: 1 1 auto; }
  .modal-enter-active .modal { transition: transform var(--dur-slow) var(--ease); }
  .modal-enter-from .modal, .modal-leave-to .modal { transform: translateY(100%); opacity: 1; }
}
</style>
