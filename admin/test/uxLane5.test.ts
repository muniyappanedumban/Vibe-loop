import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { onNeedsMe, toggleNote } from '../src/switchState.ts';
import { highImpact, typedOk } from '../src/noted.ts';
import { riskyChanges } from '../src/settingsDiff.ts';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');

test('UX 42: the person drawer and "Confirm it\'s you" use the one dialog; icon-only buttons have names', () => {
  assert.match(src('App.tsx'), /<Dialog backClassName="drawer-wrap"/); assert.match(src('StepUp.tsx'), /<Dialog backClassName="modal-back"/);
  assert.match(src('App.tsx'), /title="Remove" aria-label="Remove"/);
});

test('UX 43: every settings form shows was and now, Save stays one press', () => {
  assert.match(src('pages/ReviewSave.tsx'), /export function Changes/); const a = src('App.tsx');
  assert.ok((a.match(/<Changes was=/g) ?? []).length >= 3); assert.match(a, /onClick=\{e\.save\}>Save</);
});

test('UX 44: what stops working when a switch goes off, and what comes on with it', () => {
  const reg = [{ key: 'calls' }, { key: 'callRecord', dependsOn: ['calls'] }, { key: 'callNotes', dependsOn: ['callRecord'] }, { key: 'callFx', dependsOn: ['calls'] }];
  assert.deepEqual(onNeedsMe('calls', reg, k => k !== 'callFx'), ['callRecord', 'callNotes']);      // through others too; an off one is not named
  assert.deepEqual(onNeedsMe('callNotes', reg, () => true), []);
  assert.equal(toggleNote('Calls', false, [], ['Call recording']), 'Careful: Call recording needs Calls and stops working while it is off.');
  assert.match(toggleNote('Notes', true, ['Calls', 'Call recording'], []), /also turned on, because it needs Calls, Call recording/);
  assert.equal(toggleNote('Calls', true, [], ['x']), '');
});

test('UX 45: high-impact switches need one Yes; risky changes need a reason', () => {
  assert.ok(highImpact('money') && highImpact('protected') && highImpact('high')); assert.ok(!['normal', undefined, 'low', 'medium', 'social', 'utility'].some(highImpact));
  assert.ok(typedOk(' save ', 'SAVE')); assert.ok(!typedOk('sav', 'SAVE')); assert.ok(!typedOk(null, 'SAVE'));
  const sens = (k: string) => (k === 'payouts' ? 'money' : 'normal');
  const r = riskyChanges({ features: { payouts: false, polls: false } }, { features: { payouts: true, polls: true }, limits: { platformFee: 0.1 } }, sens);
  assert.deepEqual(r.high, ['payouts']); assert.ok(r.risky.some(p => p.includes('platformFee'))); assert.ok(!r.risky.some(p => p.includes('polls')));
  assert.deepEqual(riskyChanges({ features: { polls: false } }, { features: { polls: true } }, sens), { risky: [], high: [] });
});

import { canUndo, changedPaths, historyOf, withValue } from '../src/settingHistory.ts';
test('UX 46: one setting\'s history and putting only it back', () => {
  const hist = [
    { version: 3, action: 'set', by: 'a', at: 3, before: { features: { polls: true, live: false } }, after: { features: { polls: false, live: false } } },
    { version: 2, action: 'set', by: 'b', at: 2, before: { features: { live: false } }, after: { features: { polls: true, live: false }, limits: { k: 1 } } },
    { version: 1, action: 'set', by: 'c', at: 1, before: null, after: { features: { live: false } } },
  ];
  const h = historyOf(hist, 'features.polls');
  assert.deepEqual(h.map(x => [x.version, x.was, x.now]), [[3, true, false], [2, undefined, true]]);
  assert.deepEqual(changedPaths(hist), ['features.live', 'features.polls', 'limits.k']);
  const layer = { features: { polls: false, live: false }, limits: { k: 1 } };
  assert.deepEqual(withValue(layer, 'features.polls', true), { features: { polls: true, live: false }, limits: { k: 1 } });
  assert.deepEqual(withValue(layer, 'limits.k', undefined), { features: { polls: false, live: false } });      // an empty group goes
  // a switch whose own name has a dot keeps its history, and Undo sets that name, never a group inside it
  const dots = [{ version: 2, action: 'set', by: '@a', at: 2, before: { features: { 'adworks.simple': false } }, after: { features: { 'adworks.simple': true } } }, { version: 3, action: 'set', by: '@a', at: 3, before: { features: { 'adworks.simple': true } }, after: {} }];
  assert.deepEqual(changedPaths(dots).includes('features.adworks.simple'), true); const d = historyOf(dots, 'features.adworks.simple');
  assert.deepEqual(d.map(c => [c.version, c.was, c.now, c.keys]), [[3, true, undefined, ['features', 'adworks.simple']], [2, false, true, ['features', 'adworks.simple']]]);
  assert.deepEqual(withValue({}, d[0].keys, d[0].was), { features: { 'adworks.simple': true } }); assert.deepEqual(withValue({ features: { 'adworks.simple': true } }, d[1].keys, d[1].was), { features: { 'adworks.simple': false } });
  assert.deepEqual(layer.limits, { k: 1 });      // the original is untouched
  assert.ok(!canUndo({ version: 1, at: 1, by: 'x', action: 'set', was: 'Hidden', now: 'Hidden' }));
});

