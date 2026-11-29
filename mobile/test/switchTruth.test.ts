import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { setEdge } from '../src/lib/edge.ts';
import { saver } from '../src/lib/saver.ts';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
/** The server's toggle. lose: the answer of that many calls is lost after the server has done it. */
const server = (on: boolean, lose = 0) => { const s = { on, calls: 0, post: async (_: string) => { s.calls++; s.on = !s.on; const r = { on: s.on }; await null; if (lose-- > 0) throw Object.assign(new Error('lost'), { status: 0 }); return r; } }; return s; };
for (const want of [true, false]) for (const was of [true, false]) test(`${was ? 'blocked' : 'not blocked'}, wanted ${want}: ends ${want}`, async () => { const s = server(was); await setEdge(s.post, 'block', 'x', want); assert.equal(s.on, want); });
test('a double and a triple tap on Block: blocked, sent once', async () => { const s = server(false); await Promise.all([1, 2, 3].map(() => setEdge(s.post, 'block', 'x', true))); assert.deepEqual([s.on, s.calls], [true, 1]); });
test('answer lost, tapped again: blocked', async () => { const s = server(false, 1); await assert.rejects(setEdge(s.post, 'block', 'x', true)); await setEdge(s.post, 'block', 'x', true); assert.equal(s.on, true); });
test('block, then unblock at once: one after the other, the last wins', async () => { const s = server(false); await Promise.all([setEdge(s.post, 'block', 'x', true), setEdge(s.post, 'block', 'x', false)]); assert.equal(s.on, false); });
test('two people don\'t wait for each other; block and restrict are two things', async () => { let go: any; const slow = new Promise<any>(r => { go = r; }); const a = setEdge(() => slow, 'block', 'a', true); await setEdge(async () => ({ on: true }), 'block', 'b', true); await setEdge(async () => ({ on: true }), 'restrict', 'a', true); go({ on: true }); await a; });
test('someone else keeps turning it over: an error, not a false yes', async () => { await assert.rejects(setEdge(async () => ({ on: false }), 'block', 'x', true), /Couldn’t be changed/); });
test('after a failure the next call is sent', async () => { await assert.rejects(setEdge(async () => { throw new Error('x'); }, 'block', 'y', true)); let n = 0; await setEdge(async () => { n++; return { on: true }; }, 'block', 'y', true); assert.equal(n, 1); });
const mk = (load: () => Promise<string>) => { const w = { v: 'old', fails: [] as any[], busy: [] as boolean[] }; return { w, save: saver<string>({ set: v => { w.v = v; }, load, fail: e => w.fails.push(e.message), busy: b => w.busy.push(b) }) }; };
test('it moves with the server\'s answer, not before', async () => { const { w, save } = mk(async () => 'read'); let go: any; const p = save(() => new Promise(r => { go = r; })); await null; assert.equal(w.v, 'old'); go('what the server kept'); assert.equal(await p, true); assert.deepEqual([w.v, w.busy], ['what the server kept', [true, false]]); });
test('a refusal leaves it and is said; nothing is read', async () => { let n = 0; const { w, save } = mk(async () => { n++; return 'read'; }); assert.equal(await save(async () => { throw Object.assign(new Error('no'), { status: 403 }); }), false); assert.deepEqual([w.v, w.fails, n], ['old', ['no'], 0]); });
test('a lost answer: what is true is read', async () => { const { w, save } = mk(async () => 'changed after all'); await save(async () => { throw Object.assign(new Error('lost'), { status: 0 }); }); assert.deepEqual([w.v, w.fails], ['changed after all', ['lost']]); });
test('lost, and it can\'t be read either: it stays', async () => { const { w, save } = mk(async () => { throw new Error('offline'); }); assert.equal(await save(async () => { throw new Error('lost'); }), false); assert.equal(w.v, 'old'); });
test('a second tap meanwhile is not sent; the next one is', async () => { const { w, save } = mk(async () => 'read'); let go: any, n = 0; const p = save(() => new Promise(r => { n++; go = r; })); assert.equal(await save(async () => { n++; return 'second'; }), false); go('first'); await p; assert.deepEqual([w.v, n], ['first', 1]); await save(async () => 'third'); assert.equal(w.v, 'third'); });
test('no screen here moves a saved setting before the answer, or turns a block over', () => {
  for (const f of ['screens/Hub.tsx', 'screens/MutedAndBlocked.tsx', 'chat/screens/HushSettings.tsx']) { assert.doesNotMatch(src(f), /call(<any>)?\('POST', `\/edges\/(block|restrict)/, f); assert.match(src(f), /setEdge\(p => call\('POST', p\)/, f); }
  const fp = src('screens/FeedPrefs.tsx'); for (const r of ['feed-dial', 'interests', 'personalization']) assert.match(fp, new RegExp(`keep\\w+\\(\\(\\) => call[^;]*'PUT', '/me/${r}'`)); assert.doesNotMatch(fp, /setDial\(n\)|setMine\(n\)|setPz\(n\)/);
  const hs = src('chat/screens/HushSettings.tsx'); assert.doesNotMatch(hs, /setSt\(prev\)|const prev = st/); assert.match(hs, /if \(!st \|\| !p\) return <Loading[^\n]*title="Privacy"/);
  assert.doesNotMatch(src('chat/screens/PrivacyCheckup.tsx'), /setS\(\(x: any\)/); const sy = src('screens/System.tsx'); assert.doesNotMatch(sy, /catch\(\(\) => set[PD]\([pd]\)\)/);
  assert.match(src('screens/EditProfile.tsx'), /const save = async \(\) => \{\s*if \(!p\) return/); assert.match(src('screens/BrandEnquiry.tsx'), /on === null \? /);
});
test('for one person never two requests at the same time', async () => { let now = 0, most = 0, on = false; const post = async () => { now++; most = Math.max(most, now); await new Promise(r => setTimeout(r, 2)); on = !on; now--; return { on }; }; await Promise.all([setEdge(post, 'block', 'z', true), setEdge(post, 'block', 'z', false), setEdge(post, 'block', 'z', false)]); assert.deepEqual([most, on], [1, false]); });
