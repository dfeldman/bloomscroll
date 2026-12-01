// Date/time formatting helpers for the reading UI. OWNED BY FE-READ.
import type { ItemSummary } from '@/api/types'

const MIN = 60_000
const HOUR = 60 * MIN
const DAY = 24 * HOUR

function startOfDay(d: Date): number {
  const c = new Date(d)
  c.setHours(0, 0, 0, 0)
  return c.getTime()
}

/** "now", "5m", "3h", "Tue", "Nov 12", "Nov 12, 2024" — compact, for list rows. */
export function relativeTime(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return ''
  const diff = now - t
  if (diff < MIN) return 'now'
  if (diff < HOUR) return `${Math.floor(diff / MIN)}m`
  if (diff < DAY) return `${Math.floor(diff / HOUR)}h`
  const d = new Date(t)
  if (diff < 6 * DAY) return d.toLocaleDateString(undefined, { weekday: 'short' })
  const sameYear = d.getFullYear() === new Date(now).getFullYear()
  return d.toLocaleDateString(undefined, sameYear ? { month: 'short', day: 'numeric' } : { month: 'short', day: 'numeric', year: 'numeric' })
}

/** "5 minutes ago", "3 hours ago", "Yesterday at 9:41", "Monday, November 30, 2026". */
export function relativeLong(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return ''
  const diff = now - t
  if (diff < MIN) return 'Just now'
  if (diff < HOUR) {
    const m = Math.floor(diff / MIN)
    return `${m} minute${m === 1 ? '' : 's'} ago`
  }
  if (diff < 12 * HOUR) {
    const h = Math.floor(diff / HOUR)
    return `${h} hour${h === 1 ? '' : 's'} ago`
  }
  const d = new Date(t)
  const time = d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
  const days = Math.round((startOfDay(new Date(now)) - startOfDay(d)) / DAY)
  if (days === 0) return `Today at ${time}`
  if (days === 1) return `Yesterday at ${time}`
  return fullDate(iso)
}

export function fullDate(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
}

export function dateTimeTitle(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString(undefined, { dateStyle: 'full', timeStyle: 'short' })
}

/** Stable local day key, e.g. "2026-11-30". */
export function dayKey(iso: string): string {
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** "Today", "Yesterday", "Wednesday", "Sunday, November 22", "November 22, 2024". */
export function dayLabel(iso: string, now = Date.now()): string {
  const d = new Date(iso)
  const days = Math.round((startOfDay(new Date(now)) - startOfDay(d)) / DAY)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 7) return d.toLocaleDateString(undefined, { weekday: 'long' })
  if (d.getFullYear() === new Date(now).getFullYear())
    return d.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })
  return d.toLocaleDateString(undefined, { month: 'long', day: 'numeric', year: 'numeric' })
}

export interface DayGroup<T> {
  key: string
  label: string
  items: { item: T; index: number }[]
}

/** Group items (already sorted) into consecutive local days, keeping each item's global index. */
export function groupByDay<T extends Pick<ItemSummary, 'published_at'>>(items: T[], now = Date.now()): DayGroup<T>[] {
  const groups: DayGroup<T>[] = []
  let cur: DayGroup<T> | null = null
  items.forEach((item, index) => {
    const k = dayKey(item.published_at)
    if (!cur || cur.key !== k) {
      cur = { key: k, label: dayLabel(item.published_at, now), items: [] }
      groups.push(cur)
    }
    cur.items.push({ item, index })
  })
  return groups
}

/** 3120 → "52 min", 4000 → "1 hr 6 min". */
export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || seconds <= 0) return ''
  const h = Math.floor(seconds / 3600)
  const m = Math.round((seconds % 3600) / 60)
  if (h && m) return `${h} hr ${m} min`
  if (h) return `${h} hr`
  return `${Math.max(1, m)} min`
}

export function readingTime(item: Pick<ItemSummary, 'reading_minutes' | 'kind' | 'enclosure'>): string {
  if (item.kind === 'podcast' && item.enclosure?.duration_seconds) return formatDuration(item.enclosure.duration_seconds)
  if (!item.reading_minutes) return ''
  return `${item.reading_minutes} min read`
}

export function hostname(url: string | null | undefined): string {
  if (!url) return ''
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}
