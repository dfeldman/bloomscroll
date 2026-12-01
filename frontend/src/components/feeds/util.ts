// Small helpers shared by the Manage / Add-feed / Export UI (FE-MANAGE).
import { ApiError } from '@/api/client'
import type { Subscription } from '@/api/types'

export function relativeTime(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return 'never'
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return '—'
  const diff = Math.round((t - now) / 1000)
  const abs = Math.abs(diff)
  const future = diff > 0
  const fmt = (n: number, unit: string) => (future ? `in ${n}${unit}` : `${n}${unit} ago`)
  if (abs < 45) return future ? 'in a moment' : 'just now'
  if (abs < 3600) return fmt(Math.round(abs / 60), 'm')
  if (abs < 86400) return fmt(Math.round(abs / 3600), 'h')
  if (abs < 86400 * 30) return fmt(Math.round(abs / 86400), 'd')
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

export function absoluteTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatLabel(format: string | null | undefined): string | null {
  if (!format) return null
  const f = format.toLowerCase()
  if (f.startsWith('atom')) return 'Atom'
  if (f.startsWith('rss') || f.startsWith('rdf')) return 'RSS'
  if (f.includes('json')) return 'JSON'
  return format.toUpperCase()
}

export function hostOf(url: string | null | undefined): string {
  if (!url) return ''
  try {
    return new URL(url).host.replace(/^www\./, '')
  } catch {
    return url
  }
}

export function looksLikeUrl(s: string): boolean {
  const v = s.trim()
  if (!v || /\s/.test(v)) return false
  return /^(https?:\/\/|feed:\/\/)/i.test(v) || /^[\w-]+(\.[\w-]+)+(\/\S*)?$/i.test(v)
}

export function normalizeInputUrl(s: string): string {
  let v = s.trim()
  if (/^feed:\/\//i.test(v)) v = 'https://' + v.slice(7)
  if (!/^https?:\/\//i.test(v)) v = 'https://' + v
  return v
}

export function errorMessage(e: unknown, fallback = 'Something went wrong'): string {
  if (e instanceof ApiError) return e.message || fallback
  if (e instanceof Error) {
    if (e.message.includes('Failed to fetch') || e.message.includes('NetworkError')) return 'Can’t reach the server'
    return e.message || fallback
  }
  return fallback
}

export function isApiError(e: unknown, code?: string): e is ApiError {
  return e instanceof ApiError && (!code || e.code === code)
}

export function subRoute(s: Pick<Subscription, 'id' | 'kind'>): string {
  return s.kind === 'podcast' ? `/podcast/${s.id}` : `/feed/${s.id}`
}

export function plural(n: number, one: string, many = one + 's'): string {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`
}

export const INTERVAL_OPTIONS: { value: number | null; label: string }[] = [
  { value: null, label: 'System default' },
  { value: 15, label: 'Every 15 minutes' },
  { value: 30, label: 'Every 30 minutes' },
  { value: 60, label: 'Every hour' },
  { value: 180, label: 'Every 3 hours' },
  { value: 360, label: 'Every 6 hours' },
  { value: 720, label: 'Every 12 hours' },
  { value: 1440, label: 'Once a day' },
]

export const RETENTION_OPTIONS: { value: number | null; label: string }[] = [
  { value: null, label: 'System default' },
  { value: 7, label: '7 days' },
  { value: 14, label: '14 days' },
  { value: 30, label: '30 days' },
  { value: 90, label: '90 days' },
  { value: 365, label: '1 year' },
  { value: 0, label: 'Never expire' },
]

/** Trigger a plain-link download (used for export endpoints). */
export function triggerDownload(url: string) {
  const a = document.createElement('a')
  a.href = url
  a.rel = 'noopener'
  a.setAttribute('download', '')
  document.body.appendChild(a)
  a.click()
  a.remove()
}
