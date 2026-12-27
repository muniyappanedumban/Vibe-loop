import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { CHANNELS, QUIET, SAFETY_ALARMS, makeChannels } from '../src/lib/pushChannels.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const I = { HIGH: 6, DEFAULT: 5 };
const made = async (bad: string[] = []) => { const l: [string, any][] = []; const ok = await makeChannels(async (id, c) => { if (bad.includes(id)) throw new Error('x'); l.push([id, c]); }, I); return { l, ok }; };
test('Safety alarms: high, with sound and vibration, made first; it never asks to break through Do Not Disturb', async () => {
  const { l, ok } = await made(); assert.deepEqual(ok, CHANNELS.map(c => c.id).slice(0, 8)); assert.equal(l[0][0], SAFETY_ALARMS); const c = l[0][1]; assert.deepEqual([c.name, c.importance, c.sound, c.enableVibrate], ['Safety alarms', I.HIGH, 'default', true]); assert.ok(c.vibrationPattern.length >= 2); assert.ok(!('bypassDnd' in c));
});
test('the others are as they were, once each', async () => { const { l } = await made(); assert.deepEqual(l.slice(3).map(([id, c]) => [id, c.name, c.importance]), [['messages', 'Messages', 6], ['calls', 'Calls', 6], ['social', 'Glow activity', 5], ['money', 'Earnings & payments', 5], ['location', 'Orbit Map', 5], ['account', 'Account & safety', 5], ['default', 'Other', 5]]); assert.equal(new Set(CHANNELS.map(c => c.id)).size, CHANNELS.length); assert.equal(l[1][0], 'orders_ring'); assert.equal(l[1][1].sound, 'ring.wav'); assert.deepEqual([l[2][0], l[2][1].name, l[2][1].sound], ['calls_ring', 'Calls that ring', 'ring.wav']); for (const [, c] of l.slice(3)) assert.ok(!('sound' in c) && !('vibrationPattern' in c)); });
test('one that can’t be made keeps none of the others back', async () => { for (const c of CHANNELS) { const { l, ok } = await made([c.id]); assert.deepEqual(ok, CHANNELS.map(x => x.id).filter(x => x !== c.id).slice(0, 8)); assert.equal(l.length, CHANNELS.length - 1); } });
test('every category the server sends has a channel; nothing here claims Do Not Disturb', () => {
  const py = __RFS(new URL('../../backend/app/push.py', import.meta.url), 'utf8'); const block = /CATEGORY[^=]*=\s*\{([\s\S]*?)\n?\}/.exec(py)![1]; const cats = new Set([...block.matchAll(/:\s*"(\w+)"/g)].map(m => m[1])); assert.ok(cats.size >= 3, String([...cats]));
  for (const c of cats) assert.ok(CHANNELS.some(x => x.id === c), c);
  const files = (readdirSync(new URL('../src', import.meta.url), { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f)); for (const f of files) assert.doesNotMatch(__RFS(new URL('../src/' + f, import.meta.url), 'utf8'), /bypassDnd: *true/, f);
});
test('push registers them on Android only, before it asks', () => { const s = __RFS(new URL('../src/lib/push.ts', import.meta.url), 'utf8'); const i = s.indexOf("const channels = Platform.OS === 'android' ? await makeChannels("); assert.ok(i > 0 && i < s.indexOf('permitted(Notifications)')); });
test('only what was made is reported, in the form the server takes', async () => { assert.ok((await made()).ok.length <= 8); for (const c of CHANNELS) assert.match(c.id, /^[a-z_]{1,30}$/); assert.match(__RFS(new URL('../src/lib/push.ts', import.meta.url), 'utf8'), /provider, \.\.\.\(channels\.length \? \{ channels \} : \{\}\) \}/); });
test('quiet notices: a channel of their own only while that part is on, without sound or shaking, and always reported', async () => {
  const l: [string, any][] = []; const all = async (id: string, c: any) => { l.push([id, c]); }; const ok = await makeChannels(all, { ...I, LOW: 3 }, true); assert.equal(ok.length, 8); assert.equal(ok[0], SAFETY_ALARMS); assert.ok(ok.includes(QUIET.id));
  const c = l.find(x => x[0] === QUIET.id)![1]; assert.deepEqual([c.importance, c.enableVibrate, 'sound' in c], [3, false, false]); assert.ok(!(await makeChannels(async () => {}, { ...I, LOW: 3 })).includes(QUIET.id));
  assert.ok(!(await makeChannels(async id => { if (id === QUIET.id) throw new Error('x'); }, { ...I, LOW: 3 }, true)).includes(QUIET.id)); assert.match(readFileSync(new URL('../../backend/app/push.py', import.meta.url), 'utf8'), /QUIET_CHANNEL = "quiet"/);
});
