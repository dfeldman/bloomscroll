<script setup lang="ts">
// Manage → Export: subscriptions (OPML/CSV), EPUB ebook, shareable HTML digest.
import { computed } from 'vue'
import { ArrowDownToLine, FileCode, FileSpreadsheet } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useLibraryStore } from '@/stores/library'
import EbookCard from './EbookCard.vue'
import DigestCard from './DigestCard.vue'
import { plural } from '@/components/feeds/util'

const library = useLibraryStore()
const opml = computed(() => api.exports.opmlUrl())
const csv = computed(() => api.exports.csvUrl())
</script>

<template>
  <div class="exp">
    <section class="intro">
      <h2>Take your reading anywhere</h2>
      <p class="muted">Your data is yours. Back up your subscriptions, carry unread stories to an e-reader, or share a beautiful snapshot of what you’re reading.</p>
    </section>

    <section class="subs">
      <a class="dl" :href="opml" download>
        <span class="dl-ico opml"><FileCode :size="22" /></span>
        <span class="dl-body">
          <strong>Subscriptions as OPML</strong>
          <span class="muted">The universal format every feed reader understands. Collections become folders.</span>
        </span>
        <span class="dl-go"><ArrowDownToLine :size="18" /></span>
      </a>
      <a class="dl" :href="csv" download>
        <span class="dl-ico csv"><FileSpreadsheet :size="22" /></span>
        <span class="dl-body">
          <strong>Subscriptions as CSV</strong>
          <span class="muted">Title, URL, site, kind and collections — ready for a spreadsheet.</span>
        </span>
        <span class="dl-go"><ArrowDownToLine :size="18" /></span>
      </a>
      <p class="muted tiny">{{ plural(library.subscriptions.length, 'subscription') }} across {{ plural(library.collections.length, 'collection') }}</p>
    </section>

    <DigestCard />
    <EbookCard />
  </div>
</template>

<style scoped>
.exp { display: flex; flex-direction: column; gap: var(--space-5); max-width: 980px; }
.intro h2 { margin: 0 0 var(--space-2); font-family: var(--font-reading); font-size: var(--fs-2xl); font-weight: 600; letter-spacing: -0.01em; }
.intro p { margin: 0; max-width: 62ch; line-height: 1.6; }
.subs { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-3); }
.dl {
  display: flex; align-items: center; gap: var(--space-4); padding: var(--space-4); border-radius: var(--radius-lg);
  border: 1px solid var(--border); background: var(--surface); color: var(--text); box-shadow: var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.dl:hover { text-decoration: none; transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--border-strong); }
.dl-ico { width: 48px; height: 48px; flex: none; border-radius: var(--radius-md); display: grid; place-items: center; }
.dl-ico.opml { background: var(--accent-soft); color: var(--accent); }
.dl-ico.csv { background: color-mix(in oklab, var(--success) 14%, transparent); color: var(--success); }
.dl-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.dl-body strong { font-size: var(--fs-md); font-weight: 620; }
.dl-body .muted { font-size: var(--fs-xs); line-height: 1.45; }
.dl-go { width: 36px; height: 36px; flex: none; border-radius: 50%; display: grid; place-items: center; background: var(--surface-2); color: var(--text-2); transition: background var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease); }
.dl:hover .dl-go { background: var(--accent); color: var(--accent-contrast); }
.tiny { grid-column: 1 / -1; margin: 0; font-size: var(--fs-xs); }
@media (max-width: 720px) {
  .subs { grid-template-columns: 1fr; }
}
</style>
