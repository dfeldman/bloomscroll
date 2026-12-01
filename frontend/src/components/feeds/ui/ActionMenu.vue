<script setup lang="ts">
// Lightweight popover menu (local to FE-MANAGE). Items: {label, icon, danger?, run}.
import { onBeforeUnmount, ref, watch, type Component } from 'vue'
import { Ellipsis } from 'lucide-vue-next'

export interface MenuItem {
  label: string
  icon?: Component
  danger?: boolean
  disabled?: boolean
  run: () => void
}
defineProps<{ items: MenuItem[]; label?: string }>()
const open = ref(false)
const root = ref<HTMLElement | null>(null)

function onDoc(e: Event) {
  if (root.value && !root.value.contains(e.target as Node)) open.value = false
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') open.value = false
}
watch(open, (o) => {
  if (o) {
    document.addEventListener('pointerdown', onDoc, true)
    document.addEventListener('keydown', onKey)
  } else {
    document.removeEventListener('pointerdown', onDoc, true)
    document.removeEventListener('keydown', onKey)
  }
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDoc, true)
  document.removeEventListener('keydown', onKey)
})
function pick(it: MenuItem) {
  if (it.disabled) return
  open.value = false
  it.run()
}
</script>

<template>
  <div ref="root" class="am">
    <button
      type="button"
      class="icon-btn"
      :aria-label="label ?? 'More actions'"
      aria-haspopup="menu"
      :aria-expanded="open"
      @click.stop="open = !open"
    >
      <slot name="trigger"><Ellipsis :size="18" /></slot>
    </button>
    <Transition name="am">
      <div v-if="open" class="am-menu" role="menu">
        <button
          v-for="it in items"
          :key="it.label"
          type="button"
          role="menuitem"
          :class="{ danger: it.danger }"
          :disabled="it.disabled"
          @click.stop="pick(it)"
        >
          <component :is="it.icon" v-if="it.icon" :size="16" />
          <span>{{ it.label }}</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.am { position: relative; }
.am-menu {
  position: absolute; right: 0; top: calc(100% + 4px); z-index: 40; min-width: 210px; padding: 6px;
  background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); box-shadow: var(--shadow-lg);
  display: flex; flex-direction: column; transform-origin: top right;
}
.am-menu button {
  display: flex; align-items: center; gap: var(--space-3); min-height: 40px; padding: 0 var(--space-3);
  border: none; background: transparent; border-radius: var(--radius-md); color: var(--text); cursor: pointer;
  font-size: var(--fs-sm); text-align: left; white-space: nowrap;
}
.am-menu button svg { color: var(--text-3); }
.am-menu button:hover { background: var(--surface-hover); }
.am-menu button.danger { color: var(--danger); }
.am-menu button.danger svg { color: var(--danger); }
.am-menu button:disabled { opacity: 0.45; cursor: default; }
.am-enter-active, .am-leave-active { transition: opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease); }
.am-enter-from, .am-leave-to { opacity: 0; transform: scale(0.96) translateY(-4px); }
</style>
