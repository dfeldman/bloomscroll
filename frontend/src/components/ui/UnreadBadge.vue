<script setup lang="ts">
/**
 * UnreadBadge — unread count pill. Renders nothing when count <= 0 (zero counts are hidden). OWNED BY FE-SHELL.
 * Props:
 *   count: number
 *   variant?: 'subtle' | 'solid' | 'dot'   subtle = muted text pill (sidebar default), solid = accent pill
 *                                          (tab bar / attention), dot = small accent dot without number
 *   max?: number                            cap display, e.g. 999 → "999+" (default 999)
 *   active?: boolean                        use when the parent row is active/highlighted
 */
import { computed } from 'vue'
const props = withDefaults(defineProps<{ count: number; variant?: 'subtle' | 'solid' | 'dot'; max?: number; active?: boolean }>(), {
  variant: 'subtle',
  max: 999,
})
const text = computed(() => (props.count > props.max ? `${props.max}+` : String(props.count)))
</script>

<template>
  <Transition name="badge">
    <span v-if="count > 0" class="badge tabular" :class="[`v-${variant}`, { active }]" :aria-label="`${count} unread`">
      <template v-if="variant !== 'dot'">{{ text }}</template>
    </span>
  </Transition>
</template>

<style scoped>
.badge {
  display: inline-flex; align-items: center; justify-content: center; flex: none;
  font-size: 11.5px; font-weight: 600; line-height: 1; letter-spacing: 0;
  font-variant-numeric: tabular-nums;
}
.v-subtle { min-width: 22px; height: 20px; padding: 0 6px; border-radius: 999px; color: var(--text-3); }
.v-subtle.active { color: var(--accent); background: var(--accent-soft); }
.v-solid {
  min-width: 18px; height: 18px; padding: 0 5px; border-radius: 999px;
  background: var(--accent); color: var(--accent-contrast); font-size: 10.5px; font-weight: 700;
  box-shadow: 0 0 0 2px var(--bg-elevated);
}
.v-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--unread); }
.badge-enter-active, .badge-leave-active { transition: transform var(--dur) var(--ease-spring), opacity var(--dur-fast) var(--ease); }
.badge-enter-from, .badge-leave-to { transform: scale(0.5); opacity: 0; }
</style>
