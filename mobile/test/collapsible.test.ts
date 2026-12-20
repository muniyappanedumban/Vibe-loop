import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isOpen, setOpen, forgetAccount, openKey, visibleGroups } from '../src/lib/sectionsOpen';
test('first section open by default, the rest closed; remembered per account', () => {
  let m = {};
  assert.equal(isOpen(m, 'a', 'Settings', 'x', 0), true);
  assert.equal(isOpen(m, 'a', 'Settings', 'y', 1), false);
  m = setOpen(m, 'a', 'Settings', 'y', true); m = setOpen(m, 'a', 'Settings', 'x', false);
  assert.equal(isOpen(m, 'a', 'Settings', 'y', 1), true);
  assert.equal(isOpen(m, 'a', 'Settings', 'x', 0), false);
  assert.equal(isOpen(m, 'b', 'Settings', 'y', 1), false, 'another account has its own state');
  assert.deepEqual(Object.keys(forgetAccount(m, 'a')), []);
});
test('bounded map keeps the newest', () => {
  let m = {}; for (let i = 0; i < 30; i++) m = setOpen(m, 'a', 's', 'k' + i, true, 10);
  assert.equal(Object.keys(m).length, 10); assert.ok(openKey('a', 's', 'k29') in m); assert.ok(!(openKey('a', 's', 'k0') in m));
});
test('switched-off items leave their group; an empty group disappears', () => {
  const g = visibleGroups([{ id: 'a', items: [{ on: false }, { on: true }] }, { id: 'b', items: [{ on: false }] }, { id: 'c', items: [{}] }]);
  assert.deepEqual(g.map(x => [x.id, x.items.length]), [['a', 1], ['c', 1]]);
});
test('component: hooks before the empty return, role button with expanded state, 44pt, reduce motion', () => {
  const src = __RFS('src/components/Collapsible.tsx', 'utf8');
  const body = src.slice(src.indexOf('export function CollapsibleSection'), src.indexOf('export function SectionsToolbar'));
  const ret = body.indexOf('if (!shown) return null');
  assert.ok(ret > 0 && !/use[A-Z]\w*\(/.test(body.slice(ret)), 'no hook after the early return');
  const tb = src.slice(src.indexOf('export function SectionsToolbar')); const r2 = tb.indexOf('return null');
  assert.ok(r2 > 0 && !/use[A-Z]\w*\(/.test(tb.slice(r2)), 'toolbar: no hook after the early return');
  assert.match(src, /accessibilityRole="button"/); assert.match(src, /expanded: open/); assert.match(src, /minHeight: 44/); assert.match(src, /if \(!rm\) LayoutAnimation/);
});
test('Settings keeps every row and groups them; Me rows follow section switches', () => {
  const s = __RFS('src/screens/System.tsx', 'utf8');
  assert.ok(!/<Section title=/.test(s.slice(s.indexOf('export function Settings'))), 'all groups go through Grp');
  assert.equal((s.match(/<Grp deep=/g) ?? []).length, 6);
  assert.match(__RFS('src/screens/MeSections.tsx', 'utf8'), /sectionOn\(r\.route, feats\)/);
});
test('long screens use the shared CollapsibleSection, never their own copy', () => {
  const files = ['src/chat/screens/HushSettings.tsx', 'src/screens/Extras.tsx', 'src/screens/Insights.tsx', 'src/screens/Addons.tsx', 'src/screens/Hub.tsx',
    ...[2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13].map(n => `src/screens/extras/B${n}.tsx`)];
  for (const f of files) { const s = __RFS(f, 'utf8'); assert.match(s, /import \{ CollapsibleSection(, SectionsToolbar)? \} from '\.\.\/(\.\.\/)?components\/Collapsible'/, f); assert.match(s, /<CollapsibleSection /, f); }
});
import { sectionShownByAdmin, openState, chevronTurn, isSafety, setMany } from '../src/lib/sectionsOpen';
import { showTopButton } from '../src/components/ScrollHostLogic';
test('admin switch hides a section; safety sections can never be hidden', () => {
  const cfg = { Trust: { 'comment-guard': { shown: false }, 'report-hub': { shown: false }, accounts: { shown: false } }, Settings: { 'account-security': { shown: false }, monetisation: { shown: false } } };
  assert.equal(sectionShownByAdmin(cfg, 'Trust', 'comment-guard'), true);   // vibeloop3 S2: protection from harassment, never hidden (was false)
  assert.equal(sectionShownByAdmin(cfg, 'Trust', 'report-hub'), true);
  assert.equal(sectionShownByAdmin(cfg, 'Trust', 'accounts'), true);
  assert.equal(sectionShownByAdmin(cfg, 'Settings', 'account-security'), true);
  assert.equal(sectionShownByAdmin(cfg, 'Settings', 'monetisation'), false);
  assert.equal(sectionShownByAdmin(undefined, 'X', 'y'), true);
  assert.ok(isSafety('Any', 'child-safety') && isSafety('Any', 'delete-account') && isSafety('Any', 'blocked-people'));
});
test('open state: user choice, then admin default, then first-open', () => {
  const cfg = { S: { b: { open: true }, a: { open: false } } };
  assert.equal(openState({}, 'u', 'S', 'a', 0, cfg), false);
  assert.equal(openState({}, 'u', 'S', 'b', 1, cfg), true);
  assert.equal(openState({}, 'u', 'S', 'c', 2, cfg), false);
  assert.equal(openState(setMany({}, 'u', 'S', ['a'], true), 'u', 'S', 'a', 0, cfg), true);
});
test('chevron points down when closed and up when open; back-to-top after scrolling', () => {
  assert.equal(chevronTurn(false), '90deg'); assert.equal(chevronTurn(true), '-90deg');
  assert.equal(showTopButton(100), false); assert.equal(showTopButton(900), true);
});
test('Screen and CScreen both host the scroll (reveal + back to top)', () => {
  for (const f of ['src/components/UI.tsx', 'src/chat/ui.tsx']) { const s = __RFS(f, 'utf8'); assert.match(s, /ScrollHostCtx\.Provider/, f); assert.match(s, /<BackToTop /, f); }
});
test('Control Room menu and Ads Manager are grouped; the main button is fixed at the bottom', () => {
  const x = __RFS('src/screens/Extras.tsx', 'utf8'); const hub = x.slice(x.indexOf('export function SettingsHub'));
  for (const id of ['settings', 'look', 'help-safety', 'privacy-wellbeing', 'creator-more']) assert.match(hub, new RegExp(`id="${id}"`), id);
  for (const r of ['SpeakUp', 'Trust', 'Copyright', 'PrivacyDashboard', 'Accounts']) assert.match(hub, new RegExp(`keep\\('${r}'\\)`), r);
  assert.ok(isSafety('SettingsHub', 'help-safety') && isSafety('SettingsHub', 'settings'));
  const b = __RFS('src/screens/Business.tsx', 'utf8');
  assert.match(b, /<\/Screen>\{a \? <FixedFooter><CDock on="home" newLabel="New campaign" onNew=\{\(\) => navigation\.navigate\('BusinessCampaignNew'\)\}/);      // the C look (owner 19 Dec): the main button sits in the fixed dock
  assert.match(__RFS('src/components/UI.tsx', 'utf8'), /export function FixedFooter[\s\S]{0,1300}kb \? 10 : floats \? Math\.max\(ins\.bottom, 14\) \+ 66 \+ 28 : Math\.max\(ins\.bottom, 10\)/);
});
import { seeReduce } from '../src/lib/sectionsOpen';
test('toolbar bookkeeping: real index kept, two copies of a screen counted (vibeloop3 F1/F2)', () => {
  let s = seeReduce({}, 'G', 'members', 0, true); s = seeReduce(s, 'G', 'media', 1, true); s = seeReduce(s, 'G', 'members', 0, true);
  assert.equal(s.G.members.index, 0); assert.equal(s.G.media.index, 1);
  s = seeReduce(s, 'G', 'members', 0, false);
  assert.ok('members' in s.G, 'the other copy still shows it');
  s = seeReduce(s, 'G', 'members', 0, false); assert.ok(!('members' in s.G));
});
import { readdirSync, statSync } from 'node:fs';
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = `${d}/${f}`; return statSync(p).isDirectory() ? walk(p) : /\.tsx$/.test(f) ? [p] : []; });
test('every section has a fixed literal id (admin keys), unique per screen, never built from a label expression', () => {
  const seen = new Set<string>();
  for (const f of walk('src')) {
    const src = __RFS(f, 'utf8');
    for (const m of src.matchAll(/<(CollapsibleSection|Grp)\b([^>]*)>/g)) {
      let a = m[2]; if (/\bid=\{id\}/.test(a)) continue;  // a pass-through wrapper (System.tsx Grp): its call sites are checked
      if (m[1] === 'Grp') a += ' screen="Settings"'; const id = /\bid="([a-z0-9-]+)"/.exec(a)?.[1]; const screen = /\bscreen="(\w+)"/.exec(a)?.[1];
      assert.ok(id && screen, `${f}: literal screen and id needed: ${a.slice(0, 80)}`);
      assert.doesNotMatch(id!, /(^|-)(d|length|srv|tab|hs|b)(-|$)/, `${f}: id looks generated from an expression: ${id}`);
      const k = `${screen}|${id}`; assert.ok(!seen.has(k), `duplicate section id ${k}`); seen.add(k);
    }
  }
  assert.ok(seen.size > 100);
});
test('main buttons stay fixed at the bottom: Create, Personas, Wander list, lead form, Ads Manager', () => {
  for (const [f, label] of [['src/screens/Studio.tsx', 'Publishing'], ['src/screens/Chains.tsx', 'Save Personas'], ['src/screens/extras/B13.tsx', 'Publish list'], ['src/screens/LeadFormFill.tsx', "'Send'"], ['src/screens/Business.tsx', 'New campaign']] as const) {
    const s = __RFS(f, 'utf8'); const i = s.indexOf(label); const ff = s.lastIndexOf('<FixedFooter>', i);
    assert.ok(i > 0 && ff > 0 && i - ff < 400 && s.slice(ff - 20, ff).includes('</Screen>'), f);
  }
});
test('screens with a fixed footer sit in FooterHost so the keyboard never covers the button (vibeloop3 L1)', () => {
  for (const f of ['src/screens/Studio.tsx', 'src/screens/Chains.tsx', 'src/screens/extras/B13.tsx', 'src/screens/LeadFormFill.tsx', 'src/screens/Business.tsx']) {
    const s = __RFS(f, 'utf8'); const k = s.indexOf('</FixedFooter>'); assert.ok(k > 0 && s.lastIndexOf('<FooterHost>', k) > 0 && s.indexOf('</FooterHost>', k) > k, f);
  }
  const ui = __RFS('src/components/UI.tsx', 'utf8');
  assert.match(ui, /enabled=\{!outerKav\}/); assert.match(ui, /FooterHostCtx\.Provider value=\{true\}/);
});
import { isForced } from '../src/lib/sectionsOpen';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('R26 admin-mandatory section: always shown, always open (user choice ignored), no toggle, not in Expand all', () => {
  const cfg = { Settings: { notices: { forced: true, shown: false, open: false } } } as any;
  assert.equal(isForced(cfg, 'Settings', 'notices'), true);
  assert.equal(sectionShownByAdmin(cfg, 'Settings', 'notices'), true, 'forced beats shown:false');
  assert.equal(openState(setMany({}, 'u', 'Settings', ['notices'], false), 'u', 'Settings', 'notices', 3, cfg), true, 'a user close is ignored');
  const c = __RFS('src/components/Collapsible.tsx', 'utf8');
  assert.match(c, /if \(!shown \|\| forced\) return; see\(/); assert.match(c, /\{forced \? <View accessibilityRole="header"/);
});
test('decision (A): with no config a safety section is shown but stays foldable; forced only by the admin', () => {
  assert.equal(isForced(undefined, 'Settings', 'account-security'), false);
  assert.equal(sectionShownByAdmin(undefined, 'Settings', 'account-security'), true);
  assert.equal(sectionShownByAdmin({ Settings: { 'account-security': { shown: false } } } as any, 'Settings', 'account-security'), true, 'never hidden');
  assert.equal(isForced({ Settings: { 'account-security': { forced: true } } } as any, 'Settings', 'account-security'), true);
});
