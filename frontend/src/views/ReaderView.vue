<script setup lang="ts">
// /item/:id — full-screen article reader. OWNED BY FE-READ.
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ArticleReader from '@/components/items/ArticleReader.vue'
import { useItemsStore } from '@/stores/items'
import { useKeyboard } from '@/composables/useKeyboard'
import { openOriginal } from '@/components/items/dom'
import { usePageTitle } from '@/components/layout/shell'

const route = useRoute()
const router = useRouter()
const store = useItemsStore()

const id = computed(() => Number(route.params.id))
const prevItem = computed(() => store.neighbor(id.value, -1))
const nextItem = computed(() => store.neighbor(id.value, 1))
const current = computed(() => store.findItem(id.value))

usePageTitle(() => current.value?.feed_title ?? null)

// keep the timeline selection in sync so returning to the list highlights this item
watch(
  id,
  (v) => {
    const i = store.indexOf(v)
    if (i >= 0) store.select(i)
    // near the end of the loaded list → fetch more so "next" keeps working
    if (i >= 0 && store.ordered.length - i <= 3) store.loadMore()
  },
  { immediate: true },
)

function go(item: { id: number } | null) {
  if (item) router.replace(`/item/${item.id}`)
}
function close() {
  if (window.history.state?.back) router.back()
  else router.push('/')
}

useKeyboard({
  next: () => go(nextItem.value),
  prev: () => go(prevItem.value),
  openOriginal: () => current.value && openOriginal(current.value, true),
  star: () => current.value && store.toggleStar(current.value),
  toggleRead: () => current.value && store.toggleRead(current.value),
  close: () => {
    close()
    return true
  },
})
</script>

<template>
  <div class="reader-view">
    <ArticleReader :item-id="id" :prev-item="prevItem" :next-item="nextItem" @prev="go(prevItem)" @next="go(nextItem)" @close="close" />
  </div>
</template>

<style scoped>
.reader-view { min-height: calc(100dvh - var(--app-top-offset, 0px) - var(--app-bottom-offset, 0px)); }
.reader-view :deep(.reader) { min-height: inherit; }
</style>
