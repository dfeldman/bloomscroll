<script setup lang="ts">
/**
 * DropdownMenu — accessible popover menu. OWNED BY FE-SHELL.
 * Teleported to <body> and positioned next to its trigger (flips up when there is no room);
 * on phones (< 640px) it opens as a bottom action sheet. Closes on outside click, Esc, Tab, scroll-away.
 *
 *   <DropdownMenu :items="[
 *       { label: 'Mark all read', icon: CheckCheck, shortcut: '⇧A', onSelect: markAll },
 *       { divider: true },
 *       { label: 'Unsubscribe', icon: Trash2, danger: true, onSelect: remove },
 *     ]" align="end">
 *     <template #trigger="{ toggle, open, attrs }">
 *       <button class="icon-btn" v-bind="attrs" @click="toggle" aria-label="More"><MoreHorizontal /></button>
 *     </template>
 *   </DropdownMenu>
 *
 * Props:
 *   items?: MenuEntry[]   (see exported types below). Item: { label, icon?, description?, shortcut?, danger?, disabled?,
 *                         checked? (shows a check mark — for radio/checkbox-like menus), to? (router location), onSelect? }
 *                         Divider: { divider: true }. Heading: { heading: 'Sort by' }.
 *   align?: 'start' | 'end'           horizontal alignment to the trigger (default 'end')
 *   placement?: 'bottom' | 'top'      preferred side (default 'bottom'; flips automatically)
 *   width?: number                    min width in px (default 220)
 *   label?: string                    accessible name of the menu (also the sheet title on mobile, unless sheetTitle is set)
 *   sheetTitle?: string | null        visible title of the mobile sheet (e.g. just the feed name); null hides it
 *   sheetOnMobile?: boolean           default true
 * Slots:
 *   trigger { open: boolean, toggle(), openMenu(), close(), attrs }  — bind `attrs` on your button (aria-haspopup/expanded/keydown)
 *   header  { close }   — custom content above the items (e.g. a user list)
 *   footer  { close }   — custom content below the items
 * Emits: select(item), open, close.   Exposes: openMenu(), close(), toggle().
 */
import { computed, nextTick, onBeforeUnmount, ref, watch, type Component } from 'vue'
import { useRouter, type RouteLocationRaw } from 'vue-router'
import { Check } from 'lucide-vue-next'
import { useBreakpoints } from '@/composables/useBreakpoints'

export interface MenuItem {
  label: string
  icon?: Component
  description?: string
  shortcut?: string
  danger?: boolean
  disabled?: boolean
  checked?: boolean
  to?: RouteLocationRaw
  onSelect?: () => void
}
export type MenuEntry = MenuItem | { divider: true } | { heading: string }

const props = withDefaults(
  defineProps<{
    items?: MenuEntry[]
    align?: 'start' | 'end'
    placement?: 'bottom' | 'top'
    width?: number
    label?: string
    sheetTitle?: string | null
    sheetOnMobile?: boolean
  }>(),
  { items: () => [], align: 'end', placement: 'bottom', width: 220, sheetOnMobile: true },
)
const emit = defineEmits<{ select: [item: MenuItem]; open: []; close: [] }>()

const router = useRouter()
const { isMobile } = useBreakpoints()
const open = ref(false)
const anchor = ref<HTMLElement | null>(null)
const menu = ref<HTMLElement | null>(null)
const pos = ref<{ top?: number; bottom?: number; left?: number; right?: number; maxHeight: number }>({ maxHeight: 400 })
const sheet = computed(() => props.sheetOnMobile && isMobile.value)
const sheetHeading = computed(() => (props.sheetTitle === null ? '' : props.sheetTitle || props.label || ''))
const menuId = `dd-${Math.random().toString(36).slice(2, 9)}`

const isItem = (e: MenuEntry): e is MenuItem => 'label' in e
const isDivider = (e: MenuEntry): e is { divider: true } => 'divider' in e

function triggerEl(): HTMLElement | null {
  return (anchor.value?.firstElementChild as HTMLElement | null) ?? anchor.value
}

function position() {
  const t = triggerEl()
  if (!t || sheet.value) return
  const r = t.getBoundingClientRect()
  const vh = window.innerHeight
  const vw = window.innerWidth
  const gap = 6
  const below = vh - r.bottom - 12
  const above = r.top - 12
  const menuH = menu.value?.offsetHeight ?? 280
  const goUp = props.placement === 'top' ? above > Math.min(menuH, 200) || above > below : below < Math.min(menuH, 260) && above > below
  const p: typeof pos.value = { maxHeight: Math.max(160, (goUp ? above : below) - gap) }
  if (goUp) p.bottom = vh - r.top + gap
  else p.top = r.bottom + gap
  if (props.align === 'end') p.right = Math.max(8, vw - r.right)
  else p.left = Math.max(8, Math.min(r.left, vw - props.width - 8))
  pos.value = p
}