import { envLine } from '../src/envBanner.ts';
test('UX 47: the line across the top names the server', () => {
  assert.equal(envLine({ ok: true, environment: 'live' }, false)!.tone, 'live'); assert.match(envLine({ ok: true, environment: 'live' }, false)!.text, /real people/);
  assert.equal(envLine({ ok: true, environment: 'test' }, false)!.tone, 'test'); assert.equal(envLine(null, true)!.tone, 'down'); assert.equal(envLine(null, false), null);
});

import { byArea, roleChangeLines } from '../src/staffScope.ts';
test('UX 48: rights in plain words, and what a role change gives and takes', () => {
  const areas = { users: 'Members: look up / suspend accounts', support: 'Reviews, Speak Up, help desk' };
  assert.deepEqual(byArea(['users.read', 'users.write', 'support.read'], areas), [{ area: 'users', label: 'Members', can: ['look', 'change'] }, { area: 'support', label: 'Reviews, Speak Up, help desk', can: ['look'] }]);
  assert.equal(roleChangeLines(['support.read'], ['users.write'], areas), 'They gain: Reviews, Speak Up, help desk (look).\nThey lose: Members (change).');
  assert.equal(roleChangeLines([], [], areas), 'What they may do stays the same.');
});

import { outcome, merge } from '../src/bulkRun.ts';
test('UX 50: what failed and why; Retry failed only keeps what was done', () => {
  const o = outcome(['a', 'b', 'c'], { done: ['a'], failed: { b: 'Staff accounts are changed one by one' } });
  assert.deepEqual(o, { done: ['a'], failed: [{ id: 'b', reason: 'Staff accounts are changed one by one' }, { id: 'c', reason: 'No answer for this one' }] });
  assert.deepEqual(merge(o, outcome(['b', 'c'], { done: ['c'], failed: { b: 'still not' } })), { done: ['a', 'c'], failed: [{ id: 'b', reason: 'still not' }] });
});

import { guessColumns, parseCsv, preview, toCsv, sizeText, MAX_FILE } from '../src/csvImport.ts';
test('UX 51: import preview: columns, bad rows, keys given twice', () => {
  const rows = parseCsv('\uFEFFkey,english,text\r\nnav.Home,Home,"घर"\nbad key,x,y\nnav.Home,Home,"घर, नया"\nempty.one,E,\n"multi.line",M,"a\nb"\n');
  assert.equal(rows.length, 6); const m = guessColumns(rows[0]); assert.deepEqual(m, { key: 0, text: 2, hasHead: true });
  const p = preview(rows, m.key, m.text, m.hasHead);
  assert.deepEqual(p.twice, ['nav.Home']); assert.equal(p.blank, 1); assert.equal(p.bad.length, 1); assert.equal(p.bad[0].line, 3);
  assert.deepEqual(parseCsv(toCsv(p.good)), [['key', 'text'], ['nav.Home', 'घर, नया'], ['multi.line', 'a\nb']]);      // the last one counts
  assert.deepEqual(guessColumns(['nav.Home', 'घर']), { key: 0, text: 1, hasHead: false });
  assert.equal(sizeText(MAX_FILE), '10.0 MB');
});

