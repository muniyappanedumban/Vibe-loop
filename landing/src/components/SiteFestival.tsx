// The festival of the day on the home page (festival_more.py, features.festivalSite, OFF): one line, one colour and a small still picture, from the days of all India.
// Only Home asks for it: pages about payment, safety, law, help and sign-in stay plain. No answer, OFF or a quiet day: nothing is shown.
import { useEffect, useState } from 'react';
import { config } from '../config';

export type SiteFest = { on: boolean; name?: string; line?: string; accent?: string; ink?: string; pic?: string; endAt?: number };
const HEX = /^#[0-9a-f]{6}$/i;
/** What may be shown now: whole, short, with plain colours and a picture of our own server; over when its day is over. Pure. */
export const festNow = (f: SiteFest | null, now: number): Required<Omit<SiteFest, 'on'>> | null =>
  f?.on === true && !!f.name && !!f.line && f.line.length <= 120 && HEX.test(f.accent ?? '') && HEX.test(f.ink ?? '') && (f.endAt ?? 0) > now && /^(|live-engine\/[\w.-]+\/fest\/[\w-]+\.webp)$/.test(f.pic ?? '')
    ? { name: f.name, line: f.line, accent: f.accent!, ink: f.ink!, pic: f.pic ?? '', endAt: f.endAt! } : null;

export function SiteFestival() {
  const [f, setF] = useState<SiteFest | null>(null);
  useEffect(() => {
    if (!config.apiBaseUrl) return; const ctrl = new AbortController(); const stop = setTimeout(() => ctrl.abort(), 8000);
    fetch(config.apiBaseUrl + '/public/festival', { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } })
      .then(r => (r.ok ? r.json() : null)).then(v => setF(v && typeof v === 'object' ? v : null)).catch(() => {}).finally(() => clearTimeout(stop));
    return () => { ctrl.abort(); clearTimeout(stop); };
  }, []);
  const x = festNow(f, Date.now()); if (!x) return null;
  return <p className="site-festival" style={{ background: x.accent, color: x.ink }}>{x.pic ? <img src={`${config.apiBaseUrl.replace(/\/$/, '')}/${x.pic}`} alt="" width={28} height={36} /> : null}<span>{x.line}</span></p>;
}