function focusItem(dir: 1 | -1 | 'first' | 'last') {
  const els = Array.from(menu.value?.querySelectorAll<HTMLElement>('[role="menuitem"]:not([aria-disabled="true"])') ?? [])
  if (!els.length) return
  const i = els.indexOf(document.activeElement as HTMLElement)
  let n: number
  if (dir === 'first') n = 0
  else if (dir === 'last') n = els.length - 1
  else n = i < 0 ? (dir === 1 ? 0 : els.length - 1) : (i + dir + els.length) % els.length
  els[n]!.focus()
}

async function openMenu(focus: 'first' | 'last' | null = null) {
  if (open.value) return
  open.value = true
  emit('open')
  await nextTick()
  position()
  requestAnimationFrame(position)
  if (focus) focusItem(focus)
  else menu.value?.focus({ preventScroll: true })
}
function close(refocus = false) {
  if (!open.value) return
  open.value = false
  emit('close')
  if (refocus) triggerEl()?.focus({ preventScroll: true })
}
function toggle() {
  if (open.value) close()
  else openMenu()
}

function choose(item: MenuItem) {
  if (item.disabled) return
  close(true)
  emit('select', item)
  if (item.to) router.push(item.to)
  item.onSelect?.()
}

function onTriggerKey(e: KeyboardEvent) {
  if (e.key === 'ArrowDown' || ((e.key === 'Enter' || e.key === ' ') && !open.value)) {
    e.preventDefault()
    openMenu('first')
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    openMenu('last')
  }
}
function onMenuKey(e: KeyboardEvent) {
  switch (e.key) {
    case 'ArrowDown': e.preventDefault(); focusItem(1); break
    case 'ArrowUp': e.preventDefault(); focusItem(-1); break
    case 'Home': e.preventDefault(); focusItem('first'); break
    case 'End': e.preventDefault(); focusItem('last'); break
    case 'Escape': e.preventDefault(); e.stopPropagation(); close(true); break
    case 'Tab': close(); break
  }
}

function onDocPointer(e: PointerEvent) {
  const t = e.target as Node
  if (menu.value?.contains(t) || anchor.value?.contains(t)) return
  close()
}
function onScroll(e: Event) {
  if (menu.value && menu.value.contains(e.target as Node)) return
  position()
}
watch(open, (o) => {
  if (o) {
    document.addEventListener('pointerdown', onDocPointer, true)
    window.addEventListener('resize', position)
    window.addEventListener('scroll', onScroll, true)
  } else {
    document.removeEventListener('pointerdown', onDocPointer, true)
    window.removeEventListener('resize', position)
    window.removeEventListener('scroll', onScroll, true)
  }
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocPointer, true)
  window.removeEventListener('resize', position)
  window.removeEventListener('scroll', onScroll, true)
})

const triggerAttrs = computed(() => ({
  'aria-haspopup': 'menu' as const,
  'aria-expanded': open.value,
  'aria-controls': open.value ? menuId : undefined,
  onKeydown: onTriggerKey,
}))
const menuStyle = computed(() => {
  if (sheet.value) return {}
  const p = pos.value
  const px = (v?: number) => (v == null ? undefined : `${v}px`)
  return { top: px(p.top), bottom: px(p.bottom), left: px(p.left), right: px(p.right), minWidth: `${props.width}px`, maxHeight: `${p.maxHeight}px` }
})
const originClass = computed(() => `${pos.value.bottom != null ? 'up' : 'down'}-${props.align}`)

defineExpose({ openMenu, close, toggle })
</script>

<template>
  <span ref="anchor" class="dd-anchor">
    <slot name="trigger" :open="open" :toggle="toggle" :open-menu="openMenu" :close="close" :attrs="triggerAttrs" />
  </span>
  <Teleport to="body">
    <Transition :name="sheet ? 'dd-sheet' : 'dd-pop'">
      <div v-if="open" class="dd-layer" :class="{ sheet }">
        <div v-if="sheet" class="dd-backdrop" @click="close()" />
        <div
          :id="menuId"
          ref="menu"
          class="dd-menu"
          :class="[originClass, { sheet }]"
          :style="menuStyle"
          role="menu"
          tabindex="-1"
          :aria-label="label"
          @keydown="onMenuKey"
        >
          <div v-if="sheet" class="dd-grab" aria-hidden="true" />
          <div v-if="sheet && sheetHeading" class="dd-sheet-title">{{ sheetHeading }}</div>
          <slot name="header" :close="close" />
          <template v-for="(e, i) in items" :key="i">
            <div v-if="isDivider(e)" class="dd-divider" role="separator" />
            <div v-else-if="!isItem(e)" class="dd-heading">{{ e.heading }}</div>
            <button
              v-else
              type="button"
              role="menuitem"
              class="dd-item"
              :class="{ danger: e.danger, checked: e.checked }"
              :aria-disabled="e.disabled || undefined"
              :tabindex="-1"
              @click="choose(e)"
            >
              <span class="dd-icon">
                <component :is="e.icon" v-if="e.icon" :size="17" :stroke-width="1.9" />
              </span>
              <span class="dd-text">
                <span class="dd-label">{{ e.label }}</span>
                <span v-if="e.description" class="dd-desc">{{ e.description }}</span>
              </span>
              <Check v-if="e.checked" class="dd-check" :size="16" :stroke-width="2.4" />
              <kbd v-else-if="e.shortcut" class="dd-kbd">{{ e.shortcut }}</kbd>
            </button>
          </template>
          <slot name="footer" :close="close" />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.dd-anchor { display: inline-flex; }
