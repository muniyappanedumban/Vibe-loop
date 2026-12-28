/* Learn Route of the admin panel (owner 23 Dec): how to get to any page. Plain data and functions only.
   Page names, places and one-line help come from the menu itself (PAGES, adminSections, HELP), so a new page appears here by itself.
   Not the Learn Route of the app (courses and places to learn): that is the page `learnroute`. */
import { findWords, matches } from './adminFind';

export type WfPage = { key: string; name: string; help: string; section: string; sub: string; needs: string | null };   // needs: the permission this person is missing, or null
export type Task = { id: string; title: string; why: string; words: string; daily?: boolean; steps: readonly (readonly [page: string, does: string])[] };

/** Words people type for a page when they do not know its name. Only where the name and the help line miss them. */
export const WORDS: Record<string, string> = {
  users: 'ban block suspend member profile account find person', otp: 'login cannot sign in not coming received code sms password', kyc: 'bank pan verify creator documents',
  payouts: 'withdraw withdrawal cashout pay creator money', refunds: 'refund money back return cancel payment', txmon: 'transaction order failed payment razorpay paid',
  recon: 'reconcile settlement mismatch', burnrate: 'burn rate runway months left loss spend bank balance', myupi: 'own upi id qr code vpa gpay phonepe paytm bhim utr set my company payment', paymethods: 'razorpay gateway', plugs: 'razorpay msg91 api key provider gateway integration', taxdesk: 'gst invoice tax bill',
  moderation: 'reported post complaint abuse remove delete', childsafety: 'csam minor child', copyright: 'dmca takedown stolen', appeals: 'unban wrong ban',
  flags: 'kill switch stop maintenance down', switches: 'flicks stories feature toggle enable disable turn on off', roles: 'staff access permission employee admin',
  push: 'notification alert', announcements: 'banner message everyone', audit: 'who changed log activity', health: 'server slow down uptime', incidents: 'outage',
  hooddesk: 'local group community', creatordeals: 'brand brief sponsored agency deal', studioadmin: 'avatar 3d people workshop movement blender', modelsengines: 'model engine whisper ffmpeg ollama file present free licence',
  learnroute: 'course class institute tuition learn listings categories', coupons: 'discount offer promo code', adsdesk: 'advertisement review approve ad',
  workdesk: 'job organisation company profile', supportdesk: 'ticket help complaint customer', rjiai: 'assistant voice hello raji ai', placelaunch: 'open new city state',
  languages: 'tamil hindi language', i18n: 'translate translation tamil hindi', privacy: 'delete my data export request dpdp', plans: 'premium subscription price',
};

export const POPULAR = ['users', 'moderation', 'payouts', 'refunds', 'switches', 'push', 'roles', 'audit'] as const;

/** Jobs that take more than one page, in the order to do them. */
export const TASKS: readonly Task[] = [
  { id: 'daily', title: 'Morning round', why: 'What to check every day. People waiting come first, money last.', words: 'daily checklist every day routine start of day today', daily: true, steps: [
    ['dashboard', 'Look for anything marked red.'], ['childsafety', 'Handle open safety cases before anything else.'], ['moderation', 'Clear the reports waiting for review.'],
    ['supportdesk', 'Answer the oldest tickets first.'], ['approvals', 'Decide the changes waiting for a second person.'], ['payouts', 'Decide the payout requests.'], ['health', 'Check that every service is up.']] },
  { id: 'closing', title: 'End of day money check', why: 'Check that every payment landed before you close the day.', words: 'evening closing daily money reconcile books', daily: true, steps: [
    ['txmon', 'Look for payments that failed or are stuck.'], ['recon', 'Match our records with the payment provider.'], ['finance', 'Read the day’s totals.'], ['dailychecks', 'Close the day’s books.']] },
  { id: 'signin', title: 'Help someone who cannot sign in', why: 'Find out whether it is the code, the account or the message provider.', words: 'login otp code not received locked', steps: [
    ['otp', 'See whether a code was asked for and what happened to it.'], ['users', 'Check that the account is not restricted.'], ['supportdesk', 'Tell the person what you found.']] },
  { id: 'report', title: 'Act on a reported post or person', why: 'Decide the report, then the account, and keep the record.', words: 'ban block abuse complaint remove suspend', steps: [
    ['moderation', 'Open the report and decide it with a reason.'], ['users', 'Restrict the account if the report calls for it.'], ['appeals', 'Look here if the person says it was wrong.'], ['audit', 'Check that your decision is in the history.']] },
  { id: 'refund', title: 'Refund a payment', why: 'Check what was paid before you send money back.', words: 'money back return cancel', steps: [
    ['txmon', 'Find the payment and check that it was really paid.'], ['refunds', 'Approve or refuse the request.'], ['audit', 'Check that the refund is in the history.']] },
  { id: 'payout', title: 'Pay a creator', why: 'Identity first, then the income, then the payment.', words: 'creator money withdraw cashout', steps: [
    ['kyc', 'Check that the payout identity is approved.'], ['creatorincome', 'Check what the creator earned.'], ['payouts', 'Approve or reject the request.'], ['cashflow', 'See the money leave.']] },
  { id: 'feature', title: 'Turn a feature on or off', why: 'Change it, then look at the app as a person would see it.', words: 'switch toggle enable disable launch', steps: [
    ['switches', 'Search for the feature and change its switch.'], ['preview', 'See the result as a person in one place or tier.'], ['audit', 'Check that the change was saved.']] },
  { id: 'emergency', title: 'Something is broken for everyone', why: 'Stop the harm, then tell people.', words: 'outage down crash urgent emergency stop', steps: [
    ['health', 'See which service is failing.'], ['flags', 'Stop only the part that is causing harm.'], ['incidents', 'Open an incident and note what you did.'], ['statusnotices', 'Tell people on the status page.']] },
  { id: 'staff', title: 'Give a new staff member access', why: 'Give the smallest role that lets them do the job.', words: 'employee admin permission add team', steps: [
    ['roles', 'Choose the role and give it to the person.'], ['staffaccess', 'Limit what they can open, if needed.'], ['audit', 'Check that the change is in the history.']] },
  { id: 'message', title: 'Send a message to people', why: 'Check the calendar first, so people do not get two messages at once.', words: 'notification announcement broadcast push', steps: [
    ['commscal', 'See what is already planned.'], ['announcements', 'Write the message shown inside the app.'], ['push', 'Check the notification limits and quiet hours.']] },
  { id: 'listing', title: 'Publish a course or a place to learn', why: 'People see a listing only after it is checked and published.', words: 'learn route listing category institute course', steps: [
    ['learnroute', 'Add the category and the listing, check it and publish it.'], ['switches', 'Search “learnRoute” and check that it is on for the app and the website.'], ['preview', 'See it as a person would.']] },
  { id: 'copyright', title: 'Answer a copyright complaint', why: 'Check who owns the work before you take anything down.', words: 'dmca takedown stolen music video', steps: [
    ['copyright', 'Open the complaint.'], ['rights', 'Check who holds the rights.'], ['audit', 'Check that the decision is in the history.']] },
];

