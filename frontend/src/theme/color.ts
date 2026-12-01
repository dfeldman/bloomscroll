// Tiny colour toolkit for the theme engine: parsing, mixing, WCAG contrast. No dependencies.

export interface RGBA {
  r: number // 0..255
  g: number
  b: number
  a: number // 0..1
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

/** Parse #rgb, #rgba, #rrggbb, #rrggbbaa, rgb(), rgba(). Returns null when unparseable. */
export function parseColor(input: string | null | undefined): RGBA | null {
  if (!input) return null
  const s = input.trim().toLowerCase()
  if (s.startsWith('#')) {
    let h = s.slice(1)
    if (h.length === 3 || h.length === 4) h = [...h].map((c) => c + c).join('')
    if (!/^[0-9a-f]{6}([0-9a-f]{2})?$/.test(h)) return null
    const n = (i: number) => parseInt(h.slice(i, i + 2), 16)
    return { r: n(0), g: n(2), b: n(4), a: h.length === 8 ? n(6) / 255 : 1 }
  }
  const m = s.match(/^rgba?\(([^)]+)\)$/)
  if (m && m[1]) {
    const parts = m[1].split(/[\s,/]+/).filter(Boolean)
    if (parts.length < 3) return null
    const ch = (p: string) => (p.endsWith('%') ? (parseFloat(p) / 100) * 255 : parseFloat(p))
    const alpha = parts[3] != null ? (parts[3].endsWith('%') ? parseFloat(parts[3]) / 100 : parseFloat(parts[3])) : 1
    const [r, g, b] = [ch(parts[0]!), ch(parts[1]!), ch(parts[2]!)]
    if ([r, g, b, alpha].some((v) => Number.isNaN(v))) return null
    return { r: clamp(r, 0, 255), g: clamp(g, 0, 255), b: clamp(b, 0, 255), a: clamp(alpha, 0, 1) }
  }
  return null
}

export function isValidColor(s: string): boolean {
  return parseColor(s) != null
}

const hex2 = (v: number) => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')

export function toHex(c: RGBA): string {
  return `#${hex2(c.r)}${hex2(c.g)}${hex2(c.b)}`
}

export function toCss(c: RGBA): string {
  if (c.a >= 0.999) return toHex(c)
  return `rgba(${Math.round(c.r)}, ${Math.round(c.g)}, ${Math.round(c.b)}, ${+c.a.toFixed(3)})`
}

/** Normalise any parseable colour to #rrggbb (alpha dropped). Fallback when unparseable. */
export function hexOf(s: string, fallback = '#000000'): string {
  const c = parseColor(s)
  return c ? toHex(c) : fallback
}

/** Alpha-composite `fg` over an opaque `bg`. */
export function composite(fg: RGBA, bg: RGBA): RGBA {
  const a = fg.a
  return { r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a), b: fg.b * a + bg.b * (1 - a), a: 1 }
}

/** Linear mix in sRGB: t=0 → a, t=1 → b. Accepts strings, returns #rrggbb. */
export function mix(a: string, b: string, t: number): string {
  const A = parseColor(a)
  const B = parseColor(b)
  if (!A || !B) return a
  return toHex({ r: A.r + (B.r - A.r) * t, g: A.g + (B.g - A.g) * t, b: A.b + (B.b - A.b) * t, a: 1 })
}

export function withAlpha(color: string, alpha: number): string {
  const c = parseColor(color)
  if (!c) return color
  return toCss({ ...c, a: alpha })
}

function channel(v: number): number {
  const s = v / 255
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}

/** WCAG relative luminance of an opaque colour. */
export function luminance(color: string | RGBA): number {
  const c = typeof color === 'string' ? parseColor(color) : color
  if (!c) return 0
  return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b)
}

/** WCAG contrast ratio (1..21). Translucent foregrounds are composited over the background. */
export function contrast(fg: string, bg: string): number {
  const B = parseColor(bg)
  let F = parseColor(fg)
  if (!F || !B) return 1
  const bgOpaque = { ...B, a: 1 }
  if (F.a < 1) F = composite(F, bgOpaque)
  const l1 = luminance(F)
  const l2 = luminance(bgOpaque)
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)
}

export function isDark(color: string): boolean {
  return luminance(color) < 0.2
}

/** Grade a ratio for normal text. */
export function wcagGrade(ratio: number): 'AAA' | 'AA' | 'AA Large' | 'Fail' {
  if (ratio >= 7) return 'AAA'
  if (ratio >= 4.5) return 'AA'
  if (ratio >= 3) return 'AA Large'
  return 'Fail'
}

/**
 * Nudge `color` towards black or white (whichever increases contrast with `against`)
 * until the contrast ratio is at least `ratio`. Preserves hue reasonably well.
 */
export function ensureContrast(color: string, against: string, ratio: number): string {
  if (contrast(color, against) >= ratio) return hexOf(color)
  const target = luminance(against) > 0.18 ? '#000000' : '#ffffff'
  for (let t = 0.04; t <= 1.0001; t += 0.04) {
    const c = mix(color, target, t)
    if (contrast(c, against) >= ratio) return c
  }
  return target
}

/** Pick the most legible text colour on top of `bg` from the candidates (default: white / near-black). */
export function bestTextOn(bg: string, candidates: string[] = ['#ffffff', '#16130f']): string {
  let best = candidates[0] ?? '#ffffff'
  let bestRatio = 0
  for (const c of candidates) {
    const r = contrast(c, bg)
    if (r > bestRatio) {
      bestRatio = r
      best = c
    }
  }
  return best
}
