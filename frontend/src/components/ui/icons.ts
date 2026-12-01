// Lucide icon lookup by kebab-case name (Collection.icon). OWNED BY FE-SHELL.
// A curated set keeps the bundle small (importing every lucide icon would add ~500KB).
//
//   import { resolveIcon, ICON_CHOICES } from '@/components/ui/icons'
//   resolveIcon('newspaper')        // → Newspaper component
//   resolveIcon('unknown-thing')    // → Folder (safe fallback)
//   ICON_CHOICES                    // [{ name: 'newspaper', component }] — use for icon pickers
//
// Also accepts PascalCase ('BookOpen') and a few common aliases. Add icons here if you need more.
import type { Component } from 'vue'
import {
  Newspaper, Rss, Podcast, Mic, Headphones, Music, Radio, Book, BookOpen, Library, GraduationCap, Code, Terminal, Cpu, Laptop, Smartphone, Gamepad2, Film, Tv, Camera, Image, Palette, Brush, PenTool, Feather, Pencil, Globe, Earth, Map, MapPin, Plane, Car, Bike, Mountain, Trees, Leaf, Flower, Flower2, Sprout, Sun, Moon, Cloud, Star, Heart, Sparkles, Zap, Flame, Coffee, Utensils, ChefHat, Pizza, Wine, ShoppingBag, ShoppingCart, Briefcase, Building2, Landmark, Scale, Gavel, TrendingUp, ChartLine, ChartBar, DollarSign, Bitcoin, Wallet, FlaskConical, Atom, Microscope, Dna, Brain, Stethoscope, HeartPulse, Dumbbell, Trophy, Medal, Baby, Dog, Cat, PawPrint, Fish, Bird, House, Hammer, Wrench, Settings, Shield, Lock, Bug, Rocket, Lightbulb, Megaphone, MessageCircle, Users, User, Smile, Bookmark, Tag, Folder, Inbox, Archive, Calendar, Clock, Bell, Flag, Hash, AtSign, Link, Video, Clapperboard, Shirt, Gem, Crown, Anchor, Ship, Tent, Compass, Telescope, Orbit, Puzzle, Dice5, Ghost, Swords, Vote, Recycle, Waves, Droplet, Snowflake, Umbrella,
} from 'lucide-vue-next'

