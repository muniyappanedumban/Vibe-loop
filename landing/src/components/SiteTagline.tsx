// Taglines on the website (owner OK 19 Dec, TAGLINES; vl7 owns the settings, this is the site part).
// Reads GET /public/taglines?place=website. OFF, no server, or no answer = nothing is shown and the page reads as before. No emojis:
// the three small marks are our own line drawings (India flag with its wheel, Adhiyaman's crown and spear, Hogenakkal falls with a coracle).
import { useEffect, useState } from 'react';
import { config } from '../config';

type Lang = 'en' | 'ta' | 'hi';
type Line = string | string[];      // the server sends a list of lines per language (21 Dec); older answers sent one line
export type Taglines = { on: boolean; line?: Line; lines?: Partial<Record<Lang, Line>>; icons?: boolean | string[] };
const first = (v: Line | undefined) => (Array.isArray(v) ? v.find(x => typeof x === 'string' && x.trim()) : typeof v === 'string' ? v : '') || '';

export function pickLine(t: Taglines | null, lang: string): string | null {
  if (!t || t.on !== true) return null;
  const l = (first(t.lines?.[lang as Lang]) || first(t.lines?.en) || first(t.line)).trim();      // a list made .trim() throw and the whole home page went blank
  return l && l.length <= 80 && !/\p{Extended_Pictographic}/u.test(l) ? l : null;
}

export function useTaglines(): Taglines | null {
  const [t, setT] = useState<Taglines | null>(null);
  useEffect(() => {
    if (!config.apiBaseUrl) return; const ctrl = new AbortController(); const stop = setTimeout(() => ctrl.abort(), 8000);
    fetch(config.apiBaseUrl + '/public/taglines?place=website', { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } })
      .then(r => (r.ok ? r.json() : null)).then(v => setT(v && typeof v === 'object' ? v : null)).catch(() => {}).finally(() => clearTimeout(stop));
    return () => { ctrl.abort(); clearTimeout(stop); };
  }, []);
  return t;
}

const S = { width: 22, height: 22, viewBox: '0 0 24 24', 'aria-hidden': true } as const;
export const IndiaFlag = () => <svg {...S}><rect x="2" y="5" width="20" height="4.67" fill="#FF9933" /><rect x="2" y="9.67" width="20" height="4.66" fill="#FFFFFF" /><rect x="2" y="14.33" width="20" height="4.67" fill="#138808" /><circle cx="12" cy="12" r="1.9" fill="none" stroke="#000080" strokeWidth="0.6" /><circle cx="12" cy="12" r="0.35" fill="#000080" />{Array.from({ length: 24 }, (_, i) => { const a = (i * Math.PI) / 12; return <line key={i} x1="12" y1="12" x2={12 + 1.9 * Math.cos(a)} y2={12 + 1.9 * Math.sin(a)} stroke="#000080" strokeWidth="0.15" />; })}<rect x="2" y="5" width="20" height="14" fill="none" stroke="currentColor" strokeOpacity="0.25" strokeWidth="0.5" /></svg>;
export const Adhiyaman = () => <svg {...S} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M7 6l2 2 3-3 3 3 2-2v4H7z" /><path d="M8 11h8v4c0 3-4 5-4 5s-4-2-4-5z" /><path d="M19 3v18M17.5 5L19 2.5 20.5 5" /></svg>;
export const Hogenakkal = () => <svg {...S} fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M3 4h7M5 4v9M8 4v8M14 4h7M16 4v8M19 4v9" /><path d="M2 17c2-1 4-1 6 0s4 1 6 0 4-1 6 0" /><path d="M9 19.5a3 2 0 0 0 6 0z" /></svg>;

export function SiteTagline({ lang = 'en' }: { lang?: string }) {
  const t = useTaglines(); const line = pickLine(t, lang); if (!line) return null;
  return <p className="site-tagline">{(Array.isArray(t?.icons) ? t.icons.length > 0 : t?.icons !== false) ? <span className="site-tagline__marks"><IndiaFlag /><Adhiyaman /><Hogenakkal /></span> : null}<span>{line}</span></p>;
}
