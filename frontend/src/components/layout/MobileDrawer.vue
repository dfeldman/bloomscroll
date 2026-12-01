<script setup lang="ts">
/**
 * MobileDrawer — slide-in panel from the left with backdrop; drag/swipe left to dismiss. OWNED BY FE-SHELL.
 * Props: open: boolean. Emits: close. Slot: default (the sidebar).
 */
import { onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const panel = ref<HTMLElement | null>(null)
const dx = ref(0)
let startX = 0
let startY = 0
let tracking: 'undecided' | 'h' | 'v' | null = null

function onStart(e: TouchEvent) {
  const t = e.touches[0]!
  startX = t.clientX
  startY = t.clientY
  tracking = 'undecided'
}
function onMove(e: TouchEvent) {
  if (!tracking) return
  const t = e.touches[0]!
  const mx = t.clientX - startX
  const my = t.clientY - startY
  if (tracking === 'undecided') {
    if (Math.abs(mx) < 8 && Math.abs(my) < 8) return
    tracking = Math.abs(mx) > Math.abs(my) && mx < 0 ? 'h' : 'v'
  }
  if (tracking === 'h') dx.value = Math.min(0, mx)
}
function onEnd() {
  if (tracking === 'h') {
    const w = panel.value?.offsetWidth ?? 300
    if (-dx.value > Math.min(90, w * 0.3)) emit('close')
  }
  tracking = null
  dx.value = 0
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') emit('close')
}
watch(
  () => props.open,
  (o) => {
    document.body.style.overflow = o ? 'hidden' : ''
    if (o) document.addEventListener('keydown', onKey)
    else document.removeEventListener('keydown', onKey)
  },
)
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="open" class="drawer-root" @touchstart.passive="onStart" @touchmove.passive="onMove" @touchend="onEnd" @touchcancel="onEnd">
        <div class="backdrop" :style="dx ? { opacity: String(1 + dx / 320) } : undefined" @click="emit('close')" />
        <aside
          ref="panel"
          class="panel"
          :class="{ dragging: dx !== 0 }"
          :style="dx ? { transform: `translateX(${dx}px)` } : undefined"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation"
        >
          <slot />
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.drawer-root { position: fixed; inset: 0; z-index: 90; }
.backdrop { position: absolute; inset: 0; background: var(--overlay); -webkit-backdrop-filter: blur(2px); backdrop-filter: blur(2px); }
.panel {
  position: absolute; top: 0; bottom: 0; left: 0;
  width: min(var(--sidebar-width), 86vw);
  padding-left: var(--safe-left);
  background: var(--bg-elevated);
  box-shadow: var(--shadow-lg);
  border-right: 1px solid var(--border);
  border-radius: 0 var(--radius-xl) var(--radius-xl) 0;
  overflow: hidden;
  transition: transform var(--dur-slow) var(--ease);
  will-change: transform;
}
.panel.dragging { transition: none; }
.drawer-enter-active, .drawer-leave-active { transition: opacity var(--dur-slow) var(--ease); }
.drawer-enter-active .backdrop, .drawer-leave-active .backdrop { transition: opacity var(--dur-slow) var(--ease); }
.drawer-enter-from .backdrop, .drawer-leave-to .backdrop { opacity: 0; }
.drawer-enter-from .panel, .drawer-leave-to .panel { transform: translateX(-104%); }
</style>
