// One-click "Popular starters" shown in the Add feed dialog when the input is empty.
import type { FeedKind } from '@/api/types'

export interface Starter {
  title: string
  url: string
  kind: FeedKind
  blurb: string
  color: string
  topic: string
}

export const STARTERS: Starter[] = [
  { title: 'BBC News', url: 'https://feeds.bbci.co.uk/news/rss.xml', kind: 'article', blurb: 'World headlines', color: '#b80000', topic: 'News' },
  { title: 'The Guardian', url: 'https://www.theguardian.com/world/rss', kind: 'article', blurb: 'World news & analysis', color: '#052962', topic: 'News' },
  { title: 'The Verge', url: 'https://www.theverge.com/rss/index.xml', kind: 'article', blurb: 'Tech, science & culture', color: '#5200ff', topic: 'Tech' },
  { title: 'Ars Technica', url: 'https://feeds.arstechnica.com/arstechnica/index', kind: 'article', blurb: 'Deep tech reporting', color: '#ff4e00', topic: 'Tech' },
  { title: 'Hacker News', url: 'https://hnrss.org/frontpage', kind: 'article', blurb: 'Front page links', color: '#ff6600', topic: 'Tech' },
  { title: 'Quanta Magazine', url: 'https://www.quantamagazine.org/feed/', kind: 'article', blurb: 'Math, physics & biology', color: '#1f6f8b', topic: 'Science' },
  { title: 'NASA Breaking News', url: 'https://www.nasa.gov/news-release/feed/', kind: 'article', blurb: 'Missions & discoveries', color: '#0b3d91', topic: 'Science' },
  { title: 'The Daily', url: 'https://feeds.simplecast.com/54nAGcIl', kind: 'podcast', blurb: 'NYT news podcast', color: '#2d2d2d', topic: 'Podcast' },
  { title: 'Planet Money', url: 'https://feeds.npr.org/510289/podcast.xml', kind: 'podcast', blurb: 'The economy, explained', color: '#2a9d8f', topic: 'Podcast' },
  { title: 'Up First', url: 'https://feeds.npr.org/510318/podcast.xml', kind: 'podcast', blurb: 'NPR morning briefing', color: '#e76f51', topic: 'Podcast' },
]