export type Hit = { kind: 'task'; task: Task } | { kind: 'page'; page: WfPage };

/** Best answers first: a page called what was typed, then tasks, then pages that only mention it. Falls back to any one word. */
export function find(q: string, pages: readonly WfPage[], limit = 8): Hit[] {
  const t = q.trim().toLowerCase(); if (!t) return [];
  const typed = findWords(t).map(w => w[0]);
  const pageScore = (p: WfPage): number => {
    const n = p.name.toLowerCase();
    if (n === t) return 100;
    if (n.startsWith(t)) return 90;
    if (typed.length && typed.every(w => n.includes(w))) return 80;
    if (typed.length && typed.every(w => `${n} ${WORDS[p.key] ?? ''}`.includes(w))) return 70;
    if (matches(t, p.name, WORDS[p.key])) return 55;
    if (matches(t, p.name, WORDS[p.key], p.help, p.sub, p.section, p.key)) return 30;
    return typed.some(w => w.length > 2 && matches(w, p.name, WORDS[p.key])) ? 10 : 0;
  };
  const taskScore = (k: Task): number => k.title.toLowerCase().includes(t) ? 85 : matches(t, k.title, k.words) ? 65 : 0;
  const all: { s: number; h: Hit }[] = [
    ...pages.map(page => ({ s: pageScore(page), h: { kind: 'page', page } as Hit })),
    ...TASKS.map(task => ({ s: taskScore(task), h: { kind: 'task', task } as Hit })),
  ].filter(x => x.s > 0);
  const best = Math.max(0, ...all.map(x => x.s));
  return all.filter(x => x.s >= (best >= 70 ? 55 : best >= 30 ? 30 : 0)).sort((a, b) => b.s - a.s).slice(0, limit).map(x => x.h);
}

export type View = 'route' | 'pages' | 'tasks' | 'basics';
export type Place = { view: View; page: string | null; task: string | null; step: number };
/** #/wayfinder/<page> · #/wayfinder?task=<id>&step=<n> · #/wayfinder?view=pages|tasks|basics : every state can be sent to a colleague. */
export function readPlace(hash: string): Place {
  const [path, query = ''] = hash.replace(/^#\/?/, '').split('?'); const q = new URLSearchParams(query);
  const task = TASKS.find(t => t.id === q.get('task')); const v = q.get('view'); const n = Number(q.get('step') ?? 1);
  if (task) { const step = Math.min(Math.max(Number.isInteger(n) ? n : 1, 1), task.steps.length); return { view: 'route', page: task.steps[step - 1][0], task: task.id, step }; }
  return { view: v === 'pages' || v === 'tasks' || v === 'basics' ? v : 'route', page: path.split('/')[1] || null, task: null, step: 1 };
}
export const pageLink = (key: string) => `#/wayfinder/${key}`;
export const taskLink = (id: string, step = 1) => `#/wayfinder?task=${id}${step > 1 ? `&step=${step}` : ''}`;

/** The directions as text, to paste into a chat. */
export const asText = (p: WfPage, address: string): string => [`How to open ${p.name}`, `1. In the menu, open "${p.section}".`, ...(p.sub ? [`2. Below it, open "${p.sub}".`] : []), `${p.sub ? 3 : 2}. Press "${p.name}".`, address].join('\n');

/** Ticks of a daily task: this browser only, and gone the next day. */
type Store = { getItem(k: string): string | null; setItem(k: string, v: string): void };
const day = (d = new Date()) => `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
export function readTicks(s: Store, id: string, now = new Date()): string[] {
  try { const v = JSON.parse(s.getItem('lv.admin.ticks.' + id) ?? '{}'); return v.day === day(now) && Array.isArray(v.done) ? v.done.filter((x: unknown) => typeof x === 'string') : []; } catch { return []; }
}
export function saveTicks(s: Store, id: string, done: string[], now = new Date()): void { try { s.setItem('lv.admin.ticks.' + id, JSON.stringify({ day: day(now), done })); } catch { /* private mode */ } }

/** Asks the real menu to open the section of a page and light its row (SideNav listens). */
export const SHOW_IN_MENU = 'lv-show-in-menu';