import { ageText, byUrgency, dayOf, dueFromDay, dueLine } from '../src/workMeta.ts';
test('UX 49: age, due and the most urgent first', () => {
  const now = Date.parse('2026-12-26T12:00:00Z');
  assert.equal(ageText(now - 5 * 3_600_000, now), '5 h'); assert.equal(ageText(now - 3 * 86_400_000, now), '3 days'); assert.equal(ageText(undefined, now), '—');
  assert.deepEqual(dueLine(now - 2 * 3_600_000, now), { text: 'late by 2 h', late: true }); assert.equal(dueLine(undefined, now).text, '');
  const d = dueFromDay('2026-12-27')!; assert.equal(dayOf(d), '2026-12-27'); assert.equal(dueFromDay('soon'), null);
  const items = [{ id: 'old', at: 1 }, { id: 'urgent', at: 5 }, { id: 'due', at: 9 }];
  const meta: Record<string, { priority?: 'urgent'; dueAt?: number }> = { urgent: { priority: 'urgent' }, due: { dueAt: now } };
  assert.deepEqual(byUrgency(items, x => meta[x.id], x => x.at).map(x => x.id), ['urgent', 'due', 'old']);
});

import { freshText } from '../src/freshness.ts';
import { criticalLines, queueRows } from '../src/dashQueues.ts';
test('UX 55 + 58: how old the numbers are; every queue counted; what is critical', () => {
  const now = 10 * 3_600_000;
  assert.equal(freshText(now - 20_000, now), 'Updated just now'); assert.equal(freshText(now - 5 * 60_000, now), 'Updated 5 min ago'); assert.equal(freshText(now - 2 * 3_600_000, now), 'Updated 2 h ago'); assert.equal(freshText(null, now), 'Loading…');
  const q = (key: string, n: number) => ({ key, name: key, page: key, n });
  const o = { work: [q('alerts', 0), q('incidents', 2), q('payouts', 0), q('tickets', 4)], critical: { incidentsSerious: 1, privacyLate: 3 } };
  const w = queueRows(o); assert.deepEqual(w.waiting.map(r => [r.key, r.bad]), [['incidents', true], ['tickets', false]]);      // the server's order; red only where something can't wait
  assert.deepEqual(w.empty.map(r => r.key), ['alerts', 'payouts']); assert.equal(w.total, 6); assert.equal(queueRows({}).total, 0);
  assert.deepEqual(criticalLines(o, 2, true).map(l => l.text), ['2 emergency stops are on.', '1 serious incident is open.', '3 privacy requests are past their date.']);
  assert.ok(criticalLines(o, 2, true).every(l => l.to));      // each line opens its page
  assert.deepEqual(criticalLines({}, 0, null), []); assert.equal(criticalLines({}, 0, false).length, 1);
});

import { loadCols, moveCol, saveCols, shownCols, toggleCol } from '../src/tableColumns.ts';
import { activeCount, addSaved, renameSaved } from '../src/savedFilters.ts';
const mem = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m }; };
test('UX 53: saved filters can be renamed; a name in use or an empty one changes nothing; each staff member has their own list', () => {
  const l = addSaved(addSaved([], 'TN', { state: 'TN' }), 'Creators', { role: 'creator', state: '' });
  assert.equal(activeCount({ role: 'creator', state: '' }), 1);
  assert.deepEqual(renameSaved(l, 'TN', ' Tamil Nadu ').map(s => s.name), ['Creators', 'Tamil Nadu']);
  assert.equal(renameSaved(l, 'TN', 'creators'), l); assert.equal(renameSaved(l, 'TN', '  '), l);
  assert.match(readFileSync(new URL('../src/pages/SavedFilterBar.tsx', import.meta.url), 'utf8'), /readSaved\(table, staff\)[\s\S]*writeSaved\(table, l, staff\)/);
});
test('UX 54: columns chosen and ordered, saved per staff member; the normal set comes back; the last one stays', () => {
  const s = mem(); const normal = { order: ['a', 'b', 'c', 'x'], hidden: ['x'] };
  let c = loadCols(s, 't', 'u1', normal); assert.deepEqual(shownCols(c), ['a', 'b', 'c']);
  c = moveCol(c, 'c', -1); assert.deepEqual(c.order, ['a', 'c', 'b', 'x']); assert.equal(moveCol(c, 'a', -1), c);
  c = toggleCol(c, 'a'); saveCols(s, 't', 'u1', c);
  assert.deepEqual(shownCols(loadCols(s, 't', 'u2', normal)), ['a', 'b', 'c'], 'another staff member has the normal columns');
  assert.deepEqual(shownCols(loadCols(s, 't', 'u1', { order: [...normal.order, 'd', 'y'], hidden: ['x', 'y'] })), ['c', 'b', 'd'], 'a new column shows at the end, or stays hidden as normal');
  assert.deepEqual(shownCols(loadCols(s, 't', 'u1', { order: ['b', 'c'], hidden: [] })), ['c', 'b'], 'a removed column is forgotten');
  s.setItem('vl-cols:t:u3', '{bad'); assert.deepEqual(loadCols(s, 't', 'u3', normal), normal);
  const one = { order: ['a', 'b'], hidden: ['b'] }; assert.equal(toggleCol(one, 'a'), one);
});

