// UX 57: every number on an admin page says what it counts (the "?" beside its name). A new <Kpi> needs help= in place or its line in
// src/numberHelp.ts; this names the ones that have neither.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { NUMBER_HELP, numberHelp, pageOf } from '../src/numberHelp.ts';

const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
const files = ['App.tsx', ...readdirSync(new URL('../src/pages', import.meta.url)).filter(f => f.endsWith('.tsx')).map(f => `pages/${f}`)];
// Which page shows the numbers of a file (App.tsx: of a component in it).
const PAGE: Record<string, string> = {
  DashPeriods: 'dashboard', MoneyNowCard: 'dashboard', Dashboard: 'dashboard', Moderation: 'moderation', Revenue: 'revenue', Features: 'features', SmsStatus: 'otp', OtpPage: 'otp', IdentityPage: 'identity', ChatPage: 'chat',
  CashFlowPage: 'cashflow', RealtimePage: 'realtime', ReconPage: 'recon', AnalyticsPage: 'analytics', RenderPage: 'render', FinancePage: 'finance', PushPage: 'push', E2eePage: 'e2ee', SpeakUpPage: 'speakup',
  'pages/AdsDesk.tsx': 'adsdesk', 'pages/BiPage.tsx': 'bi', 'pages/CateringDesk.tsx': 'bookall', 'pages/ChatMoodDesk.tsx': 'chatmoods', 'pages/Figures.tsx': 'bi', 'pages/EarnBooks.tsx': 'earn', 'pages/FinanceLedger.tsx': 'finance', 'pages/FsiAnalytics.tsx': 'feedsearch', 'pages/JoiningFees.tsx': 'joinfees',
  'pages/MyDay.tsx': 'myday', 'pages/OpsCentre.tsx': 'pulse', 'pages/PeopleDesk.tsx': 'peopledesk', 'pages/ReachOverview.tsx': 'reach', 'pages/RjiAi.tsx': 'rjiai', 'pages/SafetyDesk.tsx': 'safetydesk', 'pages/SmallCards.tsx': 'callsdesk',
  'pages/SubscriptionsDesk.tsx': 'subsdesk', 'pages/SupportDesk.tsx': 'supportdesk', 'pages/SystemCheck.tsx': 'systemcheck', 'pages/WorkPricing.tsx': 'workpricing',
};
type Num = { file: string; page: string | undefined; label: string | null; help: boolean };
function numbers(): Num[] {
  const out: Num[] = [];
  for (const file of files) {
    const s = src(file);
    for (const m of s.matchAll(/<Kpi\b[^>]*?\blabel=(?:"([^"]*)"|\{`([^`]*)`\}|\{([^}]*)\})/g)) {
      const comp = [...s.slice(0, m.index).matchAll(/^(?:export )?(?:function|const) ([A-Z]\w*)/gm)].at(-1)?.[1] ?? '';
      const label = m[1] ?? (m[2] && !m[2].startsWith('${') ? m[2].split('${')[0].replace(/ [·(] ?$/, '').trim() : null);      // null: the name comes from a list
      out.push({ file, page: PAGE[file === 'App.tsx' ? comp : file], label, help: /\bhelp=/.test(s.slice(m.index, s.indexOf('/>', m.index))) });
    }
  }
  return out;
}

test('every number has an explanation', () => {
  const all = numbers(); assert.ok(all.length > 150, `${all.length} numbers found`);
  assert.deepEqual([...new Set(all.filter(x => !x.page).map(x => x.file))], [], 'say in PAGE which page shows the numbers of these files');
  assert.deepEqual(all.filter(x => !x.help && x.label !== null && !numberHelp(x.page!, x.label)).map(x => `${x.file}: ${x.label}`), []);
});
test('numbers whose names come from a list have one too', () => {
  const people = [...src('pages/PeopleDesk.tsx').matchAll(/\['([A-Z][^']+)', d\.\w/g)].map(m => m[1]); assert.ok(people.length >= 25, `${people.length} tiles`);
  assert.deepEqual(people.filter(l => !numberHelp('peopledesk', l)), []);
  const recon = /const RECON_WORDS[^=]*= \{([^}]*)\}/.exec(src('App.tsx'))![1]; const words = [...recon.matchAll(/: '([^']+)'/g)].map(m => m[1]); assert.equal(words.length, 11);
  assert.deepEqual(words.filter(l => !numberHelp('recon', l)), []);
  const join = /\[\['wait', '[^\]]*\](?:, \[[^\]]*\])*/.exec(src('pages/JoiningFees.tsx'))![0]; const kinds = [...join.matchAll(/', '([^']+)'\]/g)].map(m => m[1]); assert.equal(kinds.length, 4);
  assert.deepEqual(kinds.filter(l => !numberHelp('joinfees', l)), []);
  for (const l of ['Open', 'Reviewing', 'Actioned', 'Closed']) assert.ok(numberHelp('speakup', l), l);
  for (const l of ['caution', 'warning', 'danger', 'served today', 'seen today', 'skipped today', 'tapped today']) assert.ok(numberHelp('rjiai', l), l);
});
test('a line that belongs to no number any more is taken out', () => {
  const at: Record<string, string> = {}; for (const [k, page] of Object.entries(PAGE)) at[page] = (at[page] ?? '') + src(k.includes('/') ? k : 'App.tsx');
  const fromLists = new Set(['caution', 'warning', 'danger', 'served today', 'seen today', 'skipped today', 'tapped today', 'Open', 'Reviewing', 'Actioned', 'Closed']);
  assert.deepEqual(Object.entries(NUMBER_HELP).flatMap(([page, m]) => Object.keys(m).filter(l => !fromLists.has(l) && !(at[page] ?? '').includes(l)).map(l => `${page}: ${l}`)), []);
});
test('the words: whole sentences, plain, and found by the name with or without its tail', () => {
  for (const [page, m] of Object.entries(NUMBER_HELP)) for (const [l, t] of Object.entries(m)) { assert.match(t, /\.$/, `${page}: ${l}`); assert.ok(t.length <= 170, `${page}: ${l} is too long`); assert.doesNotMatch(t, /\b(endpoint|KV|null|payload|backend)\b/, `${page}: ${l}`); }
  assert.equal(numberHelp('push', 'Sent · 24h'), NUMBER_HELP.push.Sent); assert.equal(numberHelp('finance', 'Net billings · 2026-04 → 2026-12'), NUMBER_HELP.finance['Net billings']);
  assert.equal(numberHelp('adsdesk', 'Ad spend (newest 500 campaigns)'), NUMBER_HELP.adsdesk['Ad spend']); assert.equal(numberHelp('otp', 'OTP requests (newest 100)'), NUMBER_HELP.otp['OTP requests']);
  assert.equal(numberHelp('nowhere', 'Views'), undefined); assert.equal(numberHelp('bi', 'toString'), undefined); assert.equal(numberHelp('constructor', 'name'), undefined);
  assert.equal(pageOf('#/finance?month=2026-12'), 'finance'); assert.equal(pageOf(''), 'dashboard');
});
