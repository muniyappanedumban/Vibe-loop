// R50 Smart filters (vibeloop5 contract: GET /smart-filters?mode=hush|glow&lang=xx). Pure helpers the editor renders with (tested).
// The phone fills the words: never coordinates, the city only from what the person chose, time/date in India time for India.
export type SfStyle = { font?: string; weight?: number; size?: number; color?: string; bg?: string; bgAlpha?: number; gradient?: string[]; opacity?: number;
  align?: 'left' | 'center' | 'right'; letterSpacing?: number; lineSpacing?: number; rotation?: number; position?: { x: number; y: number };
  animation?: Anim; durationMs?: number; lens?: string; hours?: 12 | 24 };
export type Anim = 'none' | 'fade' | 'pop' | 'slide' | 'typewriter' | 'pulse';
export type SfTemplate = { id: string; type: 'smartText' | 'time' | 'location' | 'mood' | 'weather' | 'date' | 'festival'; name: string; category?: string; text: Record<string, string>; style: SfStyle; animated?: boolean };
export const ANIMS: readonly Anim[] = ['none', 'fade', 'pop', 'slide', 'typewriter', 'pulse'];
/** Fonts the app can draw. Anything else falls back to the default — never a URL. Display fonts need the owner's OK to add. */
export const FONTS = ['NotoSans', 'NotoSansTamil', 'NotoSansDevanagari', 'NotoSansTelugu'] as const;
const HEX = /^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$/;
const clamp = (v: unknown, lo: number, hi: number, d: number) => (typeof v === 'number' && isFinite(v) ? Math.min(hi, Math.max(lo, v)) : d);
/** The words for this language: the asked language, else English, else the first one. */
export const pickText = (t: Record<string, string>, lang: string) => t?.[lang] ?? t?.en ?? Object.values(t ?? {})[0] ?? '';
/** Only safe, known values reach the screen. */
export function safeStyle(s: SfStyle = {}): Required<Pick<SfStyle, 'size' | 'weight' | 'opacity' | 'animation'>> & SfStyle {
  return { ...s, font: (FONTS as readonly string[]).includes(s.font ?? '') ? s.font : 'NotoSans', size: clamp(s.size, 8, 200, 28), weight: clamp(s.weight, 100, 900, 700),
    opacity: clamp(s.opacity, 0, 1, 1), bgAlpha: clamp(s.bgAlpha, 0, 1, 0), color: HEX.test(s.color ?? '') ? s.color : '#FFFFFF', bg: HEX.test(s.bg ?? '') ? s.bg : undefined,
    gradient: (s.gradient ?? []).filter(c => HEX.test(c)).slice(0, 4), animation: ANIMS.includes(s.animation as Anim) ? s.animation! : 'none',
    durationMs: clamp(s.durationMs, 0, 60000, 0), rotation: clamp(s.rotation, -180, 180, 0),
    position: s.position ? { x: clamp(s.position.x, 0, 1, 0.5), y: clamp(s.position.y, 0, 1, 0.5) } : { x: 0.5, y: 0.5 } };
}
export type Fill = { name?: string; city?: string | null; district?: string | null; state?: string | null; now: number; tz?: string; hours?: 12 | 24;
  /** auto-fill off: what the person typed instead */ auto?: { time: boolean; place: boolean }; typed?: { time?: string; date?: string; city?: string } };
/** Fills {time} {date} {weekday} {month} {year} {city} {district} {state} {name}; {weather} stays empty (no source). Unknown tokens are removed. */
export function fillTokens(text: string, f: Fill): string {
  const tz = f.tz ?? 'Asia/Kolkata'; const d = new Date(f.now); const o = (x: Intl.DateTimeFormatOptions) => d.toLocaleString('en-IN', { timeZone: tz, ...x });
  const at = f.auto?.time !== false, ap = f.auto?.place !== false;
  const map: Record<string, string> = { time: at ? o({ hour: 'numeric', minute: '2-digit', hour12: f.hours !== 24 }) : f.typed?.time ?? '', date: at ? o({ day: 'numeric', month: 'short', year: 'numeric' }) : f.typed?.date ?? '',
    weekday: at ? o({ weekday: 'long' }) : '', month: at ? o({ month: 'long' }) : '', year: at ? o({ year: 'numeric' }) : '',
    city: ap ? f.city ?? '' : f.typed?.city ?? '', district: ap ? f.district ?? '' : '', state: ap ? f.state ?? '' : '', name: f.name ?? '', weather: '' };
  return text.replace(/\{(\w+)\}/g, (_, k) => map[k] ?? '').replace(/\s{2,}/g, ' ').trim();
}
/** Shown when the master and its collection switch are on (sf<Type>). Auto-fill switches decide only whether the phone fills
 *  {time}/{date} and {city} by itself; without them the person types them. Weather shows as decoration; real values need weatherInfo+sfWeatherInfo. */
export function templateOn(t: SfTemplate, sw: Record<string, unknown>): boolean {
  if (sw.smartFilters !== true) return false;
  return sw[`sf${t.type[0].toUpperCase()}${t.type.slice(1)}`] === true;   // server 6ce6b216: one switch per type
}
export const autoFill = (sw: Record<string, unknown>) => ({ time: sw.sfAutoTime === true, place: sw.sfAutoLocation === true, weather: sw.weatherInfo === true && sw.sfWeatherInfo === true });

// A person's own lines (sfCustomTemplates, OFF).
export const MOST_LINES = 10, LONGEST_LINE = 60;
export const cleanLine = (t: string): string => t.replace(/\s+/g, ' ').trim().slice(0, LONGEST_LINE);
/** Newest first, each line once. */
export const withLine = (list: string[], t: string): string[] => { const v = cleanLine(t); return v ? [v, ...list.filter(x => x !== v)].slice(0, MOST_LINES) : list; };
export const lineLook = (t: string): SfTemplate => ({ id: `own:${t}`, type: 'smartText', name: t, text: { en: t }, style: { size: 28 } }) as SfTemplate;
