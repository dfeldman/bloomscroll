<script setup lang="ts">
/** Collection row with disclosure of its subscriptions. OWNED BY FE-SHELL. */
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronRight } from 'lucide-vue-next'
import type { Collection, Subscription } from '@/api/types'
import { useLibraryStore } from '@/stores/library'
import { resolveIcon } from '@/components/ui/icons'
import FeedArt from '@/components/ui/FeedArt.vue'
import SidebarNavItem from './SidebarNavItem.vue'
import { expandedCollections, toggleCollection } from './shell'

const props = defineProps<{ collection: Collection }>()
const library = useLibraryStore()
const route = useRoute()

const icon = computed(() => resolveIcon(props.collection.icon))
const subs = computed(() => library.subsInCollection(props.collection.id))
const expanded = computed(() => expandedCollections.value.includes(props.collection.id))
const count = computed(() => library.unreadForCollection(props.collection.id))
const isActive = computed(() => route.name === 'collection' && Number(route.params.id) === props.collection.id)

function subRoute(s: Subscription) {
  return s.kind === 'podcast' ? { name: 'podcast', params: { id: s.id } } : { name: 'feed', params: { id: s.id } }
}
function subActive(s: Subscription) {
  return (route.name === 'feed' || route.name === 'podcast') && Number(route.params.id) === s.id
}
</script>

<template>
  <div class="coll" :class="{ expanded }" :style="collection.color ? { '--coll': collection.color } : undefined">
    <div class="head">
      <SidebarNavItem :to="{ name: 'collection', params: { id: collection.id } }" :label="collection.name" :count="count" :active="isActive">
        <template #leading>
          <span class="ico" :class="{ tinted: !!collection.color }">
            <component :is="icon" v-if="icon" :size="17" :stroke-width="1.85" />
            <span v-else class="dot" />
          </span>
        </template>
      </SidebarNavItem>
      <button
        class="disclose"
        :aria-label="expanded ? `Collapse ${collection.name}` : `Expand ${collection.name}`"
        :aria-expanded="expanded"
        @click="toggleCollection(collection.id)"
      >
        <ChevronRight class="chev" :size="14" :stroke-width="2.4" />
      </button>
    </div>
    <div class="subs-wrap">
      <div class="subs">
        <div v-if="!subs.length" class="empty-subs">No feeds yet</div>
        <SidebarNavItem
          v-for="s in subs"
          :key="s.id"
          :to="subRoute(s)"
          :label="s.title"
          :count="library.unreadForSub(s.id)"
          :active="subActive(s)"
          :warning="s.last_error"
          nested
          muted
        >
          <template #leading>
            <FeedArt :src="s.favicon_url || s.image_url" :title="s.title" :color="s.image_color" :size="18" rounded="sm" />
          </template>
        </SidebarNavItem>
      </div>
    </div>
  </div>
</template>

<style scoped>
.head { position: relative; }
.ico { display: grid; place-items: center; transition: opacity var(--dur-fast) var(--ease), transform var(--dur-fast) var(--ease); }
.ico.tinted { color: var(--coll); }
.dot { width: 9px; height: 9px; border-radius: 50%; background: var(--coll, var(--text-3)); box-shadow: 0 0 0 3px color-mix(in oklab, var(--coll, var(--text-3)) 18%, transparent); }
.disclose {
  position: absolute; left: 5px; top: 50%; width: 30px; height: 30px; margin-top: -15px; padding: 0;
  border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--text-2);
  display: grid; place-items: center; cursor: pointer; opacity: 0;
  transition: opacity var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.chev { transition: transform var(--dur) var(--ease); }
.expanded .chev { transform: rotate(90deg); }
@media (hover: hover) { .disclose:hover { background: color-mix(in oklab, var(--text) 8%, transparent); } }
.disclose:active { background: color-mix(in oklab, var(--text) 8%, transparent); }
.head:hover .disclose, .disclose:focus-visible { opacity: 1; }
.head:hover .ico, .head:has(.disclose:focus-visible) .ico { opacity: 0; transform: scale(0.7); }
/* Touch: chevron lives on the right edge, icon stays visible */
@media (hover: none) {
  .disclose { opacity: 1; left: auto; right: 0; width: 40px; height: 40px; margin-top: -20px; color: var(--text-3); }
  .head :deep(.nav-item) { padding-right: 40px; }
  .head:hover .ico { opacity: 1; transform: none; }
}
.subs-wrap { display: grid; grid-template-rows: 0fr; transition: grid-template-rows var(--dur) var(--ease); }
.expanded .subs-wrap { grid-template-rows: 1fr; }
.subs {
  min-height: 0; overflow: hidden; margin-left: 19px; padding-left: 6px;
  border-left: 1px solid var(--border);
  visibility: hidden; transition: visibility 0s linear var(--dur);
}
.expanded .subs { visibility: visible; transition-delay: 0s; padding-top: 2px; padding-bottom: 4px; }
.empty-subs { padding: 6px 12px; font-size: var(--fs-xs); color: var(--text-3); }
</style>
