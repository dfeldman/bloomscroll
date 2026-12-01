<script setup lang="ts">
/**
 * Avatar — user initials in a coloured circle. OWNED BY FE-SHELL.
 * Props:
 *   name: string            user name (initials derived from it)
 *   color?: string | null   background (#rrggbb, e.g. user.avatar_color); falls back to the accent
 *   size?: number           px (default 32)
 *   ring?: boolean          draw a separating ring (for stacked / active avatars)
 */
import { computed } from 'vue'
const props = withDefaults(defineProps<{ name: string; color?: string | null; size?: number; ring?: boolean }>(), { size: 32 })
const initials = computed(() => {
  const w = (props.name || '?').trim().split(/\s+/).filter(Boolean)
  return ((w[0]?.[0] ?? '?') + (w.length > 1 ? (w[w.length - 1]?.[0] ?? '') : '')).toUpperCase()
})
</script>

<template>
  <span
    class="avatar"
    :class="{ ring }"
    :style="{ width: size + 'px', height: size + 'px', fontSize: Math.max(10, size * 0.4) + 'px', '--av': color || 'var(--accent)' }"
    :title="name"
    aria-hidden="true"
  >{{ initials }}</span>
</template>

<style scoped>
.avatar {
  display: inline-grid; place-items: center; flex: none; border-radius: 50%;
  background: linear-gradient(145deg, color-mix(in oklab, var(--av) 88%, white), color-mix(in oklab, var(--av) 85%, black));
  color: white; font-weight: 650; letter-spacing: -0.02em; line-height: 1; user-select: none;
  box-shadow: inset 0 0 0 1px color-mix(in oklab, black 10%, transparent);
  text-shadow: 0 1px 1px rgba(0, 0, 0, 0.15);
}
.avatar.ring { box-shadow: 0 0 0 2px var(--bg-elevated), 0 0 0 3.5px color-mix(in oklab, var(--av) 70%, transparent); }
</style>
