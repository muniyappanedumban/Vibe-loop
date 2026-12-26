// The words and small rules of the page "Handy answers" (pages/HandyDesk.tsx). Pure, so test/handy.test.ts can check them.
import type { Handy } from './lib/base';

export type Rules = { on: boolean; share: number; states: string[]; kinds: string[]; paid: boolean; places: string[]; limit: number; own: boolean; days: number; two: boolean; num: number; since: number; by: string; second: string; /** what an admin asked for and a second person has not said yes to yet */ next: Plain | null };
export type Plain = Omit<Rules, 'since' | 'by' | 'second' | 'next'>;
/** The one number of an answer, from the server: what it means, the usual value, the least and the most. */
export type Num = { label: string; usual: number; least: number; most: number };
export type State = { code: string; name: string };
export const NEW: Rules = { on: false, share: 100, states: [], kinds: [], paid: false, places: [], limit: 0, own: true, days: 0, two: false, num: 0, since: 0, by: '', second: '', next: null };      // num 0: the usual number
export const KINDS: [string, string][] = [['general', 'General'], ['professional', 'Professional'], ['organisation', 'Business']];
export const PLACES: [string, string][] = [['app', 'The app'], ['web', 'The web app']];
export const HOW: Record<Handy['how'], string> = { tool: 'People ask', auto: 'Works by itself', staff: 'For staff' };
export const partKey = (sec: string) => 'handy' + sec[0].toUpperCase() + sec.slice(1);

/** Why somebody does not see an answer: one sentence for each word the server says (backend/app/handy.py reason). */
export const WHY: Record<string, string> = {
  '': 'Sees it', staff: 'Only for staff', part: 'The main switch or the switch of this part is off for this person', waits: 'It waits for something the app does not have yet', off: 'This answer is off', two: 'It waits for the yes of a second person',
  ended: 'Its days are over', state: 'Not open in this person’s state', kind: 'Not open for this kind of account', plan: 'Only with a paid plan', place: 'Not open here (app or web app)', share: 'This person is outside the share', mine: 'The person hid it', limit: 'Used up for today',
};
/** What the rules mean, in one line. Empty when everybody gets it. fixed: nobody can hide this one anyway, so that is no rule an admin made. */
export function rulesLine(r: Plain, states: State[], num?: Num, fixed = false): string {
  const name = (c: string) => states.find(s => s.code === c)?.name ?? c; const some = (l: string[]) => (l.length > 3 ? `${l.slice(0, 3).join(', ')} and ${l.length - 3} more` : l.join(', '));
  return [r.share < 100 ? `${r.share}% of people` : '', r.states.length ? some(r.states.map(name)) : '', r.kinds.length ? some(KINDS.filter(k => r.kinds.includes(k[0])).map(k => k[1])) : '', r.paid ? 'paid plans only' : '', r.places.length === 1 ? PLACES.find(p => p[0] === r.places[0])![1].toLowerCase() + ' only' : '',
    num && r.num && r.num !== num.usual ? `${num.label}: ${r.num}` : '', r.limit ? `${r.limit} a day` : '', r.days ? `ends after ${r.days} ${r.days === 1 ? 'day' : 'days'}` : '', r.own || fixed ? '' : 'people can’t hide it', r.two ? 'changes need a second yes' : ''].filter(Boolean).join(' · ');
}
export const running = (r: Rules, now: number) => r.on && !(r.days > 0 && now > r.since + r.days * 86_400_000);
/** The day it ends, or 0. */
export const endsAt = (r: Rules) => (r.on && r.days ? r.since + r.days * 86_400_000 : 0);
/** In what the server says for Android, iPhone and browser, the same reason is said once. */
export const whyLine = (w: Record<string, string>): string => { const say = (k: string) => WHY[k] ?? k, on = { android: 'Android', ios: 'iPhone', web: 'Web app' } as Record<string, string>, by = new Map<string, string[]>(); for (const k of Object.keys(on)) by.set(w[k] ?? '', [...(by.get(w[k] ?? '') ?? []), on[k]]); return by.size === 1 ? say([...by.keys()][0]) : [...by].map(([k, l]) => `${l.join(' and ')}: ${say(k)}`).join('. '); };
export const bodyOf = (r: Plain, reason: string) => ({ on: r.on, share: r.share, states: r.states, kinds: r.kinds, paid: r.paid, places: r.places.length === PLACES.length ? [] : r.places, limit: r.limit, own: r.own, days: r.days, two: r.two, num: r.num, reason });
/** What a typed number becomes: nothing or the usual one is 0 (it then follows the usual number), everything else stays between the least and the most. */
export const numOf = (typed: string, n: Num): number => { const v = Math.round(Number(typed)); return !typed.trim() || !Number.isFinite(v) || v === n.usual ? 0 : Math.max(n.least, Math.min(n.most, v)); };
export type Filter = { q: string; sec: string; how: '' | Handy['how']; state: '' | 'on' | 'off' | 'waits' | 'rules' };
export const NONE: Filter = { q: '', sec: '', how: '', state: '' };
export function fits(x: Handy, r: Rules, waits: boolean, f: Filter, now = Date.now(), num?: Num, fixed = false): boolean {
  const w = f.q.trim().toLowerCase(); if (w && !`${x.name} ${x.say} ${x.sec}`.toLowerCase().includes(w)) return false;
  return (!f.sec || x.sec === f.sec) && (!f.how || x.how === f.how) && (!f.state || (f.state === 'waits' ? waits : f.state === 'on' ? running(r, now) : f.state === 'off' ? !running(r, now) && !waits : rulesLine(r, [], num, fixed) !== '' || !!r.next));
}
/** A drawing for the panel: its colour words become colours, and it is shown as a picture, so nothing in it can run. */
const COL: Record<string, string> = { acc: '#1F56D6', ink: '#18181B', field: '#EEF2FF', line: '#D4D4D8', bad: '#C21F33', card: '#FFFFFF' };
export const picture = (xml: string) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace(/var\(--(\w+)\)/g, (_, k: string) => COL[k] ?? COL.ink));
