<script setup lang="ts">
// Sticky header for a "group by feed" section: artwork, feed title, unread count and a
// "mark these read" action. OWNED BY FE-READ.
import { CheckCheck } from 'lucide-vue-next'
import FeedArt from '@/components/ui/FeedArt.vue'

defineProps<{
  feed: { subscription_id: number; title: string; image_url: string | null; color: string | null }
  unread: number
  total: number
  sticky?: boolean
}>()
const emit = defineEmits<{ markRead: [] }>()
</script>

<template>
  <div class="gh" :class="{ sticky }" role="heading" aria-level="2" :style="{ '--gc': feed.color || undefined }">
    <RouterLink :to="`/feed/${feed.subscription_id}`" class="gh-feed">
      <FeedArt :src="feed.image_url" :title="feed.title" :color="feed.color" :size="26" rounded="sm" />
      <span class="gh-title">{{ feed.title }}</span>
    </RouterLink>
    <span v-if="unread" class="gh-count" :title="`${unread} unread of ${total} shown`">{{ unread }}</span>
    <span class="gh-rule" aria-hidden="true" />
    <button
      v-if="unread"
      class="gh-mark"
      :aria-label="`Mark ${feed.title} items as read`"
      :title="`Mark these ${unread} as read`"
      @click="emit('markRead')"
    >
      <CheckCheck :size="15" /><span>Mark read</span>
    </button>
  </div>
</template>

<style scoped>
.gh {
  display: flex; align-items: center; gap: var(--space-2);
  padding: var(--space-3) var(--space-3) var(--space-2) var(--space-4);
  min-height: 48px;
}
.gh.sticky {
  position: sticky; top: calc(var(--app-top-offset, 0px) + var(--tl-header-h, 0px)); z-index: 4;
  /* frosted band that reads as part of the sticky timeline header — no half-transparent fade for
     scrolled headlines to show through behind the label */
  background: color-mix(in oklab, var(--bg) 90%, transparent);
  -webkit-backdrop-filter: saturate(1.6) blur(18px); backdrop-filter: saturate(1.6) blur(18px);
}
/* short feather under the band so it doesn't end on a hard edge */
.gh.sticky::after {
  content: ''; position: absolute; left: 0; right: 0; top: 100%; height: 8px; pointer-events: none;
  background: linear-gradient(to bottom, color-mix(in oklab, var(--bg) 70%, transparent), transparent);
}
.gh-feed { display: inline-flex; align-items: center; gap: 10px; min-width: 0; color: var(--text); text-decoration: none; }
.gh-feed:hover { text-decoration: none; color: var(--accent); }
.gh-title { font-weight: 650; font-size: var(--fs-md); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; letter-spacing: -0.005em; }
.gh-count {
  flex: none; height: 20px; min-width: 20px; padding: 0 7px; display: inline-grid; place-items: center; border-radius: 999px;
  background: var(--accent-soft); color: var(--accent); font-size: 11px; font-weight: 700; font-variant-numeric: tabular-nums;
}
.gh-rule { flex: 1; height: 1px; min-width: 12px; background: linear-gradient(to right, color-mix(in oklab, var(--gc, var(--border-strong)) 45%, transparent), var(--border)); }
.gh-mark {
  flex: none; display: inline-flex; align-items: center; gap: 6px; height: 32px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 999px; background: var(--surface);
  color: var(--text-2); font-size: var(--fs-xs); font-weight: 600; cursor: pointer;
  transition: color var(--dur-fast) var(--ease), border-color var(--dur-fast) var(--ease), background var(--dur-fast) var(--ease);
}
.gh-mark:hover { color: var(--text); border-color: var(--border-strong); background: var(--surface-hover); }
@media (max-width: 420px) { .gh-mark span { display: none; } .gh-mark { width: 36px; padding: 0; justify-content: center; } }
</style>
