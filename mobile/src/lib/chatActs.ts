// Act on a message, and lists with a person and a day (owner's 37 parts, 24 and 25; switches chatActs and listPerson, OFF).
// The words of a chat are read here, on this phone, and nowhere else. Only clear things are found: what could be a number like any other is left alone.
import { num } from './locale';
export type Act = { kind: 'flight' | 'date' | 'phone' | 'address' | 'amount'; text: string; at?: number; number?: string; amount?: number };
const MON = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], WEEK = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
const M = '(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*', W = '(sun|mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?)(?:day)?';
const DAY = new RegExp(`\\b(?:(today|tonight|tomorrow)|(?:on |by |this |next )${W}|${W.replace('(?:day)?', 'day')}|(\\d{1,2})(?:st|nd|rd|th)? ${M}\\b(?:,? (\\d{4}))?|(\\d{1,2})[/.-](\\d{1,2})[/.-](\\d{4}|\\d{2}))\\b`, 'i');
const TIME = /\b(?:at |by )?(\d{1,2})(?:[:.](\d{2}))? ?(am|pm)\b|\b(?:at |by )?([01]?\d|2[0-3]):([0-5]\d)\b/i;
/** The day (and hour) a text names, or null. A day with no hour is nine in the morning; an hour with no day is the next time it comes. */
export function whenIn(text: string, now: number): { at: number; text: string; timed: boolean } | null {
  const n = new Date(now), d = text.match(DAY), t = text.match(TIME); if (!d && !t) return null; let x = new Date(n.getFullYear(), n.getMonth(), n.getDate()); let h = 9, mi = 0;
  if (t) { if (t[3]) { h = +t[1] % 12 + (/pm/i.test(t[3]) ? 12 : 0); mi = +(t[2] ?? 0); if (+t[1] > 12 || +t[1] < 1 || mi > 59) return null; } else { h = +t[4]; mi = +t[5]; } } else if (d && /tonight/i.test(d[1] ?? '')) h = 20;
  if (d) { const w = (d[2] ?? d[3])?.slice(0, 3).toLowerCase(); if (d[1]) { if (/tomorrow/i.test(d[1])) x.setDate(x.getDate() + 1); } else if (w) { let k = (WEEK.indexOf(w) - x.getDay() + 7) % 7; if (!k) k = 7; x.setDate(x.getDate() + k); }
    else { const dd = +(d[4] ?? d[7]), mo = d[5] ? MON.indexOf(d[5].slice(0, 3).toLowerCase()) : +d[8] - 1, yy = d[6] ? +d[6] : d[9] ? (d[9].length === 2 ? 2000 + +d[9] : +d[9]) : x.getFullYear(); let y = new Date(yy, mo, dd); if (y.getMonth() !== mo || y.getDate() !== dd) return null; if (!d[6] && !d[9] && y < x) y = new Date(yy + 1, mo, dd); x = y; } }
  x.setHours(h, mi, 0, 0); if (!d && x.getTime() <= now) x.setDate(x.getDate() + 1);
  return { at: x.getTime(), timed: !!t, text: [d?.[0], t?.[0]].filter(Boolean).join(' ').replace(/^(on|by|this) /i, '').trim() };
}
const FLIGHT = /\b(?:flight(?: (?:no|number))?\.?:? ?(?:is )?)((?:[A-Z]{2}|[A-Z]\d|\d[A-Z]) ?-?\d{2,4})\b|\b(6E|AI|IX|SG|UK|QP|I5|9I|S5|EK|QR|EY|SQ|TR|AK|UL) ?-?(\d{2,4})\b/;
const PHONE = /(?<![\d₹/.-])(?:\+?91[ -]?|0)?([6-9]\d{4}[ -]?\d{5})(?![\d/])/, PIN = /(?<!\d)[1-9]\d{2} ?\d{3}(?!\d)/, PLACE = /\b(street|st\.|road|rd\.?|nagar|salai|colony|cross|main|lane|marg|layout|apartments?|flat|floor|door no|plot|opp\.?|near|block|sector|phase|taluk|district)\b/i;
const AMOUNT = /(?:₹|\brs\.? ?|\binr ?)(\d[\d,]*(?:\.\d{1,2})?)|\b(\d[\d,]*) ?(?:rupees|rs)\b/i;
export function actsIn(text: string | null | undefined, now: number): Act[] {
  const t = (text ?? '').trim(); if (!t || t.length > 2000) return []; const out: Act[] = [];
  const f = t.match(FLIGHT); if (f) out.push({ kind: 'flight', text: (f[1] ?? `${f[2]} ${f[3]}`).replace(/^(..) ?-?(\d+)$/, '$1 $2') });
  const w = whenIn(t, now); if (w && w.at > now) out.push({ kind: 'date', text: w.text, at: w.at });
  const p = t.match(PHONE); if (p) out.push({ kind: 'phone', text: p[0].trim(), number: '+91' + p[1].replace(/\D/g, '') });
  const line = t.split(/\n{2,}/).map(x => x.replace(/\n/g, ', ').trim()).find(x => PIN.test(x.replace(PHONE, '')) && (PLACE.test(x) || (x.match(/,/g) ?? []).length >= 2)); if (line) out.push({ kind: 'address', text: line.slice(0, 200) });
  const a = t.match(AMOUNT), n = a ? Number((a[1] ?? a[2]).replace(/,/g, '')) : 0; if (a && n > 0 && n < 1e8) out.push({ kind: 'amount', text: `₹${num(n, 3)}`, amount: n });
  return out;
}

export type Person = { id: string; name: string };
/** "Power bank, for Arjun, by Friday". The words that are no person and no day stay the thing to do. `asks`: a name that nobody here has, or that two have. */
export function listLine(line: string, people: Person[], me: string, now: number): { title: string; who: string | null; dueAt: number | null; asks: string | null } {
  let t = line.trim(), who: string | null = null, asks: string | null = null, dueAt: number | null = null; const m = t.match(/(?:^|[,\s])(?:for|to) ([\p{L}\p{M}.]+(?: [\p{L}\p{M}.]+)?)(?=\s*(?:,|$| by | on | before | today| tomorrow))/iu);
  if (m) { const q = m[1].toLowerCase(), one = q.split(' ')[0]; const hit = (x: string) => /^(me|myself)$/.test(q) ? people.filter(p => p.id === me) : people.filter(p => p.name.toLowerCase() === x || p.name.toLowerCase().split(' ')[0] === x); const found = hit(q).length ? hit(q) : hit(one);
    if (found.length === 1) who = found[0].id; else if (/^\p{Lu}/u.test(m[1]) || found.length > 1) asks = m[1]; if (who) t = t.replace(m[0], ' '); }
  const w = whenIn(t, now); if (w && w.at > now) { dueAt = w.at; for (const k of [DAY, TIME]) t = t.replace(new RegExp(`(?:\\b(?:by|on|before) )?${k.source}`, 'i'), ' '); }
  return { title: t.replace(/\s+([,.])/g, '$1').replace(/[,\s]*,[,\s]*/g, ', ').replace(/\b(?:by|on|before)\s*$/i, '').replace(/^[,\s]+|[,\s]+$/g, '').slice(0, 120), who, dueAt, asks };
}