import { anyWorking, exportLine, type ExportJob } from '../src/exportJobs.ts';
test('UX 52: export status words: being made, ready with size and time, failed with why', () => {
  const j: ExportJob = { id: 'x', name: 'a.csv', status: 'working', at: 0, path: '/admin/audit.csv', until: 3_600_000 };
  assert.match(exportLine(j, 0), /Being made/); assert.ok(anyWorking([j])); assert.ok(!anyWorking([{ ...j, status: 'ready' }])); assert.ok(!anyWorking(null));
  assert.equal(exportLine({ ...j, status: 'ready', size: 2048 }, 600_000), 'Ready to download · 2 KB · kept 50 more min');
  assert.equal(exportLine({ ...j, status: 'failed', error: 'Not allowed' }, 0), 'Not allowed');
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.ok(app.includes("exportLater('/admin/audit.csv'") && app.includes("exportLater('/admin/roles.csv'") && app.includes('<ExportTray />'));
});
test('UX 56 + 57 + 62: editors send what they saw; reports name IST and ₹; pages put actions in the shared header', () => {
  const read = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
  const app = read('App.tsx');
  assert.match(app, /\/admin\/users\/\$\{m\.id\}\?was=\$\{shownTag\}/); assert.match(app, /\/admin\/promos\/\$\{d\.id\}\?was=\$\{shownTag\}/); assert.match(app, /can-do\?role=/); assert.match(read('pages/Catalog10k.tsx'), /was: sum\.data\?\.tag/);
  assert.ok(app.includes('<PageActions>') && app.includes('id={PAGE_ACTIONS_ID}') && app.includes('className="pagewhy"'));
  assert.ok(app.includes('REPORT_PAGES.includes(slug)'));
});

import { layerWord, whoLines, type Who } from '../src/whoHas.ts';
test('UX 60: who has a switch: everyone, places, rollout, people and lists', () => {
  const w: Who = { key: 'k', name: 'K', everyone: false, rule: { regions: ['TN'], minAge: 18 }, hold: null,
    layers: [{ layer: 'state:tn', kind: 'state', on: true }, { layer: 'plan:pro', kind: 'plan', on: false }],
    location: { text: 'state IN-KA off' }, rollout: { state: 'published', pct: 10, states: ['TN'] },
    people: { on: 2, off: 5 }, lists: { user: { free: 3, denied: 1 }, zone: {} } };
  assert.deepEqual(whoLines(w), ['Everyone: off', 'Only in: TN', 'Age 18 and over', 'State: tn → on', 'Plan: pro → off', 'Place rules: state IN-KA off',
    'Rollout: 10% of people (published) in TN', 'Own setting: 2 on, 5 off', 'Lists (people): 3 allowed, 1 blocked']);
  assert.equal(layerWord('zone:IN-SOUTH'), 'Region: IN-SOUTH');
  assert.match(whoLines({ ...w, hold: { kind: 'legal' } })[1], /Stopped \(legal\)/);
});
test('UX 61: who acknowledged is reachable from the broadcasts and the rules list', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); const pc = readFileSync(new URL('../src/pages/PromotionCentre.tsx', import.meta.url), 'utf8');
  assert.ok(app.includes('<AckPeople ') && pc.includes('<AckPeople '));
  assert.match(readFileSync(new URL('../src/pages/AckPeople.tsx', import.meta.url), 'utf8'), /acks\/people/);
});
