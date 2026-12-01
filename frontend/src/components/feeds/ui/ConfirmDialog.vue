<script setup lang="ts">
import { ref } from 'vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import Spinner from '@/components/ui/Spinner.vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    message?: string
    confirmLabel?: string
    danger?: boolean
    action: () => Promise<unknown> | unknown
  }>(),
  { confirmLabel: 'Confirm', danger: true },
)
const emit = defineEmits<{ close: [] }>()
const busy = ref(false)

async function run() {
  busy.value = true
  try {
    await props.action()
    emit('close')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BaseModal :open="open" :title="title" size="sm" @close="!busy && emit('close')">
    <p class="msg">{{ message }}</p>
    <slot />
    <template #footer>
      <button class="btn btn-ghost" :disabled="busy" @click="emit('close')">Cancel</button>
      <button class="btn" :class="danger ? 'btn-solid-danger' : 'btn-primary'" :disabled="busy" @click="run">
        <Spinner v-if="busy" :size="14" />
        {{ confirmLabel }}
      </button>
    </template>
  </BaseModal>
</template>

<style scoped>
.msg { margin: 0; color: var(--text-2); line-height: 1.55; }
.btn-solid-danger { background: var(--danger); color: var(--accent-contrast); border-color: transparent; }
.btn-solid-danger:hover { background: color-mix(in oklab, var(--danger) 88%, black); }
</style>
