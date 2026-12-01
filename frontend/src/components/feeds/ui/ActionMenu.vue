<script setup lang="ts">
// Row "…" menu (local to FE-MANAGE). Items: {label, icon, danger?, disabled?, run}.
// Thin adapter over the shared DropdownMenu so the menu is teleported above sticky chrome and the
// mini player, flips upward near the bottom of the viewport, and becomes a bottom sheet on phones.
import { computed, type Component } from 'vue'
import { Ellipsis } from 'lucide-vue-next'
import DropdownMenu, { type MenuEntry } from '@/components/ui/DropdownMenu.vue'

export interface MenuItem {
  label: string
  icon?: Component
  danger?: boolean
  disabled?: boolean
  run: () => void
}
const props = defineProps<{ items: MenuItem[]; label?: string; title?: string }>()

const entries = computed<MenuEntry[]>(() =>
  props.items.map((it) => ({ label: it.label, icon: it.icon, danger: it.danger, disabled: it.disabled, onSelect: it.run })),
)
</script>

<template>
  <DropdownMenu :items="entries" align="end" :width="210" :label="label" :sheet-title="title">
    <template #trigger="{ toggle, attrs }">
      <button type="button" class="icon-btn" :aria-label="label ?? 'More actions'" v-bind="attrs" @click.stop="toggle">
        <slot name="trigger"><Ellipsis :size="18" /></slot>
      </button>
    </template>
  </DropdownMenu>
</template>
