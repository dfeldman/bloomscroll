// BloomScroll API types — FROZEN CONTRACT. Mirrors docs/API.md exactly.

export type ID = number
export type ISODate = string

export interface User {
  id: ID
  name: string
  avatar_color: string
  created_at: ISODate
}

// ---------- Settings ----------

export type BuiltinFontId = 'inter' | 'system' | 'literata' | 'newsreader' | 'fraunces' | 'mono'
export type Density = 'compact' | 'comfortable' | 'spacious'
export type RadiusStyle = 'sharp' | 'soft' | 'round'
export type ViewMode = 'list' | 'cards' | 'magazine' | 'continuous'
export type GroupBy = 'date' | 'feed' | 'none'

/** A theme = a palette of CSS colour tokens. Keys map to CSS variables `--<key>` in tokens.css. */
export interface ThemePalette {
  bg: string
  'bg-elevated': string
  surface: string
  'surface-2': string
  'surface-hover': string
  border: string
  'border-strong': string
  text: string
  'text-2': string
  'text-3': string
  accent: string
  'accent-contrast': string
  link: string
  unread: string
  danger: string
  success: string
  warning: string
}

export interface CustomTheme {
  id: string // e.g. "custom-1701234567"
  name: string
  dark: boolean
  palette: ThemePalette
  /** optional font overrides bundled with the theme */
  ui_font?: BuiltinFontId
  reading_font?: BuiltinFontId
}

export interface AppearanceSettings {
  theme: string // 'auto' | built-in theme id | custom theme id
  auto_light: string
  auto_dark: string
  accent: string | null
  ui_font: BuiltinFontId
  reading_font: BuiltinFontId
  font_scale: number
  reading_width: number
  line_height: number
  density: Density
  radius: RadiusStyle
  reduce_motion: boolean
  tint_with_artwork: boolean
  custom_themes: CustomTheme[]
}

export interface ReadingSettings {
  default_view: ViewMode
  /** how timelines are grouped: by day, by feed, or a flat list */
  group_by: GroupBy
  hide_read: boolean
  sort: 'newest' | 'oldest'
  mark_read_on_open: boolean
  mark_read_on_scroll: boolean
  open_links_in_new_tab: boolean
}

export interface PodcastSettings {
  playback_rate: number
  skip_back_seconds: number
  skip_forward_seconds: number
  auto_mark_played: boolean
}

export interface UserSettings {
  appearance: AppearanceSettings
  reading: ReadingSettings
  podcast: PodcastSettings
  [key: string]: unknown
}

export type DeepPartial<T> = { [K in keyof T]?: T[K] extends object ? (T[K] extends any[] ? T[K] : DeepPartial<T[K]>) : T[K] }

export const DEFAULT_USER_SETTINGS: UserSettings = {
  appearance: {
    theme: 'auto',
    auto_light: 'daylight',
    auto_dark: 'midnight',
    accent: null,
    ui_font: 'inter',
    reading_font: 'newsreader',
    font_scale: 1.0,
    reading_width: 68,
    line_height: 1.65,
    density: 'comfortable',
    radius: 'soft',
    reduce_motion: false,
    tint_with_artwork: true,
    custom_themes: [],
  },
  reading: {
    default_view: 'cards',
    group_by: 'date',
    hide_read: true,
    sort: 'newest',
    mark_read_on_open: true,
    mark_read_on_scroll: true,
    open_links_in_new_tab: true,
  },
  podcast: {
    playback_rate: 1.0,
    skip_back_seconds: 15,
    skip_forward_seconds: 30,
    auto_mark_played: true,
  },
}

// ---------- Library ----------

export interface Collection {
  id: ID
  name: string
  color: string | null
  icon: string | null // lucide icon name (kebab-case, e.g. "newspaper")
  description: string | null
  position: number
  subscription_ids: ID[]
  unread_count: number
  created_at: ISODate
}

export type FeedKind = 'article' | 'podcast'

export interface Subscription {
  id: ID
  feed_id: ID
  title: string
  custom_title: string | null
  feed_title: string | null
  url: string
  site_url: string | null
  description: string | null
  author: string | null
  language: string | null
  kind: FeedKind
  format: string | null
  image_url: string | null
  image_color: string | null
  favicon_url: string | null
  has_custom_image: boolean
  collection_ids: ID[]
  position: number
  prefs: Record<string, unknown>
  unread_count: number
  total_count: number
  last_fetched_at: ISODate | null
  last_success_at: ISODate | null
  last_error: string | null
  error_count: number
  next_fetch_at: ISODate | null
  fetch_interval_minutes: number | null
  retention_days: number | null
  created_at: ISODate
}