export const ICONS: Record<string, Component> = {
  'newspaper': Newspaper,
  'rss': Rss,
  'podcast': Podcast,
  'mic': Mic,
  'headphones': Headphones,
  'music': Music,
  'radio': Radio,
  'book': Book,
  'book-open': BookOpen,
  'library': Library,
  'graduation-cap': GraduationCap,
  'code': Code,
  'terminal': Terminal,
  'cpu': Cpu,
  'laptop': Laptop,
  'smartphone': Smartphone,
  'gamepad-2': Gamepad2,
  'film': Film,
  'tv': Tv,
  'camera': Camera,
  'image': Image,
  'palette': Palette,
  'brush': Brush,
  'pen-tool': PenTool,
  'feather': Feather,
  'pencil': Pencil,
  'globe': Globe,
  'earth': Earth,
  'map': Map,
  'map-pin': MapPin,
  'plane': Plane,
  'car': Car,
  'bike': Bike,
  'mountain': Mountain,
  'trees': Trees,
  'leaf': Leaf,
  'flower': Flower,
  'flower-2': Flower2,
  'sprout': Sprout,
  'sun': Sun,
  'moon': Moon,
  'cloud': Cloud,
  'star': Star,
  'heart': Heart,
  'sparkles': Sparkles,
  'zap': Zap,
  'flame': Flame,
  'coffee': Coffee,
  'utensils': Utensils,
  'chef-hat': ChefHat,
  'pizza': Pizza,
  'wine': Wine,
  'shopping-bag': ShoppingBag,
  'shopping-cart': ShoppingCart,
  'briefcase': Briefcase,
  'building-2': Building2,
  'landmark': Landmark,
  'scale': Scale,
  'gavel': Gavel,
  'trending-up': TrendingUp,
  'chart-line': ChartLine,
  'chart-bar': ChartBar,
  'dollar-sign': DollarSign,
  'bitcoin': Bitcoin,
  'wallet': Wallet,
  'flask-conical': FlaskConical,
  'atom': Atom,
  'microscope': Microscope,
  'dna': Dna,
  'brain': Brain,
  'stethoscope': Stethoscope,
  'heart-pulse': HeartPulse,
  'dumbbell': Dumbbell,
  'trophy': Trophy,
  'medal': Medal,
  'baby': Baby,
  'dog': Dog,
  'cat': Cat,
  'paw-print': PawPrint,
  'fish': Fish,
  'bird': Bird,
  'house': House,
  'hammer': Hammer,
  'wrench': Wrench,
  'settings': Settings,
  'shield': Shield,
  'lock': Lock,
  'bug': Bug,
  'rocket': Rocket,
  'lightbulb': Lightbulb,
  'megaphone': Megaphone,
  'message-circle': MessageCircle,
  'users': Users,
  'user': User,
  'smile': Smile,
  'bookmark': Bookmark,
  'tag': Tag,
  'folder': Folder,
  'inbox': Inbox,
  'archive': Archive,
  'calendar': Calendar,
  'clock': Clock,
  'bell': Bell,
  'flag': Flag,
  'hash': Hash,
  'at-sign': AtSign,
  'link': Link,
  'video': Video,
  'clapperboard': Clapperboard,
  'shirt': Shirt,
  'gem': Gem,
  'crown': Crown,
  'anchor': Anchor,
  'ship': Ship,
  'tent': Tent,
  'compass': Compass,
  'telescope': Telescope,
  'orbit': Orbit,
  'puzzle': Puzzle,
  'dice-5': Dice5,
  'ghost': Ghost,
  'swords': Swords,
  'vote': Vote,
  'recycle': Recycle,
  'waves': Waves,
  'droplet': Droplet,
  'snowflake': Snowflake,
  'umbrella': Umbrella,
}

const ALIASES: Record<string, string> = {
  news: 'newspaper', podcasts: 'podcast', tech: 'cpu', technology: 'cpu', science: 'flask-conical', design: 'palette',
  art: 'palette', food: 'utensils', travel: 'plane', sports: 'trophy', sport: 'trophy', finance: 'trending-up', money: 'dollar-sign',
  business: 'briefcase', politics: 'landmark', health: 'heart-pulse', games: 'gamepad-2', gaming: 'gamepad-2', movies: 'film',
  photo: 'camera', photography: 'camera', home: 'house', nature: 'trees', blog: 'feather', blogs: 'feather', writing: 'pen-tool',
  books: 'book-open', reading: 'book-open', programming: 'code', dev: 'code', development: 'code', ai: 'sparkles', world: 'globe',
  'globe-2': 'earth', 'bar-chart': 'chart-bar', 'line-chart': 'chart-line', 'gamepad': 'gamepad-2', 'building': 'building-2', 'dice': 'dice-5', 'flower-2': 'flower-2',
}

export const FALLBACK_ICON: Component = Folder

function toKebab(name: string): string {
  return name
    .trim()
    .replace(/([a-z])([A-Z0-9])/g, '$1-$2')
    .replace(/([0-9])([A-Z])/g, '$1-$2')
    .replace(/[\s_]+/g, '-')
    .toLowerCase()
}

/** Resolve a lucide icon by kebab/Pascal name; returns null for empty input and FALLBACK_ICON for unknown names. */
export function resolveIcon(name: string | null | undefined): Component | null {
  if (!name) return null
  const k = toKebab(name).replace(/-icon$/, '')
  return ICONS[k] ?? ICONS[ALIASES[k] ?? ''] ?? FALLBACK_ICON
}

export const ICON_CHOICES: { name: string; component: Component }[] = Object.entries(ICONS).map(([name, component]) => ({ name, component }))
