// Podcast player store. OWNED BY FE-POD — implementation may change, but this exported API is a
// contract other components rely on: play(item), enqueue(item), toggle(), pause(), seek(s),
// skip(delta), current, playing, position, duration, queue, isCurrent(id).
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { ID, ItemSummary } from '@/api/types'

export const usePlayerStore = defineStore('player', () => {
  const current = ref<ItemSummary | null>(null)
  const queue = ref<ItemSummary[]>([])
  const playing = ref(false)
  const position = ref(0)
  const duration = ref(0)
  const rate = ref(1)

  const hasMedia = computed(() => !!current.value)

  function isCurrent(id: ID) {
    return current.value?.id === id
  }
  function play(item: ItemSummary) {
    current.value = item
    playing.value = true
  }
  function enqueue(item: ItemSummary) {
    if (!queue.value.some((q) => q.id === item.id)) queue.value.push(item)
  }
  function toggle() {
    playing.value = !playing.value
  }
  function pause() {
    playing.value = false
  }
  function seek(seconds: number) {
    position.value = seconds
  }
  function skip(delta: number) {
    position.value = Math.max(0, position.value + delta)
  }

  return { current, queue, playing, position, duration, rate, hasMedia, isCurrent, play, enqueue, toggle, pause, seek, skip }
})