.dd-layer { position: fixed; inset: 0; z-index: 150; pointer-events: none; }
.dd-layer.sheet { pointer-events: auto; }
.dd-backdrop { position: absolute; inset: 0; background: var(--overlay); -webkit-backdrop-filter: blur(3px); backdrop-filter: blur(3px); }
.dd-menu {
  position: fixed; pointer-events: auto; overflow-y: auto; overscroll-behavior: contain;
  padding: 5px; max-width: min(360px, calc(100vw - 16px));
  background: color-mix(in oklab, var(--surface) 94%, transparent);
  -webkit-backdrop-filter: blur(20px) saturate(1.6); backdrop-filter: blur(20px) saturate(1.6);
  border: 1px solid var(--border); border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg), 0 0 0 1px color-mix(in oklab, var(--text) 3%, transparent);
  outline: none;
}
.dd-menu.down-end { transform-origin: top right; }
.dd-menu.down-start { transform-origin: top left; }
.dd-menu.up-end { transform-origin: bottom right; }
.dd-menu.up-start { transform-origin: bottom left; }
.dd-item {
  display: flex; align-items: center; gap: 10px; width: 100%; min-height: 36px;
  padding: 6px 10px 6px 8px; border: 0; border-radius: calc(var(--radius-lg) - 5px);
  background: transparent; color: var(--text); text-align: left; cursor: pointer;
  font-size: var(--fs-sm); font-weight: 500;
}
.dd-item:hover, .dd-item:focus-visible { background: var(--surface-hover); box-shadow: none; outline: none; }
.dd-item:focus-visible { background: var(--accent-softer); }
.dd-item[aria-disabled='true'] { opacity: 0.45; cursor: default; }
.dd-item.danger { color: var(--danger); }
.dd-item.danger:hover, .dd-item.danger:focus-visible { background: color-mix(in oklab, var(--danger) 10%, transparent); }
.dd-icon { width: 20px; display: grid; place-items: center; flex: none; color: var(--text-3); }
.dd-item:hover .dd-icon { color: var(--text-2); }
.dd-item.danger .dd-icon { color: inherit; }
.dd-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.dd-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dd-desc { font-size: var(--fs-xs); color: var(--text-3); line-height: 1.35; white-space: normal; }
.dd-check { color: var(--accent); flex: none; }
.dd-kbd { flex: none; font: 500 11px/1 var(--font-mono); color: var(--text-3); padding-left: var(--space-3); }
.dd-divider { height: 1px; margin: 5px 6px; background: var(--border); }
.dd-heading { padding: 8px 10px 4px; font-size: 11px; font-weight: 650; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-3); }
.dd-grab, .dd-sheet-title { display: none; }

/* bottom sheet */
.dd-menu.sheet {
  left: 0; right: 0; bottom: 0; top: auto; max-width: none; max-height: 80vh; max-height: 80dvh;
  padding: 6px 10px calc(10px + var(--safe-bottom));
  border-radius: var(--radius-xl) var(--radius-xl) 0 0; border-bottom: 0;
  background: var(--surface);
}
.sheet .dd-grab { display: block; width: 40px; height: 5px; border-radius: 999px; background: var(--border-strong); margin: 4px auto 8px; }
.sheet .dd-sheet-title {
  display: block; padding: 2px 12px 10px; margin: 0 2px 4px; border-bottom: 1px solid var(--border);
  font-size: var(--fs-sm); font-weight: 650; color: var(--text-2);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.sheet .dd-item { min-height: 50px; font-size: var(--fs-md); padding: 8px 12px; gap: 14px; }
.sheet .dd-icon { width: 22px; }

.dd-pop-enter-active { transition: opacity var(--dur-fast) var(--ease), transform var(--dur) var(--ease-spring); }
.dd-pop-leave-active { transition: opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease); }
.dd-pop-enter-from .dd-menu, .dd-pop-leave-to .dd-menu { opacity: 0; transform: scale(0.95); }
.dd-pop-enter-active .dd-menu, .dd-pop-leave-active .dd-menu { transition: inherit; }
.dd-sheet-enter-active, .dd-sheet-leave-active { transition: opacity var(--dur) var(--ease); }
.dd-sheet-enter-active .dd-menu, .dd-sheet-leave-active .dd-menu { transition: transform var(--dur-slow) var(--ease); }
.dd-sheet-enter-from, .dd-sheet-leave-to { opacity: 0; }
.dd-sheet-enter-from .dd-menu, .dd-sheet-leave-to .dd-menu { transform: translateY(100%); }
</style>
