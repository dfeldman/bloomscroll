<script setup lang="ts">
/**
 * One row in the sidebar. OWNED BY FE-SHELL.
 * Props: to, label, icon?, count?, active? (explicit; otherwise exact route match), warning? (tooltip text),
 *        nested? (indented feed row), muted? (de-emphasise when no unread)
 * Slots: leading (replaces icon, e.g. FeedArt), trailing (after the badge)
 */
import type { Component } from 'vue'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import { TriangleAlert } from 'lucide-vue-next'
import UnreadBadge from '@/components/ui/UnreadBadge.vue'

withDefaults(
  defineProps<{
    to: RouteLocationRaw
    label: string
    icon?: Component | null
    count?: number
    active?: boolean
    warning?: string | null
    nested?: boolean
    muted?: boolean
  }>(),
  { count: 0, active: undefined },
)
</script>

<template>
  <RouterLink v-slot="{ href, navigate, isExactActive }" :to="to" custom>
    <a
      :href="href"
      class="nav-item"
      :class="{ active: active ?? isExactActive, nested, muted: muted && !count }"
      :aria-current="(active ?? isExactActive) ? 'page' : undefined"
      @click="navigate"
    >
      <span class="lead">
        <slot name="leading">
          <component :is="icon" v-if="icon" :size="18" :stroke-width="1.85" />
        </slot>
      </span>
      <span class="label">{{ label }}</span>
      <span v-if="warning" class="warn" :title="warning" :aria-label="`Feed error: ${warning}`"><TriangleAlert :size="13" :stroke-width="2.2" /></span>
      <UnreadBadge :count="count" :active="active ?? isExactActive" />
      <slot name="trailing" />
    </a>
  </RouterLink>
</template>

<style scoped>
.nav-item {
  position: relative; display: flex; align-items: center; gap: 10px;
  min-height: 34px; padding: 0 6px 0 10px; border-radius: var(--radius-md);
  color: var(--text-2); font-size: var(--fs-sm); font-weight: 520; text-decoration: none;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
  user-select: none; -webkit-user-select: none;
}
.nav-item:hover { background: var(--surface-hover); color: var(--text); text-decoration: none; }
.nav-item.active { background: var(--surface); color: var(--text); font-weight: 600; box-shadow: var(--shadow-sm), 0 0 0 1px var(--border); }
.nav-item.active .lead { color: var(--accent); }
.nav-item.nested { min-height: 32px; padding-left: 12px; font-weight: 480; }
.nav-item.muted .label { color: var(--text-3); }
.nav-item.muted:hover .label, .nav-item.muted.active .label { color: var(--text); }
.lead { width: 20px; height: 20px; display: grid; place-items: center; flex: none; color: var(--text-3); transition: color var(--dur-fast) var(--ease); }
.nav-item:hover .lead { color: var(--text-2); }
.label { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.warn { display: grid; place-items: center; color: var(--warning); flex: none; }
@media (pointer: coarse) {
  .nav-item { min-height: 42px; font-size: var(--fs-md); }
  .nav-item.nested { min-height: 40px; }
}
</style>
