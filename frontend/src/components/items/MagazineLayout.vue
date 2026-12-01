<script setup lang="ts">
// Editorial layout: a big lead story, two features, then compact 2-column items with thumbnails.
// Repeats in sections of 7. OWNED BY FE-READ.
import { computed } from 'vue'
import { Headphones, Star } from 'lucide-vue-next'
import type { ID, ItemSummary } from '@/api/types'
import FeedArt from '@/components/ui/FeedArt.vue'
import { useItemsStore } from '@/stores/items'
import { dateTimeTitle, readingTime, relativeTime } from './time'
import { isPlainClick } from './dom'

const props = defineProps<{ items: ItemSummary[]; selectedId?: ID | null; activeId?: ID | null }>()
const emit = defineEmits<{ open: [item: ItemSummary] }>()
const store = useItemsStore()

const sections = computed(() => {
  const out: { lead: ItemSummary; features: ItemSummary[]; rest: ItemSummary[] }[] = []
  for (let i = 0; i < props.items.length; i += 7) {
    const chunk = props.items.slice(i, i + 7)
    // keep strict timeline order so j/k follows what's on screen
    const [lead] = chunk.splice(0, 1)
    out.push({ lead, features: chunk.slice(0, 2), rest: chunk.slice(2) })
  }
  return out
})

function onClick(e: MouseEvent, item: ItemSummary) {
  if (!isPlainClick(e)) return
  e.preventDefault()
  emit('open', item)
}
function cls(item: ItemSummary) {
  return { unread: !item.read, selected: item.id === props.selectedId, active: item.id === props.activeId }
}
</script>

<template>
  <div class="mag">
    <section v-for="(s, si) in sections" :key="s.lead.id" class="section" :class="{ first: si === 0 }">
      <article class="lead" :class="[cls(s.lead), { 'no-img': !s.lead.image_url }]" :data-item-id="s.lead.id"
        :style="{ '--img-color': s.lead.image_color || s.lead.feed_image_color || undefined }">
        <a class="hit" :href="`/item/${s.lead.id}`" :aria-label="s.lead.title || 'Untitled'" @click="onClick($event, s.lead)" />
        <div v-if="s.lead.image_url" class="lead-media">
          <img :src="s.lead.image_url" alt="" loading="lazy" decoding="async" />
        </div>
        <div class="lead-body">
          <div class="kicker">
            <span class="dot kdot" aria-hidden="true" />
            <FeedArt :src="s.lead.feed_image_url" :title="s.lead.feed_title" :color="s.lead.feed_image_color" :size="20" rounded="sm" />
            <span class="feed">{{ s.lead.feed_title }}</span>
            <span class="sep">·</span>
            <time :datetime="s.lead.published_at" :title="dateTimeTitle(s.lead.published_at)">{{ relativeTime(s.lead.published_at) }}</time>
          </div>
          <h2 class="lead-title">{{ s.lead.title || 'Untitled' }}</h2>
          <p v-if="s.lead.excerpt" class="lead-excerpt">{{ s.lead.excerpt }}</p>
          <div class="byline">
            <span v-if="s.lead.author">By {{ s.lead.author }}</span>
            <span v-if="s.lead.author && readingTime(s.lead)" class="sep">·</span>
            <span v-if="readingTime(s.lead)">{{ readingTime(s.lead) }}</span>
            <button class="star" :class="{ on: s.lead.starred }" :aria-pressed="s.lead.starred"
              :aria-label="s.lead.starred ? 'Unstar' : 'Star'" @click.stop="store.toggleStar(s.lead)">
              <Star :size="15" :fill="s.lead.starred ? 'currentColor' : 'none'" />
            </button>
          </div>
        </div>
      </article>

      <div v-if="s.features.length" class="features">
        <article v-for="f in s.features" :key="f.id" class="feature" :class="cls(f)" :data-item-id="f.id"
          :style="{ '--img-color': f.image_color || f.feed_image_color || undefined }">
          <a class="hit" :href="`/item/${f.id}`" :aria-label="f.title || 'Untitled'" @click="onClick($event, f)" />
          <div v-if="f.image_url" class="feature-media"><img :src="f.image_url" alt="" loading="lazy" decoding="async" /></div>
          <div class="kicker">
            <span class="dot kdot" aria-hidden="true" />
            <span class="feed">{{ f.feed_title }}</span><span class="sep">·</span>
            <time :datetime="f.published_at">{{ relativeTime(f.published_at) }}</time>
          </div>
          <h3 class="feature-title">{{ f.title || 'Untitled' }}</h3>
          <p v-if="f.excerpt" class="feature-excerpt">{{ f.excerpt }}</p>
        </article>
      </div>

      <div v-if="s.rest.length" class="rest">
        <article v-for="r in s.rest" :key="r.id" class="compact" :class="cls(r)" :data-item-id="r.id"
          :style="{ '--img-color': r.image_color || r.feed_image_color || undefined }">
          <a class="hit" :href="`/item/${r.id}`" :aria-label="r.title || 'Untitled'" @click="onClick($event, r)" />
          <div class="compact-body">
            <div class="kicker">
              <Headphones v-if="r.kind === 'podcast'" :size="12" class="pod" />
              <span class="feed">{{ r.feed_title }}</span><span class="sep">·</span>
              <time :datetime="r.published_at">{{ relativeTime(r.published_at) }}</time>
            </div>
            <h4 class="compact-title"><span class="dot" aria-hidden="true" />{{ r.title || 'Untitled' }}</h4>
          </div>
          <div class="thumb">
            <img v-if="r.image_url" :src="r.image_url" alt="" loading="lazy" decoding="async" />
            <FeedArt v-else :src="r.feed_image_url" :title="r.feed_title" :color="r.feed_image_color" :size="96" rounded="md" />
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.mag { padding: 0 var(--space-4) var(--space-4); }
.section { padding: var(--space-5) 0 var(--space-4); border-top: 1px solid var(--border-strong); }
.section.first { border-top: 0; padding-top: var(--space-3); }
article { position: relative; min-width: 0; }
.hit { position: absolute; inset: 0; z-index: 1; border-radius: var(--radius-md); }
.hit:focus-visible { box-shadow: var(--focus-ring); }
.selected .hit, .active .hit { box-shadow: 0 0 0 2px var(--accent-soft); background: var(--accent-softer); }
.active .hit { box-shadow: 0 0 0 2px var(--accent); }
img { display: block; width: 100%; height: 100%; object-fit: cover; transition: transform 700ms var(--ease); }
article:hover img { transform: scale(1.03); }

