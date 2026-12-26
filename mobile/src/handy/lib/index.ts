// Handy answers: the whole book that people see. The admin panel adds its own part (desk.ts) on top.
import { BOOK, type Handy } from './base';
import './glow'; import './hush'; import './raji'; import './shop'; import './work'; import './money'; import './care'; import './sites';

export type Sec = { id: string; name: string; where: string };
export const SECTIONS: Sec[] = [
  { id: 'feed', name: 'Glow feed', where: 'Glow home, Find, comments' },
  { id: 'video', name: 'Stories and videos', where: 'Stories, Videos, series' },
  { id: 'make', name: 'Create', where: 'Camera, photo, video and design makers' },
  { id: 'chat', name: 'Hush chat', where: 'One-to-one chats. Everything here is worked out on the phone.' },
  { id: 'call', name: 'Calls', where: 'Voice, video and group calls' },
  { id: 'group', name: 'Groups and communities', where: 'Hush groups, local groups, events' },
  { id: 'raji', name: 'RAJI', where: 'RAJI in chat, by voice and inside every page' },
  { id: 'day', name: 'My Day', where: 'My Day. What you write stays on the phone.' },
  { id: 'family', name: 'Family and elders', where: 'My family, Elder Mode, family groups' },
  { id: 'shop', name: 'Shop and stores', where: 'Shop, VIBE STORE, store pages' },
  { id: 'move', name: 'Delivery and Lift', where: 'Drivers, parcels, Lift' },
  { id: 'trip', name: 'Travel and VibeMap', where: 'Trips, VibeMap, local guide' },
  { id: 'work', name: 'Jobs, learning, colleges', where: 'Jobs, Learn, colleges' },
  { id: 'play', name: 'Games and watching', where: 'Chat games, competitions, Party' },
  { id: 'creator', name: 'Creators', where: 'Creator Studio, earnings, brand work' },
  { id: 'biz', name: 'Business and leads', where: 'Business, leads, bookings' },
  { id: 'ads', name: 'Ads Manager', where: 'Ads Manager in the app and on the website. Ads stay on Glow only.' },
  { id: 'pay', name: 'Payments and money', where: 'Payments, plans, bills, My money. These only calculate; no money moves.' },
  { id: 'safe', name: 'Safety and privacy', where: 'Safety centre, sign-in, reports' },
  { id: 'set', name: 'Notices, settings, languages', where: 'Notifications, Control Room, languages' },
  { id: 'web', name: 'Web app and websites', where: 'Web app, public website, landing pages, LoopVib Sites' },
  { id: 'admin', name: 'Admin and staff', where: 'Admin panel' },
  { id: 'fast', name: 'Speed, offline, quality', where: 'Works behind every page' },
  { id: 'home', name: 'Home, services, pets', where: 'Home services, My Day at home, Pet Corner' },
];
export { BOOK };
export const handy = (id: string): Handy | undefined => BOOK.find(x => x.id === id);
/** What an answer starts with, before anybody types. */
export const first = (x: Handy): Record<string, any> => Object.fromEntries(x.ins.map(i => [i.k, i.def]));
/** A value that somebody typed, inside the limits of its box. */
export const within = (i: Handy['ins'][number], v: unknown): number | string => {
  if (i.type === 'n') { const x = Number(v), lo = i.min ?? 0, hi = i.max ?? 1e9; return Number.isFinite(x) ? Math.min(hi, Math.max(lo, x)) : Number(i.def); }
  if (i.type === 'c') return i.opts?.includes(String(v)) ? String(v) : String(i.def);
  return String(v ?? '').slice(0, 2000);
};
export const answer = (x: Handy, v: Record<string, unknown>) => x.f(Object.fromEntries(x.ins.map(i => [i.k, within(i, v[i.k] ?? i.def)])));
