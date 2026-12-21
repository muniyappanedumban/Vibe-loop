import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { confirmsHandle } from '../src/lib/confirmHandle.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (f: string) => __RFS(new URL('../' + f, import.meta.url), 'utf8'); const sys = read('src/screens/System.tsx'); const body = sys.slice(sys.indexOf('export function Settings('));
test('no switch is shown whose value nothing reads', () => { for (const k of ['biometric', 'whoCanJoin', 'aiEnabled', 'aiMonthlyCap', 'renderQuality', 'language', 'autosaveSec', 'currency', 'minPayout']) assert.doesNotMatch(body, new RegExp(`set\\('${k}'`), k); });
test('every setting that is shown is read somewhere else', () => { const all = readdirSync(new URL('../src', import.meta.url), { recursive: true }).filter((f: any) => /\.tsx?$/.test(f) && !/System\.tsx$|useStore\.ts$/.test(f)).map((f: any) => read('src/' + f)).join('\n'); const keys = [...body.matchAll(/set\('(\w+)'/g)].map(m => m[1]); assert.deepEqual([...new Set(keys)], []); for (const k of keys) assert.match(all, new RegExp(`settings\\.${k}\\b`), k); });
test('no fixed text is shown as a fact about this person', () => { for (const t of ['4021', 'Terms v1', 'Keep deleted drafts', 'LoopVib/Exports', 'Goal ₹5,000', 'PAN not added', 'Not set up', 'not enforced yet']) assert.ok(!body.includes(t), t); });
test('the stored values stay as they were', () => { const st = read('src/store/useStore.ts'); for (const k of ['biometric', 'whoCanJoin', 'aiEnabled', 'aiMonthlyCap', 'renderQuality', 'language', 'autosaveSec', 'currency', 'minPayout']) assert.match(st, new RegExp(`\\b${k}: `), k); });
const del = read('src/screens/Privacy.tsx').split('export function DeleteAccount(')[1].split('export function ')[0];
test('the deletion request says "sent" only after the server\'s yes; the data export is the real one', () => { assert.match(del, /call\('POST', '\/privacy\/deletion'\)\.then\(\(\) => \{ show\(\$t\('[^']*', 'Deletion request sent[^']*'\)\);/); assert.doesNotMatch(body, /privacy\/deletion/); assert.doesNotMatch(body, /exportData|my-data\.json/); });
test('it asks for the typed @ID first, at the button and again before sending; Settings leads there', () => { assert.match(del, /const requestDeletion = \(\) => \{\s*if \(busy \|\| !confirmsHandle\(confirm, handle\)\) return;/); assert.equal([...del.matchAll(/disabled=\{busy \|\| !confirmsHandle\(confirm, handle\)\} onPress=\{requestDeletion\}/g)].length, 1); assert.match(body, /title="Request account deletion"[^\n]*navigate\('DeleteAccount'\)/); });
test('the @ID as the server takes it', () => { for (const t of ['@ravi', 'ravi', ' RAVI ', '@Ravi']) assert.equal(confirmsHandle(t, '@ravi'), true, t); for (const t of ['', '@', ' ', 'rav', 'ravi2', 'ra vi']) assert.equal(confirmsHandle(t, '@ravi'), false, t); for (const t of ['', '@', 'x']) assert.equal(confirmsHandle(t, ''), false); });
test('there is no demo data to reset (R151)', () => { assert.doesNotMatch(body, /demo data|=== 'demo'|st\.reset\(\)/i); });
test('every screen a row opens exists', () => { const reg = read('App.tsx') + read('src/screens/extras/index.ts'); for (const m of body.matchAll(/navigation\.navigate\('(\w+)'/g)) assert.match(reg, new RegExp(`\\b${m[1]}\\b`), m[1]); });
test('after the request was sent nothing typed is left: an old confirmation never stands', () => assert.match(del, /show\(\$t\('[^']*', 'Deletion request sent[^']*'\)\); setAskTeam\(false\); setConfirm\(''\);/));
