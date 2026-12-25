// Places and travel (R154). Off unless the admin opened it; then the person's own switch, Glow and Hush apart. The server asks the same again.
import { useEffect } from 'react';
import { create } from 'zustand';
import { t as $t, useConfig } from './config';
import { call, online, useSession } from './api';
import { date } from './locale';

export type Side = 'glow' | 'hush';
export type TravelSwitch = { key: string; title: string; on: boolean };
export type Mine = Record<Side, TravelSwitch[]>;
export type TravelItem = { id: string; name: string; kind: string; hours: string; phone: string; site: string; lat: number; lng: number; km?: number; more?: { wheels?: number[]; fuel?: string[]; plugs?: string[]; rent?: string } };
export type TravelView = { place: { id?: string; name: string; area: string; kind?: string; hours?: string; phone?: string; site?: string; lat?: number; lng?: number }; exact: boolean;
  about: { text: string; url: string; of?: string } | null; parts: { key: string; title: string; items: TravelItem[] }[]; canSave: boolean; street: boolean; source: string };

const ALONE = new Set(['view360', 'travelEmergency']);   // work without Places and travel
/** What the admin allows. A missing key is off. */
export const adminOpen = (f: Record<string, unknown>, key: string, side: Side) => [key, ...(ALONE.has(key) ? [] : ['travel'])].every(k => f[k] === true && f[`${side}.${k}`] !== false);
/** The person's own switch, from the server's list: what the admin closed isn't in it. */
export const ownOpen = (m: Mine | null, key: string, side: Side) => { const on = (k: string) => !!m?.[side].find(x => x.key === k)?.on; return on(key) && (ALONE.has(key) || on('travel')); };

