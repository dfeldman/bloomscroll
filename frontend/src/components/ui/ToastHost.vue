<script setup lang="ts">
/**
 * ToastHost — renders useUiStore().toasts. Mounted ONCE by App.vue; other code just calls
 *   useUiStore().toast('Saved', 'success' | 'error' | 'info', { label: 'Undo', run: () => … })
 * Toasts stack bottom-right on desktop and bottom-center on mobile (above tab bar + mini player).
 * No props.
 */
import { CircleCheck, CircleAlert, Info, X } from 'lucide-vue-next'
import { useUiStore, type Toast } from '@/stores/ui'

const ui = useUiStore()
const icons = { success: CircleCheck, error: CircleAlert, info: Info }

function runAction(t: Toast) {
  t.action?.run()
  ui.dismiss(t.id)
}
</script>

<template>
  <div class="toast-host" aria-live="polite" aria-relevant="additions">
    <TransitionGroup name="toast" tag="div" class="toast-stack">
      <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="`k-${t.kind}`" :role="t.kind === 'error' ? 'alert' : 'status'">
        <component :is="icons[t.kind]" class="t-icon" :size="18" :stroke-width="2.2" />
        <span class="t-msg">{{ t.message }}</span>
        <button v-if="t.action" class="t-action" @click="runAction(t)">{{ t.action.label }}</button>
        <button class="t-close" aria-label="Dismiss" @click="ui.dismiss(t.id)"><X :size="15" /></button>
      </div>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toast-host {
  position: fixed; z-index: 200; pointer-events: none;
  right: max(var(--space-5), var(--safe-right)); bottom: calc(var(--app-bottom-offset) + var(--space-5));
  width: min(400px, calc(100vw - 2 * var(--space-4)));
}
.toast-stack { display: flex; flex-direction: column-reverse; gap: var(--space-2); position: relative; }
.toast {
  pointer-events: auto;
  display: flex; align-items: center; gap: var(--space-3);
  min-height: 48px; padding: 8px 8px 8px 14px;
  border-radius: var(--radius-lg);
  background: color-mix(in oklab, var(--text) 92%, var(--bg));
  color: var(--bg);
  box-shadow: var(--shadow-lg);
  font-size: var(--fs-sm); font-weight: 520; line-height: 1.35;
  -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px);
}
.t-icon { flex: none; }
.k-success .t-icon { color: color-mix(in oklab, var(--success) 75%, var(--bg)); }
.k-error .t-icon { color: color-mix(in oklab, var(--danger) 75%, var(--bg)); }
.k-info .t-icon { color: color-mix(in oklab, var(--accent) 70%, var(--bg)); }
.k-error { box-shadow: var(--shadow-lg), inset 3px 0 0 var(--danger); }
.t-msg { flex: 1; min-width: 0; padding: 4px 0; }
.t-action {
  flex: none; height: 32px; padding: 0 12px; border: 0; border-radius: var(--radius-sm); cursor: pointer;
  background: color-mix(in oklab, var(--bg) 14%, transparent); color: color-mix(in oklab, var(--accent) 55%, var(--bg));
  font-weight: 650; font-size: var(--fs-sm);
  transition: background var(--dur-fast) var(--ease);
}
.t-action:hover { background: color-mix(in oklab, var(--bg) 24%, transparent); }
.t-close {
  flex: none; width: 32px; height: 32px; display: grid; place-items: center; border: 0; border-radius: var(--radius-sm);
  background: transparent; color: color-mix(in oklab, var(--bg) 60%, transparent); cursor: pointer;
}
.t-close:hover { color: var(--bg); background: color-mix(in oklab, var(--bg) 12%, transparent); }

.toast-enter-active { transition: transform var(--dur-slow) var(--ease-spring), opacity var(--dur) var(--ease); }
.toast-leave-active { transition: transform var(--dur) var(--ease), opacity var(--dur) var(--ease); position: absolute; right: 0; left: 0; }
.toast-move { transition: transform var(--dur) var(--ease); }
.toast-enter-from { opacity: 0; transform: translateY(16px) scale(0.96); }
.toast-leave-to { opacity: 0; transform: translateX(24px); }

@media (max-width: 767px) {
  .toast-host { right: 0; left: 0; margin: 0 auto; bottom: calc(var(--app-bottom-offset) + var(--space-3)); }
  .toast-leave-to { transform: translateY(12px) scale(0.96); }
}
</style>
