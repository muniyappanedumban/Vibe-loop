import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { REPORT_CHIPS, reportWords, sendReport } from '../src/lib/report.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const src = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
function run(answer: any) { const calls: any[] = [], seen: string[] = [], no: string[] = []; const call = async (...a: any[]) => { calls.push(a); seen.push('asked'); await null; if (answer instanceof Error) throw answer; return answer; }; return { calls, seen, no, go: (t = 'p1') => sendReport(call, t, 'why', s => seen.push(s), w => no.push(w)) }; }
test('said only after the server has it', async () => { const r = run({ id: 'r1', status: 'open' }); await r.go(); assert.deepEqual(r.seen, ['sending', 'asked', 'sent']); assert.deepEqual(r.no, []); assert.deepEqual(r.calls, [['POST', '/reports', { target: 'p1', reason: 'why' }]]); });
for (const a of [new Error('Too many reports'), new Error(''), null, {}, { status: 'open' }]) test(`not taken: ${a instanceof Error ? a.message || 'no words' : JSON.stringify(a)}`, async () => { const r = run(a); await r.go(); assert.equal(r.seen.at(-1), 'idle'); assert.ok(!r.seen.includes('sent')); assert.equal(r.no.length, 1); assert.match(r.no[0], /^Your report wasn’t sent\. \S/); });
test('a second tap sends nothing again; after a refusal it can be tried again', async () => { const r = run({ id: 'x' }); await Promise.all([r.go(), r.go()]); assert.equal(r.calls.length, 1); const f = run(new Error('no')); await f.go(); await f.go(); assert.equal(f.calls.length, 2); });
test('two different targets are two reports', async () => { const r = run({ id: 'x' }); await Promise.all([r.go('a'), r.go('b')]); assert.equal(r.calls.length, 2); });
test('words', () => assert.deepEqual(['idle', 'sending', 'sent'].map(s => reportWords(s as any, 'Report', 'Reported')), ['Report', 'Sending your report…', 'Reported']));
test('every chip opens a screen that exists, with a category the server knows', () => {
  const routes = src('navigation/routes.ts'); const cats = /CATEGORIES = \(([^)]*)\)/.exec(__RFS(new URL('../../backend/app/routes_speakup.py', import.meta.url), 'utf8'))![1];
  for (const c of REPORT_CHIPS) { assert.ok(routes.includes(`name: '${c.route}'`), c.label); assert.equal(c.route === 'SpeakUp', !!c.params?.category); if (c.params) assert.ok(cats.includes(`"${c.params.category}"`), c.label); }
});
test('no screen says a report was sent by itself, or sends one about nothing', () => {
  for (const f of ['screens/Extras.tsx', 'screens/Social.tsx', 'components/Sponsored.tsx']) { const s = src(f); assert.doesNotMatch(s, /report\('general'/, f); assert.doesNotMatch(s, /Report filed/, f); assert.doesNotMatch(s, /setReported\(true\)/, f); assert.doesNotMatch(s, /st\.report\(/, f); }
  assert.match(src('screens/Extras.tsx'), /REPORT_CHIPS\.map/); assert.match(src('screens/Social.tsx'), /sendReport\(apiCall, p\.id/); assert.match(src('components/Sponsored.tsx'), /sendReport\(call, `ad:/);
});
test('a refusal is shown: archive, boosted posts, pings', () => {
  const s = src('screens/Social.tsx'), y = src('screens/System.tsx');
  assert.match(s, /archive`\)\.then\(\(\) => \{[^\n]*\.catch\(\(e: any\) => setNo\(`Not archived/); assert.match(s, /setBoostsOff\(true\)\)\.catch\(\(e: any\) => setNo\(/); assert.match(s, /\{no \? <Text accessibilityRole="alert"/);
  assert.match(y, /call\('DELETE', `\/notices\/\$\{id\}`\)\.then\(\(\) => gone\(id\)\)\.catch\(/); assert.match(y, /call\('DELETE', '\/notices'\)\.then\(\(\) => \{ clear\(\);/);
});