export const useTravel = create<{ of: string; mine: Mine | null; /** why it could not be read */ no?: string | null }>(() => ({ of: '', mine: null, no: null }));
/** Asked once per account and settings version, and only when a switch is on. */
const load = (of: string) => { if (useTravel.getState().of === of) return; useTravel.setState({ of, mine: null, no: null });
  call<Mine>('GET', '/travel/me').then(mine => { if (useTravel.getState().of === of) useTravel.setState({ mine }); }).catch((e: any) => { if (useTravel.getState().of !== of) return;
    if (e?.status === 404 || e?.status === 403) useTravel.setState({ mine: { glow: [], hush: [] } });      // nothing of it is open here
    else useTravel.setState({ of: '', no: e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.") }); }); };
export function useTravelOn(key: string, side: Side): boolean {
  const open = useConfig(s => adminOpen(s.cfg.features as any, key, side)); const at = useConfig(s => s.loadedAt); const who = useSession(s => s.activeId);
  const mine = useTravel(s => (s.of === `${who}:${at}` ? s.mine : null));
  useEffect(() => { if (open && online()) load(`${who}:${at}`); }, [open, who, at]);
  return open && ownOpen(mine, key, side);
}

/** Why a travel page is not shown (components/TravelOff): being read, could not be read, or closed (neither). Asks nothing by itself: useTravelOn does. */
export function useTravelRead(key: string, side: Side): { wait: boolean; no: string | null; retry: () => void } {
  const open = useConfig(s => adminOpen(s.cfg.features as any, key, side)); const at = useConfig(s => s.loadedAt); const who = useSession(s => s.activeId); const st = useTravel(); const of = `${who}:${at}`;
  const no = open && st.of === '' ? st.no ?? null : null;
  return { wait: open && !no && !(st.of === of && st.mine), no, retry: () => load(of) };
}

export { kmBetween, dirLink } from './vibeDistance';
export const mapLink = (lat: number, lng: number) => `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;
export const streetLink = (lat: number, lng: number) => `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lng}`;
export const far = (km?: number) => (km == null ? '' : km < 1 ? `${Math.max(10, Math.round(km * 100) * 10)} m` : `${km.toFixed(1)} km`);
/** A full turn is stored as a picture exactly twice as wide as high. Small ones would only show blocks. */
export const isFullTurn = (w: number, h: number) => h > 0 && w >= 1000 && Math.abs(w / h - 2) < 0.02;
/** 360° opens the file itself, so it is offered only when nothing was done to the picture: a crop, a cut, a sticker or a filter may hide something.
 *  Every mark must be empty; in a video's edit the render worker's own notes, its cover picture and speed 1 don't count. */
export const untouched = (...marks: unknown[]): boolean => marks.every(m => m == null || m === false || m === 0 || m === '' || m === 'none' || (Array.isArray(m) ? m.length === 0
  : typeof m === 'object' && Object.entries(m as object).every(([k, v]) => k.startsWith('render') || k === 'poster' || (k === 'speed' && v === 1) || untouched(v))));
/** Dots of a sketch map, centre = the place, as fractions of its half width. */
export const spread = (lat: number, lng: number, items: { lat: number; lng: number }[]) => {
  const p = items.map(i => ({ x: (i.lng - lng) * Math.cos(lat * Math.PI / 180), y: lat - i.lat })); const m = Math.max(1e-9, ...p.map(q => Math.hypot(q.x, q.y)));
  return p.map(q => ({ x: q.x / m, y: q.y / m })); };
/** The stops of a day in order, as a route in Maps (its links hold 9 between the first and the last). */
export const routeLink = (items: { place?: { lat: number; lng: number } | null }[]) => { const p = items.filter(i => i.place).map(i => `${i.place!.lat},${i.place!.lng}`); if (p.length < 2) return null;
  const mid = p.slice(1, -1).slice(0, 9); return `https://www.google.com/maps/dir/?api=1&origin=${p[0]}&destination=${p[p.length - 1]}${mid.length ? `&waypoints=${encodeURIComponent(mid.join('|'))}` : ''}`; };
export const tripCost = (days: { items: { cost?: number | null }[] }[]) => days.reduce((n, d) => n + d.items.reduce((m, i) => m + (i.cost ?? 0), 0), 0);
/** Day n (from 0) of a trip that starts on this date: "Sat 30 Jan". */
export const tripDay = (starts: string | null | undefined, n: number) => { const d = starts ? new Date(`${starts}T00:00:00Z`) : null; if (!d || Number.isNaN(+d)) return '';
  d.setUTCDate(d.getUTCDate() + n); return date(d, { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' }).replace(',', ''); };
/** Is a place open? Only for hours we can read for sure ("24/7", "Mo-Sa 09:00-18:00, 19:00-22:00; Su off"); anything else answers null and nothing is shown. at: India time. */
const DAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];
export const isOpen = (hours: string, at: Date): boolean | null => {
  const h = hours.trim(); if (!h) return null; if (h === '24/7') return true;
  const ist = new Date(at.getTime() + 19_800_000); const day = ist.getUTCDay(); const min = ist.getUTCHours() * 60 + ist.getUTCMinutes(); let open: boolean | null = null;
  for (const rule of h.split(';').map(x => x.trim()).filter(Boolean)) {
    const m = rule.match(/^(?:((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:[-,](?:Mo|Tu|We|Th|Fr|Sa|Su))*)\s+)?(off|closed|\d\d:\d\d-\d\d:\d\d(?:\s*,\s*\d\d:\d\d-\d\d:\d\d)*)$/); if (!m) return null;
    const days = !m[1] ? [0, 1, 2, 3, 4, 5, 6] : m[1].split(',').flatMap(r => { const [a, b = a] = r.split('-').map(d => DAYS.indexOf(d)); const out = [a]; while (out[out.length - 1] !== b) out.push((out[out.length - 1] + 1) % 7); return out; });
    const spans = /^\d/.test(m[2]) ? m[2].split(',').map(x => x.trim().split('-').map(t => Number(t.slice(0, 2)) * 60 + Number(t.slice(3)))) : [];
    if (days.includes(day)) open = spans.some(([a, b]) => (b > a ? min >= a && min < b : min >= a));
    if (days.includes((day + 6) % 7) && spans.some(([a, b]) => b <= a && min < b)) return true;   // still open from last night
  }
  return open ?? false; };
export type TravelNote = { id: string; sort: 'alert' | 'link'; part: string; area: string; title: string; text: string; url: string; until: number | null };
