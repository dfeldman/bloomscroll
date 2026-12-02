// BloomScroll API client — FROZEN CONTRACT. The only place that talks HTTP.
import type * as T from './types'

const BASE = '/api/v1'
const USER_KEY = 'bloomscroll.userId'

export class ApiError extends Error {
  status: number
  code: string
  details?: unknown
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

export function getUserId(): number | null {
  try {
    const v = localStorage.getItem(USER_KEY)
    return v ? Number(v) : null
  } catch {
    return null
  }
}

export function setUserId(id: number | null) {
  try {
    if (id == null) localStorage.removeItem(USER_KEY)
    else localStorage.setItem(USER_KEY, String(id))
  } catch {
    /* ignore */
  }
}

type Query = Record<string, string | number | boolean | null | undefined | (string | number)[]>

function qs(params?: Query): string {
  if (!params) return ''
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue
    if (Array.isArray(v)) {
      if (v.length) sp.set(k, v.join(','))
    } else if (typeof v === 'boolean') sp.set(k, v ? '1' : '0')
    else sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

async function request<R>(method: string, path: string, body?: unknown, query?: Query): Promise<R> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const uid = getUserId()
  if (uid != null) headers['X-User-Id'] = String(uid)
  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(BASE + path + qs(query), { method, headers, body: payload })
  if (res.status === 204) return undefined as R
  const ct = res.headers.get('content-type') || ''
  const data = ct.includes('application/json') ? await res.json() : await res.text()
  if (!res.ok) {
    const err = (data as T.ApiErrorBody)?.error
    throw new ApiError(res.status, err?.code ?? 'http_error', err?.message ?? `HTTP ${res.status}`, err?.details)
  }
  return data as R
}

/** Build an absolute URL (with ?user=) for plain-link downloads (OPML, CSV, EPUB, digest). */
export function downloadUrl(path: string, query?: Query): string {
  const uid = getUserId()
  return BASE + path + qs({ ...(query ?? {}), user: uid ?? undefined })
}

/** The viewer's IANA time zone, so server-generated files use local dates. */
function localTz(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone
  } catch {
    return undefined
  }
}

const get = <R>(p: string, q?: Query) => request<R>('GET', p, undefined, q)
const post = <R>(p: string, b?: unknown, q?: Query) => request<R>('POST', p, b ?? {}, q)
const patch = <R>(p: string, b: unknown) => request<R>('PATCH', p, b)
const del = <R = void>(p: string) => request<R>('DELETE', p)

function file(f: File | Blob, name = 'file'): FormData {
  const fd = new FormData()
  fd.append(name, f)
  return fd
}

export const api = {
  users: {
    list: () => get<T.User[]>('/users'),
    create: (b: { name: string; avatar_color?: string }) => post<T.User>('/users', b),
    update: (id: T.ID, b: { name?: string; avatar_color?: string }) => patch<T.User>(`/users/${id}`, b),
    remove: (id: T.ID) => del(`/users/${id}`),
    me: () => get<T.User>('/me'),
    getSettings: () => get<T.UserSettings>('/me/settings'),
    updateSettings: (b: T.DeepPartial<T.UserSettings>) => patch<T.UserSettings>('/me/settings', b),
  },

  collections: {
    list: () => get<T.Collection[]>('/collections'),
    create: (b: Partial<Pick<T.Collection, 'color' | 'icon' | 'description' | 'subscription_ids'>> & { name: string }) =>
      post<T.Collection>('/collections', b),
    update: (id: T.ID, b: Partial<Pick<T.Collection, 'name' | 'color' | 'icon' | 'description' | 'position' | 'subscription_ids'>>) =>
      patch<T.Collection>(`/collections/${id}`, b),
    remove: (id: T.ID) => del(`/collections/${id}`),
    reorder: (ids: T.ID[]) => post<T.Collection[]>('/collections/reorder', { ids }),
    addSubscriptions: (id: T.ID, subscription_ids: T.ID[]) =>
      post<T.Collection>(`/collections/${id}/subscriptions`, { subscription_ids }),
    removeSubscription: (id: T.ID, subId: T.ID) => del<T.Collection>(`/collections/${id}/subscriptions/${subId}`),
  },

  subscriptions: {
    discover: (url: string) => post<{ feeds: T.DiscoveredFeed[] }>('/discover', { url }),
    list: () => get<T.Subscription[]>('/subscriptions'),
    get: (id: T.ID) => get<T.Subscription>(`/subscriptions/${id}`),
    create: (b: { url: string; title?: string; collection_ids?: T.ID[] }) => post<T.Subscription>('/subscriptions', b),
    update: (
      id: T.ID,
      b: Partial<Pick<T.Subscription, 'custom_title' | 'collection_ids' | 'position' | 'prefs' | 'fetch_interval_minutes' | 'retention_days'>>,
    ) => patch<T.Subscription>(`/subscriptions/${id}`, b),
    remove: (id: T.ID) => del(`/subscriptions/${id}`),
    refresh: (id: T.ID) => post<T.Subscription>(`/subscriptions/${id}/refresh`),
    uploadImage: (id: T.ID, f: File) => post<T.Subscription>(`/subscriptions/${id}/image`, file(f)),
    removeImage: (id: T.ID) => del<T.Subscription>(`/subscriptions/${id}/image`),
    suggestCollections: (id: T.ID) =>
      post<{ suggestions: T.CollectionSuggestion[] }>(`/subscriptions/${id}/suggest-collections`),
  },

  items: {
    list: (q: T.ItemQuery = {}) => get<T.ItemPage>('/items', q as Query),
    get: (id: T.ID) => get<T.Item>(`/items/${id}`),
    update: (id: T.ID, b: T.ItemPatch) => patch<T.ItemSummary>(`/items/${id}`, b),
    markRead: (b: T.MarkReadRequest) => post<{ updated: number; item_ids?: T.ID[] }>('/items/mark-read', b),
    summarize: (id: T.ID) => post<T.Item>(`/items/${id}/summarize`),
    retag: (id: T.ID) => post<T.Item>(`/items/${id}/tag`),
    counts: () => get<T.Counts>('/counts'),
  },

  tags: {
    list: (q?: { limit?: number; q?: string }) => get<T.Tag[]>('/tags', q),
  },

  exports: {
    opmlUrl: () => downloadUrl('/export/opml'),
    csvUrl: () => downloadUrl('/export/csv'),
    ebookUrl: (o: T.EbookOptions = {}) => downloadUrl('/export/ebook', { ...(o as Query), tz: localTz() }),
    digestUrl: (o: T.DigestOptions = {}) => downloadUrl('/export/digest', { ...(o as Query), tz: localTz() }),
    importOpml: (f: File) => post<T.ImportResult>('/import/opml', file(f)),
  },

  ai: {
    status: () => get<T.AiStatus>('/ai/status'),
    test: (b: { base_url?: string; api_key?: string; model?: string } = {}) => post<T.AiTestResult>('/ai/test', b),
    tagBacklog: (limit = 50) => post<{ queued: number }>('/ai/tag-backlog', { limit }),
    organize: (apply = false) =>
      post<{ suggestions: T.OrganizeSuggestion[]; applied: boolean }>('/ai/organize', { apply }),
  },

  system: {
    status: () => get<T.SystemStatus>('/system/status'),
    getSettings: () => get<T.SystemSettings>('/system/settings'),
    updateSettings: (b: Partial<T.SystemSettings>) => patch<T.SystemSettings>('/system/settings', b),
    refreshAll: () => post<{ queued: number }>('/system/refresh-all'),
    expire: () => post<{ deleted: number }>('/system/expire'),
  },
}

export type Api = typeof api
