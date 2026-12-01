// Formatting helpers for podcast UI. OWNED BY FE-POD.
import type { ItemSummary } from '@/api/types'

/** 62 -> "1:02", 3723 -> "1:02:03". Negative/invalid -> "0:00". */
export function formatClock(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) seconds = 0
  const s = Math.floor(seconds)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  const ss = String(sec).padStart(2, '0')
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

/** 3120 -> "52 min", 4500 -> "1 hr 15 min". */
export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || !Number.isFinite(seconds) || seconds <= 0) return ''
  const totalMin = Math.max(1, Math.round(seconds / 60))
  const h = Math.floor(totalMin / 60)
  const m = totalMin % 60
  if (h === 0) return `${m} min`
  return m ? `${h} hr ${m} min` : `${h} hr`
}

/** "42 min left", "1 hr 3 min left", "<1 min left". */
export function formatRemaining(position: number, duration: number | null | undefined): string {
  if (!duration || !Number.isFinite(duration) || duration <= 0) return ''
  const left = Math.max(0, duration - position)
  if (left < 60) return '<1 min left'
  return `${formatDuration(left)} left`
}

/** Short relative-ish date: "Today", "Yesterday", "Mon", "Mar 3", "Mar 3, 2023". */
export function formatEpisodeDate(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const now = new Date()
  const startOf = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime()
  const days = Math.round((startOf(now) - startOf(d)) / 86_400_000)
  if (days === 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days > 1 && days < 7) return d.toLocaleDateString(undefined, { weekday: 'long' })
  const sameYear = d.getFullYear() === now.getFullYear()
  return d.toLocaleDateString(undefined, sameYear ? { month: 'short', day: 'numeric' } : { month: 'short', day: 'numeric', year: 'numeric' })
}

export function formatRate(rate: number): string {
  return `${Number(rate.toFixed(2))}×`
}

/** Artwork for an episode: item image, else feed image. */
export function episodeArt(item: Pick<ItemSummary, 'image_url' | 'feed_image_url'> | null | undefined): string | null {
  return item?.image_url || item?.feed_image_url || null
}
export function episodeColor(item: Pick<ItemSummary, 'image_color' | 'feed_image_color'> | null | undefined): string | null {
  return item?.image_color || item?.feed_image_color || null
}

/** "S2 · E12" style label or ''. */
export function episodeLabel(item: ItemSummary): string {
  const e = item.enclosure
  if (!e) return ''
  const parts: string[] = []
  if (e.season_number) parts.push(`S${e.season_number}`)
  if (e.episode_number) parts.push(`E${e.episode_number}`)
  return parts.join(' · ')
}

/** "Jack Rhysider (podcast@darknetdiaries.com)" -> "Jack Rhysider"; "npr@npr.org (NPR)" -> "NPR". */
export function cleanAuthor(author: string | null | undefined): string {
  if (!author) return ''
  const email = /[^\s()<>]+@[^\s()<>]+\.[a-z]{2,}/gi
  const inParens = author.match(/\(([^)]*)\)/)?.[1]?.trim()
  let out = author.replace(/\([^)]*@[^)]*\)|<[^>]*>/g, '').replace(email, '').replace(/\(\s*\)/g, '')
  out = out.replace(/\s{2,}/g, ' ').replace(/^[\s,·-]+|[\s,·-]+$/g, '').trim()
  if (!out && inParens && !inParens.includes('@')) out = inParens
  return out || author
}
