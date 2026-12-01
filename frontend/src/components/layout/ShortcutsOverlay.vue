<script setup lang="ts">
/** Keyboard shortcuts help (ui.shortcutsOpen; toggled with `?`). OWNED BY FE-SHELL. */
import { useUiStore } from '@/stores/ui'
import BaseModal from '@/components/ui/BaseModal.vue'
import { SHORTCUTS } from '@/composables/useKeyboard'

const ui = useUiStore()

// Reading shortcuts come from FE-READ's useKeyboard (single source of truth); shell adds its own.
const SHELL: { keys: string[]; label: string }[] = [
  { keys: ['['], label: 'Toggle sidebar' },
  { keys: ['Space'], label: 'Play / pause (podcast pages & player)' },
]
const all = [...SHORTCUTS, ...SHELL.filter((x) => !SHORTCUTS.some((s) => s.keys.join() === x.keys.join()))]
const isApp = (k: string[]) => ['/', '?', '[', 'Space'].includes(k[0]!)
const groups = [
  { title: 'Reading', keys: all.filter((s) => s.keys[0] !== 'g' && !isApp(s.keys)) },
  { title: 'Go to', keys: all.filter((s) => s.keys[0] === 'g') },
  { title: 'App', keys: all.filter((s) => isApp(s.keys)) },
].filter((g) => g.keys.length)
const pretty = (k: string) => ({ Shift: '⇧', Enter: '↵', Escape: 'Esc' })[k] ?? k
const sep = (keys: string[]) => (keys[0] === 'g' ? 'then' : keys[0] === 'Shift' ? '' : keys.length > 2 || keys[0] === 'o' ? '/' : '')
</script>

<template>
  <BaseModal :open="ui.shortcutsOpen" title="Keyboard shortcuts" size="lg" @close="ui.shortcutsOpen = false">
    <div class="groups">
      <section v-for="g in groups" :key="g.title" class="group">
        <h3 class="eyebrow">{{ g.title }}</h3>
        <dl>
          <div v-for="s in g.keys" :key="s.label" class="row-k">
            <dt>{{ s.label }}</dt>
            <dd>
              <template v-for="(key, i) in s.keys" :key="key">
                <span v-if="i > 0 && sep(s.keys)" class="then">{{ sep(s.keys) }}</span>
                <kbd class="kbd">{{ pretty(key) }}</kbd>
              </template>
            </dd>
          </div>
        </dl>
      </section>
    </div>
  </BaseModal>
</template>

<style scoped>
.groups { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--space-5) var(--space-6); padding-top: var(--space-2); }
.group h3 { margin: 0 0 var(--space-2); }
dl { margin: 0; }
.row-k { display: flex; align-items: center; justify-content: space-between; gap: var(--space-3); padding: 7px 0; border-bottom: 1px solid var(--border); }
.row-k:last-child { border-bottom: 0; }
dt { font-size: var(--fs-sm); color: var(--text-2); }
dd { margin: 0; display: flex; align-items: center; gap: 4px; flex: none; }
.then { font-size: 11px; color: var(--text-3); margin: 0 2px; }
</style>