/* read items are visibly dimmed */
article:not(.unread) { opacity: 0.66; transition: opacity var(--dur) var(--ease); }
article:not(.unread):hover, article.active, article.selected { opacity: 1; }
.kicker { display: flex; align-items: center; gap: 6px; font-size: var(--fs-xs); color: var(--text-3); font-weight: 600; min-width: 0; }
.kicker .feed { color: var(--accent); text-transform: uppercase; letter-spacing: 0.06em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sep { opacity: 0.6; }
time { white-space: nowrap; }
.pod { color: var(--accent); flex: none; }
.dot { display: none; width: 0.42em; height: 0.42em; border-radius: 50%; background: var(--unread); margin-right: 0.4em; vertical-align: 0.2em; }
.unread .dot { display: inline-block; }
/* lead + feature: the unread dot lives in the kicker row, not in front of the big headline */
.kdot { flex: none; width: 7px; height: 7px; margin: 0 2px 0 0; vertical-align: middle; box-shadow: 0 0 0 3px color-mix(in oklab, var(--unread) 18%, transparent); }

/* lead */
.lead { display: grid; gap: var(--space-4); }
.lead-media { aspect-ratio: 16 / 9; border-radius: var(--radius-lg); overflow: hidden; background: var(--img-color, var(--surface-2)); box-shadow: var(--shadow-sm); }
.lead-body { display: flex; flex-direction: column; gap: var(--space-3); }
.lead-title {
  margin: 0; font-family: var(--font-reading); font-size: clamp(var(--fs-xl), 4.2cqi, var(--fs-3xl)); line-height: 1.1;
  font-weight: 650; letter-spacing: -0.02em; color: var(--text); text-wrap: balance;
}
.lead:not(.unread) .lead-title { color: var(--text-2); }
.lead-excerpt { margin: 0; font-family: var(--font-reading); font-size: var(--fs-lg); line-height: 1.55; color: var(--text-2); display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.byline { display: flex; align-items: center; gap: 6px; font-size: var(--fs-sm); color: var(--text-3); }
.star { position: relative; z-index: 2; margin-left: auto; display: grid; place-items: center; width: 36px; height: 36px; border: 0; border-radius: var(--radius-md); background: transparent; color: var(--text-3); cursor: pointer; }
.star:hover { background: var(--surface-hover); color: var(--text); }
.star.on { color: var(--warning); }

/* features */
.features { display: grid; gap: var(--space-5); margin-top: var(--space-5); padding-top: var(--space-5); border-top: 1px solid var(--border); }
.feature { display: flex; flex-direction: column; gap: var(--space-2); }
.feature-media { aspect-ratio: 3 / 2; border-radius: var(--radius-md); overflow: hidden; background: var(--img-color, var(--surface-2)); margin-bottom: var(--space-1); }
.feature-title { margin: 0; font-family: var(--font-reading); font-size: var(--fs-xl); line-height: 1.2; font-weight: 600; letter-spacing: -0.012em; color: var(--text-2); text-wrap: balance; }
.unread .feature-title { color: var(--text); }
.feature-excerpt { margin: 0; font-size: var(--fs-sm); line-height: 1.55; color: var(--text-3); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }

/* compact */
.rest { display: grid; gap: 0 var(--space-6); margin-top: var(--space-5); }
.compact { display: flex; align-items: flex-start; gap: var(--space-3); padding: var(--space-3) 0; border-top: 1px solid var(--border); }
.compact-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.compact-title { margin: 0; font-family: var(--font-reading); font-size: var(--fs-lg); line-height: 1.3; font-weight: 600; color: var(--text-2); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.unread .compact-title { color: var(--text); }
.thumb { width: 84px; height: 84px; flex: none; border-radius: var(--radius-md); overflow: hidden; background: var(--img-color, var(--surface-2)); }
.thumb :deep(.feed-art) { width: 100% !important; height: 100% !important; }

@container (min-width: 620px) {
  .features { grid-template-columns: 1fr 1fr; }
  .rest { grid-template-columns: 1fr 1fr; }
  .thumb { width: 96px; height: 96px; }
}
@container (min-width: 820px) {
  .lead:not(.no-img) { grid-template-columns: 1.45fr 1fr; align-items: center; gap: var(--space-6); }
  .mag { padding-left: var(--space-5); padding-right: var(--space-5); }
}
</style>
