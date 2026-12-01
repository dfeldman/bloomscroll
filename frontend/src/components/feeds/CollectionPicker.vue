<script setup lang="ts">
// Multi-select chips over library.collections with inline "New collection" creation.
import { nextTick, ref } from 'vue'
import { Check, Plus } from 'lucide-vue-next'
import type { ID } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { useUiStore } from '@/stores/ui'
import Spinner from '@/components/ui/Spinner.vue'
import { collectionIcon, guessIcon, randomSwatch } from './icons'
import { errorMessage } from './util'

const model = defineModel<ID[]>({ required: true })
const library = useLibraryStore()
const ui = useUiStore()

const creating = ref(false)
const newName = ref('')
const saving = ref(false)
const input = ref<HTMLInputElement | null>(null)

function toggle(id: ID) {
  model.value = model.value.includes(id) ? model.value.filter((x) => x !== id) : [...model.value, id]
}
async function startCreate() {
  creating.value = true
  await nextTick()
  input.value?.focus()
}
async function create() {
  const name = newName.value.trim()
  if (!name) {
    creating.value = false
    return
  }
  const existing = library.collections.find((c) => c.name.toLowerCase() === name.toLowerCase())
  if (existing) {
    if (!model.value.includes(existing.id)) model.value = [...model.value, existing.id]
    newName.value = ''
    creating.value = false
    return
  }
  saving.value = true
  try {
    const c = await library.createCollection({ name, color: randomSwatch(name), icon: guessIcon(name) })
    model.value = [...model.value, c.id]
    newName.value = ''
    creating.value = false
  } catch (e) {
    ui.toast(errorMessage(e, 'Could not create collection'), 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="picker">
    <button
      v-for="c in library.collections"
      :key="c.id"
      type="button"
      class="pchip"
      :class="{ on: model.includes(c.id) }"
      :style="{ '--c': c.color || 'var(--accent)' }"
      :aria-pressed="model.includes(c.id)"
      @click="toggle(c.id)"
    >
      <span class="ico">
        <Check v-if="model.includes(c.id)" :size="13" :stroke-width="3" />
        <component :is="collectionIcon(c.icon)" v-else :size="13" />
      </span>
      {{ c.name }}
    </button>

    <form v-if="creating" class="newform" @submit.prevent="create">
      <input
        ref="input"
        v-model="newName"
        class="newinput"
        placeholder="Collection name"
        maxlength="60"
        @keydown.esc.stop.prevent="creating = false"
        @blur="!newName.trim() && (creating = false)"
      />
      <button type="submit" class="pchip add" :disabled="saving">
        <Spinner v-if="saving" :size="12" />
        <Check v-else :size="13" />
        Add
      </button>
    </form>
    <button v-else type="button" class="pchip ghost" @click="startCreate">
      <Plus :size="14" /> New collection
    </button>
  </div>
</template>

<style scoped>
.picker { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.pchip {
  display: inline-flex; align-items: center; gap: 6px; min-height: 34px; padding: 0 12px 0 6px;
  border: 1px solid var(--border-strong); border-radius: 999px; background: var(--surface);
  color: var(--text-2); font-size: var(--fs-sm); font-weight: 550; cursor: pointer;
  transition: background var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease);
}
.pchip:active { transform: scale(0.97); }
.pchip:hover { border-color: color-mix(in oklab, var(--c, var(--accent)) 50%, var(--border-strong)); color: var(--text); }
.ico {
  display: grid; place-items: center; width: 22px; height: 22px; border-radius: 50%;
  background: color-mix(in oklab, var(--c, var(--accent)) 16%, transparent); color: var(--c, var(--accent));
}
.pchip.on {
  border-color: transparent; color: var(--text);
  background: color-mix(in oklab, var(--c) 16%, var(--surface));
  box-shadow: inset 0 0 0 1.5px color-mix(in oklab, var(--c) 60%, transparent);
}
.pchip.on .ico { background: var(--c); color: white; }
.pchip.ghost { border-style: dashed; padding: 0 12px; color: var(--text-3); }
.pchip.ghost:hover { color: var(--accent); border-color: var(--accent); }
.pchip.add { padding: 0 12px; background: var(--accent); color: var(--accent-contrast); border-color: transparent; }
.newform { display: inline-flex; gap: 6px; align-items: center; }
.newinput {
  min-height: 34px; width: 170px; padding: 0 12px; border-radius: 999px;
  border: 1px solid var(--accent); background: var(--surface); box-shadow: var(--focus-ring); font-size: var(--fs-sm);
}
.newinput:focus { outline: none; }
</style>
