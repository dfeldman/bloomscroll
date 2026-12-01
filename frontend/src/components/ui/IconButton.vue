<script setup lang="ts">
/**
 * IconButton — square icon-only button with required accessible label and optional tooltip. OWNED BY FE-SHELL.
 *   <IconButton :icon="Star" label="Star" :active="item.starred" @click="…" />
 * Props:
 *   icon: Component                 lucide icon component
 *   label: string                   aria-label (required) — also the tooltip text by default
 *   tooltip?: boolean | string      true (default) shows `label` on hover/focus; string = custom text; false = none
 *   tooltipPlacement?: 'top' | 'bottom' | 'left' | 'right'   (default 'bottom')
 *   shortcut?: string               shown in the tooltip, e.g. "S"
 *   size?: 'sm' | 'md' | 'lg'       32 / 40 / 48px (default 'md'); icon 16 / 19 / 22px
 *   variant?: 'ghost' | 'soft' | 'solid'   (default 'ghost')
 *   active?: boolean                accent-coloured "on" state (aria-pressed is set when provided)
 *   disabled?: boolean
 *   href?: string                   render as <a> (opens in new tab when external)
 *   iconFill?: boolean              fill the icon with currentColor when active (stars, hearts)
 * Emits: native click (attrs fall through).
 */
import { computed, type Component } from 'vue'

const props = withDefaults(
  defineProps<{
    icon: Component
    label: string
    tooltip?: boolean | string
    tooltipPlacement?: 'top' | 'bottom' | 'left' | 'right'
    shortcut?: string
    size?: 'sm' | 'md' | 'lg'
    variant?: 'ghost' | 'soft' | 'solid'
    active?: boolean
    disabled?: boolean
    href?: string
    iconFill?: boolean
  }>(),
  { tooltip: true, tooltipPlacement: 'bottom', size: 'md', variant: 'ghost', active: undefined },
)
const tip = computed(() => (props.tooltip === false ? null : typeof props.tooltip === 'string' ? props.tooltip : props.label))
const iconSize = computed(() => ({ sm: 16, md: 19, lg: 22 })[props.size])
const external = computed(() => !!props.href && /^https?:/i.test(props.href))
</script>

<template>
  <component
    :is="href ? 'a' : 'button'"
    :type="href ? undefined : 'button'"
    :href="href"
    :target="external ? '_blank' : undefined"
    :rel="external ? 'noopener noreferrer' : undefined"
    class="ib"
    :class="[`s-${size}`, `v-${variant}`, { active, 'has-tip': !!tip }, `tip-${tooltipPlacement}`]"
    :aria-label="label"
    :aria-pressed="active === undefined ? undefined : active"
    :disabled="href ? undefined : disabled"
  >
    <component :is="icon" :size="iconSize" :stroke-width="active && iconFill ? 1.8 : 2" :fill="active && iconFill ? 'currentColor' : 'none'" />
    <span v-if="tip" class="tip" role="tooltip">
      {{ tip }}<kbd v-if="shortcut" class="tip-kbd">{{ shortcut }}</kbd>
    </span>
  </component>
</template>

<style scoped>
.ib {
  position: relative; display: inline-grid; place-items: center; flex: none; padding: 0;
  border: 0; border-radius: var(--radius-md); background: transparent; color: var(--text-2); cursor: pointer; text-decoration: none;
  transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);
}
.ib:hover { text-decoration: none; }
.s-sm { width: 32px; height: 32px; border-radius: var(--radius-sm); }
.s-md { width: 40px; height: 40px; }
.s-lg { width: 48px; height: 48px; border-radius: var(--radius-lg); }
.v-ghost:hover { background: var(--surface-hover); color: var(--text); }
.v-soft { background: color-mix(in oklab, var(--text) 6%, transparent); color: var(--text); }
.v-soft:hover { background: color-mix(in oklab, var(--text) 11%, transparent); }
.v-solid { background: var(--accent); color: var(--accent-contrast); box-shadow: 0 4px 12px -4px color-mix(in oklab, var(--accent) 60%, transparent); }
.v-solid:hover { background: color-mix(in oklab, var(--accent) 90%, black); }
.ib.active:not(.v-solid) { color: var(--accent); }
.ib.active.v-soft { background: var(--accent-soft); }
.ib:active { transform: scale(0.9); }
.ib:disabled { opacity: 0.4; cursor: default; pointer-events: none; }
.ib:focus-visible { box-shadow: var(--focus-ring); border-radius: var(--radius-md); }

.tip {
  position: absolute; z-index: 50; pointer-events: none; white-space: nowrap;
  display: inline-flex; align-items: center; gap: 6px;
  padding: 5px 8px; border-radius: var(--radius-sm);
  background: color-mix(in oklab, var(--text) 92%, var(--bg)); color: var(--bg);
  font-size: 12px; font-weight: 550; line-height: 1.2; letter-spacing: 0;
  box-shadow: var(--shadow-md);
  opacity: 0; transition: opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);
}
.tip-kbd {
  font: 600 10.5px/1 var(--font-mono); padding: 2px 4px; border-radius: 4px;
  background: color-mix(in oklab, var(--bg) 18%, transparent); color: inherit;
}
.tip-bottom .tip { top: calc(100% + 6px); left: 50%; transform: translate(-50%, -3px); }
.tip-top .tip { bottom: calc(100% + 6px); left: 50%; transform: translate(-50%, 3px); }
.tip-left .tip { right: calc(100% + 6px); top: 50%; transform: translate(3px, -50%); }
.tip-right .tip { left: calc(100% + 6px); top: 50%; transform: translate(-3px, -50%); }
@media (hover: hover) {
  .has-tip:hover .tip { opacity: 1; transition-delay: 450ms; }
  .tip-bottom.has-tip:hover .tip, .tip-top.has-tip:hover .tip { transform: translate(-50%, 0); }
  .tip-left.has-tip:hover .tip, .tip-right.has-tip:hover .tip { transform: translate(0, -50%); }
}
.has-tip:focus-visible .tip { opacity: 1; }
.tip-bottom.has-tip:focus-visible .tip, .tip-top.has-tip:focus-visible .tip { transform: translate(-50%, 0); }
</style>