export interface DiscoveredFeed {
  url: string
  title: string | null
  kind: FeedKind
  format: string | null
}

// ---------- Items ----------

export interface Enclosure {
  url: string
  type: string | null
  length: number | null
  duration_seconds: number | null
  episode_number: number | null
  season_number: number | null
}

export interface ItemTag {
  name: string
  source: 'feed' | 'ai'
}

export interface ItemSummary {
  id: ID
  subscription_id: ID
  feed_id: ID
  feed_title: string
  feed_image_url: string | null
  feed_image_color: string | null
  kind: FeedKind
  title: string | null
  url: string | null
  author: string | null
  excerpt: string | null
  image_url: string | null
  image_color: string | null
  published_at: ISODate
  created_at: ISODate
  word_count: number
  reading_minutes: number
  read: boolean
  starred: boolean
  enclosure: Enclosure | null
  playback_position: number
  playback_completed: boolean
  tags: ItemTag[]
  ai_summary: string | null
  /** only present when listed with include_content=1 */
  content_html?: string
}

export interface Item extends ItemSummary {
  content_html: string
  ai_summary_model: string | null
  ai_summary_at: ISODate | null
}

export type ItemState = 'all' | 'unread' | 'read' | 'starred' | 'in_progress'

export interface ItemQuery {
  subscription_id?: ID
  collection_id?: ID
  tag?: string
  kind?: FeedKind
  state?: ItemState
  q?: string
  since?: ISODate
  order?: 'newest' | 'oldest'
  limit?: number
  cursor?: string | null
  include_content?: boolean
}

export interface ItemPage {
  items: ItemSummary[]
  next_cursor: string | null
  total?: number
}

export interface ItemPatch {
  read?: boolean
  starred?: boolean
  playback_position?: number
  playback_completed?: boolean
}

export interface MarkReadRequest {
  item_ids?: ID[]
  subscription_id?: ID
  collection_id?: ID
  kind?: FeedKind
  before?: ISODate
  read?: boolean
}

export interface Counts {
  unread: number
  starred: number
  in_progress: number
  podcasts_unread: number
  subscriptions: Record<string, number>
  collections: Record<string, number>
}

export interface Tag {
  name: string
  count: number
}

// ---------- Import / export ----------

export interface ImportResult {
  imported: number
  skipped: number
  collections_created: number
  errors: { url: string; message: string }[]
}

export interface EbookOptions {
  subscription_id?: ID
  collection_id?: ID
  kind?: FeedKind
  limit?: number
  mark_read?: boolean
  title?: string
}

export interface DigestOptions {
  collection_ids?: ID[]
  subscription_ids?: ID[]
  since?: ISODate
  title?: string
  theme?: 'light' | 'dark' | 'auto'
}

// ---------- AI ----------

export interface AiStatus {
  enabled: boolean
  base_url: string
  model: string
  configured: boolean
  pending_tagging: number
  pending_summaries: number
  last_error: string | null
}

export interface AiTestResult {
  ok: boolean
  model: string
  message: string
  latency_ms: number
}

export interface CollectionSuggestion {
  collection_id: ID | null
  name: string
  confidence: number
}

export interface OrganizeSuggestion {
  subscription_id: ID
  collection_ids: ID[]
  new_collections: string[]
}

// ---------- System ----------

export interface SystemSettings {
  default_fetch_interval_minutes: number
  retention_days: number
  min_items_per_feed: number
  expire_unread: boolean
  max_concurrent_fetches: number
  ai_enabled: boolean
  ai_base_url: string
  ai_api_key: string
  ai_model: string
  ai_auto_tag: boolean
  ai_auto_summarize: boolean
  ai_max_tags_per_item: number
}

export interface SystemStatus {
  version: string
  scheduler_running: boolean
  feeds_total: number
  items_total: number
  users_total: number
  last_refresh_at: ISODate | null
  last_expiry_at: ISODate | null
  next_refresh_at: ISODate | null
  media_bytes: number
  db_bytes: number
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown }
}
