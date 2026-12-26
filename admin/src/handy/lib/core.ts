// The rules behind the answers that work by themselves. The same rule stands behind the answer a person can try in the book and behind the help inside a page
// (mobile/src/handy/live), so the two can never say different things. Words and numbers in, words and numbers out: nothing is read, kept or sent here.
import { avg, CN, clamp, r0, sim, sum, tally, words, type Pair } from './base';

// ---------------------------------------------------------------- Glow
/** Words that stop being true after a day or two. */
export const goesOld = (x: string) => /\b(today|tonight|tomorrow|now|alert|breaking|last date)\b/i.test(x);
/** 0 to 100: how hot one comment sounds. Capitals, exclamation marks and a few hard words. */
export const heatOf = (x: string) => { const L = x.replace(/[^A-Za-z]/g, ''), cap = L.length > 3 ? (L.match(/[A-Z]/g) || []).length / L.length : 0; return clamp((cap > 0.4 ? 35 : 0) + (x.match(/!/g) || []).length * 12 + (/\b(wrong|rude|stupid|stop|liar|hate|shame)/i.test(x) ? 40 : 0), 0, 100); };
export const heat = (a: string[]) => r0(avg(a.map(heatOf)));
export const HOT = 45;
export const WARM = 20;
const SMALL = new Set('the this that can could what please is are was you your how who which when where why does did will would there any and for from have has with about some one get'.split(' '));
const SAME: Record<string, string> = { cost: 'price', rate: 'price', rates: 'price', prices: 'price', evlo: 'price', evvalavu: 'price', kitna: 'price', kitne: 'price', daam: 'price', purchase: 'buy', order: 'buy', available: 'buy', bought: 'buy', vanga: 'buy' };
export const isAsk = (x: string) => /\?|^\s*(who|which|what|where|when|how|why|can|could|is|are|do|does|enga|eppo|yaar|kahan|kab|kaun|kaise)\b|\b(price|cost|rate|evlo|evvalavu|kitna|kitne|daam)\b/i.test(x);
/** Questions that ask the same thing stand together (their places in the list); everything else stays alone. The biggest group comes first. */
export const sameAsk = (a: string[]): { x: string; at: number[] }[] => {
  const g: { x: string; at: number[]; w: Set<string> | null }[] = [];
  a.forEach((x, i) => {
    const w = isAsk(x) ? new Set(words(x).map(y => SAME[y] ?? y).filter(y => y.length > 2 && !SMALL.has(y))) : null;
    const h = w && g.find(y => y.w && ([...w].some(z => y.w!.has(z)) || sim(x, y.x) > 0.75)); if (h) { h.at.push(i); w!.forEach(z => h.w!.add(z)); } else g.push({ x, at: [i], w });
  });
  return g.sort((p, q) => q.at.length - p.at.length).map(({ x, at }) => ({ x, at }));
};
export const isQuestion = (x: string) => /\?|^\s*(who|which|what|where|when|how|why)\b/i.test(x);
export const thankful = (x: string) => /\b(thank|worked|solved|got it|perfect|nandri|dhanyavaad|shukriya)/i.test(x.replace(/\b(not|never|no|nothing|\w+n['’]t)( \w+)? (thank|work|solv|perfect|got it)\w*/gi, ''));
/** Minutes a hot post written late at night should wait; 0 = it goes out now. */
export const nightHeat = (x: string) => (x.match(/!/g) || []).length * 8 + (/\b[A-Z]{3,}\b/.test(x) ? 25 : 0) + (/\b(done|hate|never again|useless|sick of)\b/i.test(x) ? 25 : 0);
export const nightWait = (x: string, hour: number) => { const w = clamp(r0(nightHeat(x) * (hour >= 23 || hour < 5 ? 0.3 : hour >= 21 ? 0.1 : 0)), 0, 30); return w >= 5 ? w : 0; };
/** Swiping faster than watching: above 60 it is only skimming. */
export const restless = (swipes: number, seconds: number) => swipes * Math.max(0, 6 - seconds);

// ---------------------------------------------------------------- Hush: one chat
const UNCLEAR: [string, string][] = [['tomorrow', 'write the date'], ['there', 'name the place'], ['evening', 'give a time'], ['morning', 'give a time'], ['soon', 'say when'], ['later', 'say when'], ['that one', 'say which'], ['he said', 'say who'], ['usual', 'say what']];
export const unclear = (x: string) => UNCLEAR.filter(y => new RegExp('\\b' + y[0] + '\\b', 'i').test(x));
/** A plan with something left open: "come there tomorrow". A sentence that is no plan is left alone. */
export const openPlan = (x: string) => { const q = unclear(x); return q.length && /\b(meet|come|coming|call|bring|pick|reach|start|see you|let['’]?s|let us|join|go|visit|send)\b/i.test(x) && !/\d\s*(am|pm)\b|\b\d{1,2}[:.]\d{2}\b/i.test(x) ? q : []; };
export const isSorry = (x: string) => /\b(sorry|apolog\w*|forgive me)\b/i.test(x);
/** [what a real apology has, is it there]. */
export const apology = (x: string): [string, boolean][] => [['Says sorry', /sorry|apolog|forgive/i.test(x)], ['Names what happened', /\b(i|we)\b.{2,}(forgot|broke|missed|said|shouted|lost|hurt|late|did)/i.test(x)], ['Offers to put it right', /let me|i will|i['’]ll|make it up|can i/i.test(x)], ['Has no "but"', !/\bbut\b|\bif you\b/i.test(x)]];
export type Bit = { what: string; when: string; sec: number };      // sec 0: better not sent at all
const BITS: [RegExp, Bit][] = [
  [/\b(code|otp|passcode|lock)\b\D{0,16}\d{3,8}\b|\b\d{3,8}\b\D{0,12}\b(code|otp|passcode)\b/i, { what: 'a code', when: 'after 1 hour', sec: 3600 }],
  [/\b[\w.-]{2,}@[a-z][\w.]*/i, { what: 'a payment or mail address', when: 'after 1 day', sec: 86400 }],
  [/\b(?!(?:91|0)[6-9]\d{9}\b)\d{11,18}\b|\b(account|a\/c|acc)\b\D{0,16}\d{9,18}\b/i, { what: 'an account number', when: 'after 1 hour', sec: 3600 }],
  [/\bpassword\b|\b(atm|upi|card|my) pin\b/i, { what: 'a password', when: 'do not send it at all', sec: 0 }],
  [/\b(flat|door|house) no|\bstreet\b|\bpin ?code\b/i, { what: 'an address', when: 'after 7 days', sec: 604800 }],
];
export const privateBits = (x: string): Bit[] => BITS.filter(y => y[0].test(x)).map(y => y[1]);
/** Minutes of the day: is somebody who sleeps from z to w asleep now? */
export const asleep = (now: number, w: number, z: number) => (z > w ? now >= z || now < w : now >= z && now < w);
export const openerFor = (days: number, about: string) => { const g = days > 365 ? 'It has been far too long.' : days > 60 ? 'I was thinking of you today.' : 'Hi again!'; return [`${g} How is ${about || 'everything'}?`, `Saw something that reminded me of ${about || 'you'}.`, 'No need to answer quickly, just saying hello.']; };
/** The hours at which somebody answers, most usual first: [hour, how often]. */
export const usualHours = (h: number[]): [number, number][] => tally(h.map(x => String(clamp(r0(x), 0, 23)))).map((x): [number, number] => [+x[0], x[1]]).sort((a, b) => b[1] - a[1] || a[0] - b[0]);
/** Who begins after a long quiet: [I, they]. The first message of all counts as a beginning. */
export const begins = (m: { at: number; me: boolean }[], quietHours = 8): [number, number] => { let a = 0, b = 0; m.forEach((x, i) => { if (!i || x.at - m[i - 1].at > quietHours * 3_600_000) { if (x.me) a++; else b++; } }); return [a, b]; };

// ---------------------------------------------------------------- Hush: calls
/** How good the line sounds, 1 to 4.5 (the usual sum for telephone lines), from delay and shaking in ms and lost packets in %. */
export const lineScore = (delay: number, jitter: number, loss: number) => { const x = delay / 2 + jitter * 2 + 10, R = clamp((x < 160 ? 93.2 - x / 40 : 93.2 - (x - 120) / 10) - 2.5 * loss, 0, 100); return clamp(1 + 0.035 * R + 7e-6 * R * (R - 60) * (100 - R), 1, 4.5); };
/** 0 nothing, 1 a smaller picture, 2 voice only. */
export const lineStep = (m: number) => (m < 2.6 ? 2 : m < 3.6 ? 1 : 0);
export const stillThere = (quietSeconds: number, muted: number, people: number, after = 180) => muted >= people && quietSeconds >= after;
export const goodbyeAt = (a: number, b: number) => Math.max(1, Math.min(a, b) - 2);
/** Seconds spoken as shares, and who said least when the talk was far from even. */
export const talkShare = (q: Pair[]) => { const s = q.map((x): Pair => [x[0], Math.max(0, x[1])]), all = sum(s.map(x => x[1])), list = s.map((x): Pair => [x[0], x[1] / (all || 1)]), low = [...list].sort((a, b) => a[1] - b[1])[0]; return { list, all, least: low && list.length > 1 && low[1] < 0.5 / list.length ? low[0] : null }; };

// ---------------------------------------------------------------- Hush: groups
export const agreed = (a: string[], people: number) => { const against = (x: string) => /\b(no|can['’]t|cannot|don['’]t|not)\b/i.test(x.replace(/\bno (problem|issue|worries|doubt)s?\b|\bwhy not\b/gi, 'yes')), no = a.filter(against).length, yes = a.filter(x => !against(x) && /\b(yes|ok|okay|fine|sure|done|agreed|seri|haan|no (problem|issue|worries|doubt)s?|why not)\b/i.test(x)).length; return { yes, no, share: people ? yes / people : 0 }; };
type Line = { id: string; from: string; text: string; at: number; note?: boolean };      // note: a line of the app itself ("Nila joined")
/** The newest thing somebody proposed to a group, and what the others say to it: each person's newest answer counts once. null: nothing is proposed, or it was written down already. */
export const proposal = (m: Line[], people: number): { id: string; x: string; yes: number; no: number; decided: boolean } | null => {
  const at = m.reduce((k, x, i) => (!x.note && /\?\s*$/.test(x.text) && /\b(shall|should|let['’]?s|let us|can we|we (go|meet|take|do|buy|book)|how about|ok|okay|fine|then|agree|podalama|polama|chalo|karein)\b/i.test(x.text) ? i : k), -1); if (at < 0) return null;
  const by: Record<string, string> = {}; for (const x of m.slice(at + 1)) { if (x.note) continue; if (/^\s*decided\b/i.test(x.text)) return null; if (x.from !== m[at].from) by[x.from] = x.text; }
  const { yes, no } = agreed(Object.values(by), people); return { id: m[at].id, x: m[at].text, yes, no, decided: yes >= 2 && (yes + 1) / Math.max(2, people) > 0.5 && yes > no * 2 };
};
/** Somebody new wrote for the first time and nobody answered for so many minutes. */
export const newcomer = (m: Line[], nameOf: (id: string) => string | undefined, now: number, minutes: number): { id: string; from: string; name: string } | null => {
  for (let i = m.length - 1; i >= 0; i--) {
    const x = m[i]; if (now - x.at > 2 * 86_400_000) return null; if (x.note || x.from === 'me') { if (x.from === 'me' && !x.note) return null; continue; }
    const name = nameOf(x.from), first = name && !m.slice(0, i).some(y => !y.note && y.from === x.from), joined = !!first && m.slice(0, i).some(y => y.note && y.text.includes(name!.split(' ')[0]) && /\b(joined|added)\b/.test(y.text)); if (!joined) return null;
    return now - x.at > minutes * 60_000 && !m.slice(i + 1).some(y => !y.note && y.from !== x.from) ? { id: x.id, from: x.from, name: name! } : null;
  } return null;
};
/** Messages a day at the speed of the last ones. */
export const perDay = (at: number[]) => (at.length < 20 ? 0 : ((at.length - 1) * 86_400_000) / Math.max(3_600_000, Math.max(...at) - Math.min(...at)));
/** [name, jobs] with one person far above a fair share: their name and share, and who could go next. */
export const carries = (q: Pair[]) => { const s = q.map((x): Pair => [x[0], Math.max(0, x[1])]).sort((a, b) => b[1] - a[1]), T = sum(s.map(x => x[1])) || 1, k = s.length ? s[0][1] / T : 0; return { list: s, all: T, one: s.length > 1 && k > 1.6 / s.length ? s[0][0] : null, share: k, next: s.length > 1 ? s[s.length - 1][0] : null }; };
export const offTopic = (about: string[], a: string[]) => { const k = new Set(about), on = a.filter(x => words(x).some(w => k.has(w))).length; return { on, off: a.length - on }; };
export const roomsFor = (perDay: number) => clamp(Math.ceil(perDay / 150), 1, 12);
export const readShare = (perDay: number) => clamp(120 / Math.max(1, perDay), 0.03, 1);
/** Minutes to wait before a message that already reached so many groups may be passed on again; 0 = no brake. */
export const rumourWait = (groups: number, minutes: number) => { const r = (groups / Math.max(1, minutes)) * 60; return r > 40 ? clamp(r0(r / 4), 1, 60) : 0; };

// ---------------------------------------------------------------- RAJI
/** A mixed-up question taken apart; one question stays as it is. */
const ASKS = 'do|does|did|can|could|is|are|was|what|when|where|how|will|why|who|which|should|remind|tell|show|find|give|book|order|call|write|send|make|check|translate|please', JOINT = new RegExp(`(\\?)|\\b(?:and also|and|also)\\b(?=\\s+(?:${ASKS})\\b)`, 'i'), BEGINS = new RegExp(`^(?:${ASKS})\\b`, 'i');
/** Only what is asked is a part of its own; a sentence in between ("My shop opens at six.") stays with the question after it, or with the last one. */
export const splitAsk = (x: string): string[] => { const p = x.split(JOINT), out: string[] = []; let held = '';
  for (let i = 0; i < p.length; i += 2) { const y = (p[i] ?? '').trim().replace(/^[,.;]+|[,;]+$/g, '').trim(); if (y.length < 3) continue; if (p[i + 1] === '?' || BEGINS.test(y.split(/[.!]\s+/).pop()!)) { out.push(held ? `${held} ${y}` : y); held = ''; } else held = held ? `${held} ${y}` : y; }
  if (held) { if (out.length) out[out.length - 1] += `. ${held}`; else out.push(held); } return out; };
/** 0 to 1 from how many sources there are, how many agree and how old the newest is. */
export const sureness = (sources: number, agree: number, days: number) => (sources ? ((Math.min(agree, sources) + 0.5) / (sources + 1)) * Math.exp(-days / 700) * (1 - 0.5 ** (sources + 0.3)) : 0);
export const sureWord = (sources: number, p: number) => (!sources ? 'I do not know' : p > 0.6 ? 'Quite sure' : p > 0.35 ? 'Not very sure' : 'Only a guess');
/** What is left of something remembered: 1 = fresh. Each use makes it last longer. Under 0.2 RAJI asks whether to forget it. */
export const strength = (days: number, used: number) => Math.exp(-days / (60 * (1 + used)));
/** Yes in a row, newest last; one no starts again. */
export const yesInRow = (a: string[]) => a.reduce((s, x) => (/^n/i.test(x) ? 0 : s + 1), 0);
export const TRUST = 5;
/** The sources of one answer as numbers. LoopVib's own help and shop pages are the thing itself, so each of them counts twice. */
export const sureOf = (s: { kind: string; at: number | null }[], agree: boolean, now: number) => { const n = s.length + s.filter(x => x.kind !== 'site').length, at = Math.max(0, ...s.map(x => x.at ?? 0)), days = at ? Math.max(0, Math.floor((now - at) / 86_400_000)) : null, p = sureness(n, agree ? n : Math.floor(n / 2), days ?? 400); return { p, step: p > 0.6 ? 2 : p > 0.35 ? 1 : 0, days }; };
export type Sum = { said: string; right: number; ok: boolean };
const AMOUNT = '(?:₹\\s?)?\\d[\\d,]*(?:\\.\\d+)?', SUM = new RegExp(`(${AMOUNT}(?:\\s*[+\\-−–×x*÷/]\\s*${AMOUNT})+)\\s*=\\s*(${AMOUNT})(\\s?%)?`, 'g'), PART = new RegExp(`(\\d+(?:\\.\\d+)?)\\s?%\\s+of\\s+(${AMOUNT})\\s*(?:=|is)\\s*(${AMOUNT})(\\s?%)?`, 'gi');
const amount = (x: string) => Number(x.replace(/[₹,\s]/g, ''));
/** × and ÷ first, then + and −. */
const workOut = (x: string) => { const n = x.split(/[+\-−–×x*÷/]/).map(amount), op = x.match(/[+\-−–×x*÷/]/g) ?? []; const all = [n[0]]; op.forEach((o, i) => { const y = n[i + 1]; if (/[×x*]/.test(o)) all.push(all.pop()! * y); else if (/[÷/]/.test(o)) all.push(all.pop()! / y); else all.push(o === '+' ? y : -y); }); return sum(all); };
/** Every sum written in a text ("7 × 1,499 = 10,493", "18% of 1,499 is 269.82"), worked out a second time. What cannot be read for sure (dates, "5 lakh", a longer chain) is left alone. */
export const sumsIn = (x: string): Sum[] => { const out: Sum[] = []; const add = (m: RegExpMatchArray, right: number, at: string, pc?: string) => {
  const before = x[(m.index ?? 0) - 1] ?? '', after = x.slice((m.index ?? 0) + m[0].length); if (/[\d.,%\p{L}/]/u.test(before) || /^\s*(?:[+\-−–×x*÷/]\s*[\d₹]|lakh|lac|crore|k\b|thousand|million|billion|%)/i.test(after) || /^\d/.test(after) || !Number.isFinite(right)) return;
  const r = pc ? right * 100 : right, near = 0.5 * 10 ** -(at.split('.')[1]?.length ?? 0) + 1e-6; out.push({ said: m[0].replace(/\s+/g, ' ').trim(), right: Math.round(r * 100) / 100, ok: Math.abs(r - amount(at)) <= near }); };
  for (const m of x.matchAll(SUM)) add(m, workOut(m[1]), m[2], m[3]); for (const m of x.matchAll(PART)) add(m, (Number(m[1]) / 100) * amount(m[2]), m[3], m[4]); return out; };
/** What goes along when a person of the team takes over. Empty lines are left out. */
export const handNote = (problem: string, tried: string, wanted: string) => [['Problem', problem], ['Already tried', tried], ['Wanted', wanted]].filter(y => y[1].trim()).map(y => `${y[0]}: ${y[1].trim()}`).join('\n');
/** RAJI's notices from 0 to 10: may one come through while the person is busy? Safety always, a reminder at its time too. */
const PRESSING: Record<string, number> = { RjiShield: 10, FamilyAlert: 10, RjiTasks: 8, RjiInbox: 5, RjiRules: 5, RjiAds: 4, RjiAi: 2 };
export const mayWait = (route: string, doing: string) => (PRESSING[route] ?? 9) < urgencyFor(doing);
const NEED: Record<string, number> = { Free: 1, 'On a call': 8, Driving: 7, Asleep: 9, 'In a meeting': 8 };
export const urgencyFor = (doing: string) => NEED[doing] ?? 5;
const FREE = 'off|free|holiday|closed|trip|party|picnic|lunch|movie|outing';
const AGAINST: [string, string][] = [['vegetarian', 'chicken|mutton|fish|eggs?\\b|meat\\b|prawn|beef'], ['allergic to nuts', 'almond|cashew|badam|peanut|nuts?\\b'], ['works on sunday', `(?:${FREE})\\b.*\\bsunday|sunday\\b.*\\b(?:${FREE})\\b`], ['does not drink', 'beer|wine|whisky']];
export const clashes = (kept: string, said: string) => AGAINST.some(p => kept.toLowerCase().includes(p[0]) && !new RegExp('(non|not|never|no longer|isn.t)\\W*(a |an |always )?' + p[0], 'i').test(kept) && new RegExp('\\b(' + p[1] + ')', 'i').test(said));

// ---------------------------------------------------------------- the day, the family
export const breaksFor = (minutes: number) => Math.floor(minutes / 20);
/** The size a button needs so that nine of ten taps land on it, in steps of 4 points, never smaller than now and never above 96. */
export const sizeFor = (missed: number[], now: number) => { const q = missed.map(Math.abs).sort((a, b) => a - b), p = q.length ? q[Math.min(q.length - 1, Math.floor(q.length * 0.9))] : 0; return clamp(Math.ceil((p * 2 + 12) / 4) * 4, now, 96); };

// ---------------------------------------------------------------- the Shop, delivery, games
/** What people with this thing also took: [thing, share of them]. Only what goes together more than by chance. */
export const alsoTook = (baskets: string[][], thing: string): Pair[] => { const B = baskets.map(x => new Set(x)), has = B.filter(b => b.has(thing)), all = tally(B.flatMap(b => [...b])), N = B.length || 1; return has.length ? all.filter(x => x[0] !== thing).map(x => { const k = has.filter(b => b.has(x[0])).length / has.length; return [x[0], k, k / (x[1] / N)] as [string, number, number]; }).filter(x => x[2] > 1.05 && x[1] >= 0.3).sort((a, b) => b[1] - a[1]).map((x): Pair => [x[0], x[1]]) : []; };
/** What this person takes in most orders that have something of today's cart in them, and what is not in it now. It needs three such orders to know a habit. */
export const forgotten = (baskets: string[][], cart: string[]): string | null => { const B = baskets.map(x => new Set(x)).filter(b => cart.some(c => b.has(c))); return B.length < 3 ? null : tally(B.flatMap(b => [...b])).filter(x => !cart.includes(x[0]) && x[1] / B.length >= 0.6).sort((a, b) => b[1] - a[1])[0]?.[0] ?? null; };
/** Above 0.2 it runs small, under -0.2 it runs large. */
/** Words about time ("a long time", "short wait") and "not tight" say nothing about the size. */
const NO_SIZE = /\b(as|so|for|before|how) long\b(?! sleeve)|\b(long|short)[- ](time|while|wait|delivery|term|lasting)\b|\b(not|never|nothing|isn['’]t|wasn['’]t)( too| very| at all)? (tight|small|short|loose|large|long|big)\b/gi;
export const runs = (reviews: string[]) => { const q = reviews.map(x => x.replace(NO_SIZE, '')), small = q.filter(x => /\b(tight|small|one bigger|size up|short)\b/i.test(x)).length, large = q.filter(x => /\b(loose|large|too big|one smaller|size down|long)\b/i.test(x)).length; return { small, large, by: reviews.length ? (small - large) / reviews.length : 0 }; };
/** Kilograms in the name of a thing: "Rice 5 kg", "Oil 1 L", "Tea 250 g", "Soap 4 x 100 g". 0 = the name says nothing. */
export const kgIn = (name: string) => { const m = /(?:(\d+)\s*[x×]\s*)?(\d+(?:\.\d+)?)\s*(kg|kilo|kgs|g|gm|gms|gram|grams|l|ltr|litre|litres|liter|ml)\b/i.exec(name); if (!m) return 0; const u = m[3].toLowerCase(), v = +m[2] * (m[1] ? +m[1] : 1); return clamp(/^(g|gm|gms|gram|grams|ml)$/.test(u) ? v / 1000 : v, 0, 500); };
export const canCarry = (km: number, how: string) => ({ 'On foot': Math.max(3, 10 - km * 3), Scooter: 25, Car: 200 } as Record<string, number>)[how] || 10;
const PARTS: [string, RegExp][] = [['House or door number', /\b(no\.?|door|house|flat|plot)\s*\d|^\s*(?!\d+(?:st|nd|rd|th)\b)\d+[a-z]?(?:[\/-]\w+)*\s*[,\s]/i], ['Street', /\b(street|st\.?|road|rd\.?|nagar|lane|cross|main|salai|marg|gali)\b/i], ['Landmark', /\b(near|opposite|opp\.?|behind|next to|beside)\b/i], ['Town', new RegExp(CN.join('|'), 'i')], ['PIN code', /\b[1-9]\d{5}\b/]];
/** The last part of an address, without its PIN, is a town when it is a plain name: not every town of India is in our list. */
const lastIsTown = (x: string) => { const q = x.replace(/\b[1-9]\d{5}\b/g, '').split(/[,\n]/).map(y => y.replace(/[\s.\-–]+$/, '').trim()).filter(Boolean); return q.length > 1 && /^[\p{L}\p{M} ]{3,}$/u.test(q[q.length - 1]) && !PARTS[1][1].test(q[q.length - 1]) && !PARTS[2][1].test(q[q.length - 1]); };
/** [part of an address, is it there]. */
export const addressParts = (x: string): [string, boolean][] => PARTS.map(p => [p[0], p[1].test(x) || (p[0] === 'Town' && lastIsTown(x))]);
/** Games lost in a row, newest last. */
export const lostInRow = (won: boolean[]) => { let k = 0; for (let i = won.length - 1; i >= 0 && !won[i]; i--) k++; return k; };

// ---------------------------------------------------------------- what comes later in a film or a story
const PART_WORD = /(?:^|[\s(#])(?:part|episode|ep\.?|chapter|பாகம்|பகுதி|भाग|ಭಾಗ|భాగం|ഭാഗം|পর্ব|ભાગ)\s*#?(\d{1,3})(?!\d)/gi;
/** The highest part a text names: "Part 4" is 4, and 0 when it names none. */
export const partOf = (x: string) => Math.max(0, ...[...String(x).matchAll(PART_WORD)].map(m => Number(m[1])));
const MARK = /(?:^|[^\d:.])(?:(\d{1,2}):)?([0-5]?\d):([0-5]\d)(?![\d:])(?!\s*(?:am|pm|a\.m|p\.m|hrs))/gi;
/** The moments of a film a text names, in seconds. A time of the day ("5:30 pm") is none. */
export const marksIn = (x: string) => [...String(x).matchAll(MARK)].map(m => Number(m[1] ?? 0) * 3600 + Number(m[2]) * 60 + Number(m[3]));
/** Does it tell what comes later? at, len: the second reached and the length of the film (0: not known). part: the part this one is. Somebody who only asks for the next part tells nothing. */
export const tellsLater = (x: string, at: number, len: number, part: number) => (/\bspoilers?\b/i.test(x) && !/\b(no|without|any|hate)\s+spoilers?\b/i.test(x)) || (part > 0 && partOf(x) > part && !/\b(wait|waiting|when|want|upload|post|please|need|next)\b/i.test(x)) || (len > 0 && marksIn(x).some(s => s > at + 2 && s <= len));

// ---------------------------------------------------------------- safety, notices
export const pressure = (x: string) => (x.match(/\b(now|urgent(ly)?|hurry|last chance|do not tell|don['’]t tell|secret|immediately|blocked|police)\b/gi) || []).length;
export const hurryRisk = (paidBefore: boolean, signs: number, rupees: number) => clamp((paidBefore ? 0 : 30) + signs * 18 + (rupees > 10000 ? 15 : 0), 0, 100);
/** A kind of notice that is hardly ever opened. */
export const openShare = (sent: number, opened: number) => (Math.max(0, opened) + 1) / (Math.max(0, sent, opened) + 2);

/** The kind of notice that came at least eight times in a month and is hardly ever opened, or null. One that came today may still be opened, so it does not count yet. */
export const ignored = (came: { kind: string; at: number }[], opened: { k: string; at: number }[], now: number): string | null => {
  const old = came.filter(x => now - x.at > 86_400_000 && now - x.at < 30 * 86_400_000), q = tally(old.map(x => x.kind)).filter(x => x[1] >= 8 && openShare(x[1], opened.filter(o => o.k === x[0]).length) < 0.15); return q.length ? q.sort((a, b) => b[1] - a[1])[0][0] : null;
};

// ---------------------------------------------------------------- quick and smooth
/** The pages opened after this one, most usual first: [page, how often]. */
export const nextPages = (seen: string[], here: string): Pair[] => tally(seen.filter((_, i) => i > 0 && seen[i - 1] === here));
/** Seconds before try k (from 0). `by` is a number from 0 to 1, so phones do not all try at once. */
export const retryIn = (first: number, k: number, longest: number, by: number) => Math.min(longest, first * 2 ** k) * (0.5 + by / 2);
export const QUALITY: Pair[] = [['Full', 11], ['Good', 6], ['Small', 2.6], ['Sound only', 0.5]];      // MB a minute
export const dietFor = (mb: number, days: number, minutes: number) => QUALITY.find(x => x[1] * minutes <= mb / Math.max(1, days))?.[0] ?? 'No video';
export const phoneFit = (gb: number, year: number, battery: number) => clamp(r0(gb * 7 + (year - 2014) * 5 + (battery < 20 ? -20 : 0)), 0, 100);
export const EFFECTS: Pair[] = [['Moving pictures', 20], ['Soft shadows', 35], ['Glass look', 55], ['3D scenes', 75]];
/** 0 nothing, 1 a darker screen, 2 half the picture rate, 3 the camera stops. */
export const warmStep = (celsius: number, charging: boolean) => { const x = celsius + (charging ? 2 : 0); return x >= 47 ? 3 : x >= 42 ? 2 : x >= 38 ? 1 : 0; };
/** The part of a text that is different: where it starts, how many letters go away, and what comes in their place. */
export const changeOf = (a: string, b: string) => { let i = 0, j = 0; while (i < a.length && i < b.length && a[i] === b[i]) i++; while (j < a.length - i && j < b.length - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++; return { at: i, cut: a.length - i - j, put: b.slice(i, b.length - j) }; };
export const applyChange = (a: string, c: { at: number; cut: number; put: string }) => a.slice(0, c.at) + c.put + a.slice(c.at + c.cut);
/** The same by whole signs, so an emoji before the change counts as one, the way the server counts. was: how long the old text is. */
export const signChange = (a: string, b: string) => { const p = [...a], q = [...b]; let i = 0, j = 0; while (i < p.length && i < q.length && p[i] === q[i]) i++; while (j < p.length - i && j < q.length - i && p[p.length - 1 - j] === q[q.length - 1 - j]) j++; return { at: i, cut: p.length - i - j, put: q.slice(i, q.length - j).join(''), was: p.length }; };
const TALL: Record<string, number> = { Good: 720, Small: 480, 'Sound only': 240, 'No video': 240 };
/** The picture for this quality among the sizes a film has: the tallest that is not above it, else the smallest. null: no limit. */
export const rungFor = (quality: string, all: string[]): string | null => { const top = TALL[quality]; if (!top) return null; const q = all.map(x => [parseInt(x, 10), x] as const).filter(x => x[0] > 0).sort((a, b) => a[0] - b[0]); return (q.filter(x => x[0] <= top).pop() ?? q[0])?.[1] ?? null; };
/** Whole days left, today counted; 0 when the day is over. */
export const daysLeft = (until: number, now: number) => Math.max(0, Math.ceil((until - now) / 86_400_000));
export const smoothShare = (ms: number[]) => (ms.length ? 1 - ms.filter(x => x > 17).length / ms.length : 1);
/** Kilograms and the longest side in cm that a bike, an auto and a car take: for "Will it fit?" and the picture of it (fitsRide). */
export const FITS: Record<string, [number, number]> = { Bike: [20, 60], Auto: [80, 120], Car: [120, 150] };
