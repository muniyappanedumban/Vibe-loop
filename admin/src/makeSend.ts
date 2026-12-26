// "Make and send" (owner, 16 Dec 13:00; switch makeSend, OFF): one short form that makes an ordinary promotion (PromotionIn). Checked in test/makeSend.test.ts.
import { istToMs } from './schedules';

export type Media = { url: string; kind: string };
export type Place = { id: string; name: string; on: boolean; ready: boolean; why?: string | null };
export type Make = { on: boolean; places: Place[]; people: [string, string][]; limits: Record<string, number | null>; quiet: [number, number] | null; account: { id: string; name: string } | null; channel: { id: string; name: string } | null; binDays: number; mine: { roles: string[]; areas: string[] } };
export const KINDS: [string, string][] = [['banner', 'Banner'], ['moving', 'Moving banner'], ['video', 'Video'], ['picture', 'Picture'], ['post', 'Post'], ['poster', 'Poster'], ['notice', 'Notice']];
const FORMAT: Record<string, string> = { banner: 'banner', moving: 'carousel', video: 'video', picture: 'image', post: 'card', poster: 'image', notice: 'text' };
const FIRST: Record<string, string[]> = { post: ['glow'], poster: ['glow', 'hoods'], notice: ['notice'] };
export const ROLES: [string, string][] = [['writer', 'Make'], ['checker', 'Check'], ['sender', 'Send'], ['results', 'Results']];
export const DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const WHERE: [string, string][] = [['home', 'Home'], ['feed', 'Feed'], ['explore', 'Explore'], ['web', 'Website'], ['webapp', 'Web app'], ['adsmgr', 'Ads Manager website'], ['shophome', 'Shop home'], ['shophood', 'Hoods'], ['shopkind', 'Each kind in the shop'], ['shopfoot', 'Foot of the shop'], ['driverhome', 'Driver home'], ['shopstore', 'A store’s page'], ['shopbook', 'Book a visit'], ['lifthome', 'Go (lifts)'], ['storedesk', 'Store owner’s desk']];

export type Form = { kind: string; title: string; text: string; media: Media[]; label: string; link: string; people: string; states: string[]; districts: string[]; pins: string; start: string; end: string; days: number[]; from: string; till: string; perDay: string; every: string; times: string; to: string[]; surfaces: string[] };
export const firstTo = (kind: string, places: Place[]) => (FIRST[kind] ?? ['shown']).filter(i => places.some(p => p.id === i && p.on && p.ready));
export const EMPTY: Form = { kind: 'banner', title: '', text: '', media: [], label: '', link: '', people: 'everyone', states: [], districts: [], pins: '', start: '', end: '', days: [], from: '0', till: '24', perDay: '2', every: '', times: '1', to: ['shown'], surfaces: ['home'] };
const whole = (v: string, lo: number, hi: number) => /^\d{1,4}$/.test(v.trim()) && Number(v) >= lo && Number(v) <= hi;
/** The most for each person in a day, as typed: a number from 1 to 100, null for an empty box (no limit), undefined when it can't be read. */
export const limitOf = (v: string): number | null | undefined => (!v.trim() ? null : whole(v, 1, 100) ? Number(v) : undefined);
const pinsOf = (v: string) => v.split(/[\s,]+/).filter(Boolean);

/** The first thing to put right, in plain words; '' = it can be saved. */
export function problem(f: Form): string {
  const sent = f.to.some(t => t !== 'shown');
  if (!f.title.trim()) return 'Write the first line.';
  if (f.kind === 'video' && f.media[0]?.kind !== 'video') return 'Add a video.';
  if ((f.kind === 'picture' || f.kind === 'poster') && f.media[0]?.kind !== 'image') return 'Add a picture.';
  if (f.kind === 'moving' && (f.media.length < 2 || f.media.some(m => m.kind !== 'image'))) return 'A moving banner needs 2 pictures or more.';
  if (!!f.label.trim() !== !!f.link.trim()) return 'The button needs its words and what it opens.';
  if (f.link.trim() && !/^(https:\/\/\S+|(vibeloop|loopvib):\/\/\S+)$/.test(f.link.trim())) return 'What it opens starts with https:// or vibeloop://';
  if (!f.to.length) return 'Choose where it goes.';
  if (f.to.includes('shown') && !f.surfaces.length) return 'Choose the pages that show it.';
  if (pinsOf(f.pins).some(p => !/^[1-9]\d{5}$/.test(p))) return 'A PIN code has 6 digits.';
  if (f.start && f.end && f.end <= f.start) return 'The end is before the start.';
  if (!whole(f.from, 0, 23) || !whole(f.till, 1, 24) || Number(f.till) <= Number(f.from)) return 'Hours: from 0 to 24, the second one later.';
  if (!whole(f.perDay, 1, 20)) return 'Times a day for each person: 1 to 20.';
  if (sent && f.every && !whole(f.times, 1, 60)) return 'How many times it is sent: 1 to 60.';
  return '';
}

/** What is sent to POST /admin/promotions. */
export function bodyOf(f: Form, brandId: string) {
  const pins = pinsOf(f.pins); const place = !!(f.states.length || f.districts.length || pins.length); const link = f.link.trim(); const h = [Number(f.from), Number(f.till)];
  return { brandId, channel: 'card', klass: 'official', title: f.title.trim(), text: f.text.trim(), format: FORMAT[f.kind] ?? 'banner', modules: ['glow'], surfaces: f.to.includes('shown') ? f.surfaces : ['home'],
    media: f.kind === 'moving' || f.kind === 'notice' ? null : f.media[0] ?? null, cta: link ? { label: f.label.trim(), ...(link.startsWith('https') ? { url: link } : { deepLink: link }) } : null,
    style: { to: f.to, repeat: f.every && f.to.some(t => t !== 'shown') ? { every: f.every, times: Number(f.times) } : null, ...(f.kind === 'moving' ? { frames: f.media.map(m => ({ url: m.url, kind: m.kind })) } : {}) },
    segment: { people: f.people, ...(f.days.length ? { days: [...f.days].sort() } : {}), ...(h[0] > 0 || h[1] < 24 ? { hours: h } : {}) },
    zone: { strict: place, states: f.states, districts: f.districts, pins }, perUserDaily: Number(f.perDay), startAt: istToMs(f.start), endAt: istToMs(f.end) };
}
/** May this person do this step? No roles given = no limit, as before. */
export const may = (m: Make, role: string) => !m.mine.roles.length || m.mine.roles.includes(role);
export const toEveryone = (f: Form) => f.people === 'everyone' && !f.states.length && !f.districts.length && !f.pins.trim();
