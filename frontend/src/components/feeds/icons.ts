// Curated collection icons (kebab-case lucide names → components) and colour swatches.
// Other agents may import `collectionIcon()` to render a collection's icon consistently.
import type { Component } from 'vue'
import { resolveIcon } from '@/components/ui/icons'
import {
  Atom, Baby, Bike, BookOpen, Bot, Brain, Briefcase, Camera, Coffee, Coins, Code, Cpu, Dumbbell, Feather, Film,
  FlaskConical, Folder, Gamepad2, Globe, GraduationCap, Hammer, Headphones, Heart, HeartPulse, House, Landmark, Leaf,
  Library, Lightbulb, Megaphone, Mic, Mountain, Music, Newspaper, Palette, PawPrint, Plane, Podcast, Rocket, Rss, Scale,
  Shield, Smartphone, Sparkles, Star, Sun, Tag, Telescope, TrendingUp, Trophy, Users, Utensils, Zap,
} from 'lucide-vue-next'

export const COLLECTION_ICONS: Record<string, Component> = {
  folder: Folder,
  newspaper: Newspaper,
  globe: Globe,
  landmark: Landmark,
  megaphone: Megaphone,
  cpu: Cpu,
  code: Code,
  smartphone: Smartphone,
  bot: Bot,
  zap: Zap,
  'flask-conical': FlaskConical,
  atom: Atom,
  telescope: Telescope,
  rocket: Rocket,
  brain: Brain,
  briefcase: Briefcase,
  'trending-up': TrendingUp,
  coins: Coins,
  scale: Scale,
  shield: Shield,
  palette: Palette,
  feather: Feather,
  'book-open': BookOpen,
  library: Library,
  camera: Camera,
  film: Film,
  music: Music,
  headphones: Headphones,
  mic: Mic,
  podcast: Podcast,
  'gamepad-2': Gamepad2,
  trophy: Trophy,
  dumbbell: Dumbbell,
  bike: Bike,
  mountain: Mountain,
  plane: Plane,
  leaf: Leaf,
  sun: Sun,
  'heart-pulse': HeartPulse,
  utensils: Utensils,
  coffee: Coffee,
  house: House,
  hammer: Hammer,
  'paw-print': PawPrint,
  baby: Baby,
  users: Users,
  'graduation-cap': GraduationCap,
  lightbulb: Lightbulb,
  sparkles: Sparkles,
  star: Star,
  heart: Heart,
  tag: Tag,
  rss: Rss,
}

export const ICON_NAMES = Object.keys(COLLECTION_ICONS)

export function collectionIcon(name: string | null | undefined): Component {
  if (!name) return Folder
  return COLLECTION_ICONS[name] ?? resolveIcon(name) ?? Folder
}

/** Collection colour swatches (data values stored on the collection, applied via inline style). */
export const COLOR_SWATCHES = [
  '#e8590c', '#e03131', '#d6336c', '#ae3ec9', '#7048e8', '#4263eb',
  '#1c7ed6', '#0c8599', '#099268', '#2f9e44', '#66a80f', '#f08c00',
  '#a0522d', '#868e96',
]

export function randomSwatch(seed?: string): string {
  if (!seed) return COLOR_SWATCHES[Math.floor(Math.random() * COLOR_SWATCHES.length)]!
  let h = 0
  for (const c of seed) h = (h * 31 + c.charCodeAt(0)) >>> 0
  return COLOR_SWATCHES[h % COLOR_SWATCHES.length]!
}

/** Guess a fitting icon for a collection name (used by quick-create flows). */
export function guessIcon(name: string): string {
  const n = name.toLowerCase()
  const rules: [RegExp, string][] = [
    [/news|world|daily|politic/, 'newspaper'],
    [/tech|gadget|hardware/, 'cpu'],
    [/code|dev|program|software|web/, 'code'],
    [/\bai\b|machine|robot|ml\b/, 'bot'],
    [/science|research|lab/, 'flask-conical'],
    [/space|astro|nasa/, 'rocket'],
    [/business|work|startup|career/, 'briefcase'],
    [/financ|money|market|econom|invest/, 'trending-up'],
    [/design|art|creative/, 'palette'],
    [/book|read|literat|writ/, 'book-open'],
    [/photo/, 'camera'],
    [/film|movie|tv|cinema/, 'film'],
    [/music|audio/, 'music'],
    [/podcast|show|listen/, 'podcast'],
    [/game|gaming/, 'gamepad-2'],
    [/sport|football|soccer|nba|f1/, 'trophy'],
    [/fitness|health|run/, 'heart-pulse'],
    [/food|cook|recipe/, 'utensils'],
    [/travel|trip/, 'plane'],
    [/nature|climate|garden|green/, 'leaf'],
    [/home|diy|house/, 'house'],
    [/family|kid|parent/, 'baby'],
    [/blog|friend|people|personal/, 'users'],
    [/learn|school|educat/, 'graduation-cap'],
    [/idea|inspir/, 'lightbulb'],
    [/secur|privacy/, 'shield'],
  ]
  for (const [re, icon] of rules) if (re.test(n)) return icon
  return 'folder'
}
