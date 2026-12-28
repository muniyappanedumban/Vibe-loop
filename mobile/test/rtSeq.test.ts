import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sinceParam, seqFrame, needFullResync, ownResync, type SeqState } from '../src/lib/rtSeq.ts';
const A = 'acctA', B = 'acctB';
test('since only for the same account and only after a seq was seen', () => {
  assert.equal(sinceParam({ account: null, last: null }, A), '');
  assert.equal(sinceParam({ account: A, last: 41 }, A), '&since=41');
  assert.equal(sinceParam({ account: A, last: 41 }, B), '', 'never send A\'s seq for B');
});
test('frames: highest seq kept, replayed duplicates dropped, moment frames untouched', () => {
  let st: SeqState = { account: A, last: null };
  for (const n of [1, 2, 3]) { const r = seqFrame(st, A, { type: 'message.new', seq: n }); assert.equal(r.drop, false); st = r.st; }
  assert.equal(st.last, 3);
  assert.equal(seqFrame(st, A, { type: 'message.new', seq: 2 }).drop, true, 'old duplicate');
  assert.equal(seqFrame(st, A, { type: 'typing' }).drop, false); assert.equal(seqFrame(st, A, { type: 'typing' }).st.last, 3);
  assert.equal(seqFrame(st, A, { type: 'resync', seq: 1 }).st.last, 1, 'server restart: numbers start again');
  assert.equal(seqFrame(st, B, { type: 'message.new', seq: 1 }).st.account, B, 'another account starts fresh');
});
test('full reload unless we asked with since and the server replayed', () => {
  assert.equal(needFullResync(true, { type: 'hello', replay: true, seq: 9 }), false);
  assert.equal(needFullResync(true, { type: 'hello', replay: false, seq: 9 }), true);
  assert.equal(needFullResync(false, { type: 'hello', replay: true }), true);
  assert.equal(needFullResync(true, { type: 'hello' }), true, 'older server: no replay key');
});
test('wired: realtime sends since, drops duplicates, clears per account; chat reloads only when needed', () => {
  const rt = readFileSync('src/lib/realtime.ts', 'utf8');
  assert.match(rt, /\/ws\?token=\$\{encodeURIComponent\(token\)\}\$\{since\}/); assert.match(rt, /if \(r\.drop\) return;/);
  assert.match(rt, /s\.activeId !== p\.activeId\) seq = \{ account: s\.activeId, last: null \}/);
  const c = readFileSync('src/chat/useChat.ts', 'utf8');
  assert.match(c, /onEvent\('reconnected', \(ev: any\) => \{ if \(wasLive\)/); assert.match(c, /if \(ev\?\.full\) readAnew\(\);/); assert.match(c, /onEvent\('resync', /);
});
test('R1: an out-of-order frame (6 then 5) is delivered; only a true repeat is dropped', () => {
  let st: SeqState = { account: A, last: null };
  st = seqFrame(st, A, { type: 'message.new', seq: 6 }).st;
  const five = seqFrame(st, A, { type: 'message.new', seq: 5 }); assert.equal(five.drop, false, '5 is a real message'); st = five.st;
  assert.equal(st.last, 6, 'since stays the highest');
  assert.equal(seqFrame(st, A, { type: 'message.new', seq: 5 }).drop, true, 'the same 5 again is a repeat');
});
test('R2: since carries the server life (epoch); a new epoch forgets old seqs', () => {
  let st: SeqState = { account: A, last: null };
  st = seqFrame(st, A, { type: 'hello', epoch: 'e1' }).st; st = seqFrame(st, A, { type: 'message.new', seq: 7 }).st;
  assert.equal(sinceParam(st, A), '&since=e1:7');
  const other = seqFrame(st, A, { type: 'hello', epoch: 'e2', replay: false }).st;
  assert.equal(other.epoch, 'e2'); assert.equal(other.last, null); assert.equal(seqFrame(other, A, { type: 'message.new', seq: 7 }).drop, false);
});
test('R3: the moment of the last lasting frame travels with since, so another server can replay by time', () => {
  let st: SeqState = { account: A, last: null };
  st = seqFrame(st, A, { type: 'hello', epoch: 'e1' }).st; st = seqFrame(st, A, { type: 'message.new', seq: 7, seqAt: 1700000000500 }).st;
  st = seqFrame(st, A, { type: 'message.new', seq: 6, seqAt: 1700000000400 }).st;      // out of order: the latest moment stays
  assert.equal(sinceParam(st, A), '&since=e1:7:1700000000500');
  st = seqFrame(st, A, { type: 'typing', seqAt: 1 }).st; assert.equal(st.at, 1700000000500, 'moment frames change nothing');
  const kept = seqFrame(st, A, { type: 'hello', epoch: 'e2', replay: true }).st; assert.equal(kept.at, 1700000000500, 'a replay from another server keeps it');
  const gone = seqFrame(st, A, { type: 'hello', epoch: 'e2', replay: false }).st; assert.equal(gone.at, null);
  assert.equal(sinceParam({ account: A, last: 3, at: 5 }, A), '&since=3', 'without an epoch the moment means nothing');
});
test('R3: one full reload per connect (hello replay=false, then the resync frame does not reload again)', () => {
  const rt = readFileSync('src/lib/realtime.ts', 'utf8');
  assert.match(rt, /if \(ev\.type === 'resync' && reloaded\) \{ reloaded = false; return; \}/);
});
test('L1: after a resync, an in-flight frame up to its seq is dropped (already in the reload)', () => {
  let st: SeqState = { account: A, last: 3 }; st = seqFrame(st, A, { type: 'resync', seq: 10 }).st;
  assert.equal(seqFrame(st, A, { type: 'message.new', seq: 9 }).drop, true); assert.equal(seqFrame(st, A, { type: 'message.new', seq: 11 }).drop, false);
});
test('a first connection (no since) has no resync of its own: the next one is a real loss and is followed', () => {
  assert.equal(ownResync(false, { type: 'hello', epoch: 'e1' }), false);
  assert.equal(ownResync(true, { type: 'hello', replay: true }), false);
  assert.equal(ownResync(true, { type: 'hello', replay: false }), true);
  assert.match(readFileSync('src/lib/realtime.ts', 'utf8'), /reloaded = ownResync\(askedSince, ev\)/);
});
