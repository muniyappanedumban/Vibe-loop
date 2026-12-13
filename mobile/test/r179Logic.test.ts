// R179: the in-app player's state and the download list, pure.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import * as P from '../src/lib/playerState.ts';
import * as D from '../src/lib/downloadQueue.ts';

const src: P.Source = { uri: '/media/a.mp4', hasCaptions: true };
const go = (...as: P.Action[]) => as.reduce(P.reduce, P.initial);

test('player: load, ready, play/pause, seek ±10 s clamped to the clip', () => {
  let s = go({ t: 'load', source: src }, { t: 'ready', duration: 25 }, { t: 'play' });
  assert.equal(s.status, 'playing');
  s = P.reduce(s, { t: 'skip', by: -P.SEEK_STEP }); assert.equal(s.position, 0);
  s = P.reduce(s, { t: 'skip', by: 30 }); assert.equal(s.position, 25);
  s = P.reduce(s, { t: 'toggle' }); assert.equal(s.status, 'paused');
  assert.equal(P.reduce(P.initial, { t: 'play' }).status, 'idle');                     // nothing loaded: nothing plays
});

test('player: one player reused; sound stays, speed goes back to 1x, the old video does not', () => {
  let s = go({ t: 'load', source: src }, { t: 'ready', duration: 25 }, { t: 'mute' }, { t: 'speed', to: 1.5 }, { t: 'time', position: 12 }, { t: 'captions' });
  s = P.reduce(s, { t: 'load', source: { uri: '/media/b.mp4' } });
  assert.equal(s.source?.uri, '/media/b.mp4'); assert.equal(s.position, 0); assert.equal(s.captions, false);   // b has no captions
  assert.equal(s.muted, true); assert.equal(s.speed, 1); assert.equal(s.status, 'loading');   // owner bug 12 Dec: a pick is for one video
});

test('player: speeds only from the list; captions only when the video has them', () => {
  const s = go({ t: 'load', source: src });
  assert.equal(P.reduce(s, { t: 'speed', to: 3 }).speed, 1); assert.equal(P.reduce(s, { t: 'speed', to: 0.5 }).speed, 0.5);
  assert.equal(P.reduce(s, { t: 'captions' }).captions, true);
  assert.equal(P.reduce(go({ t: 'load', source: { uri: '/media/n.mp4' } }), { t: 'captions' }).captions, false);
});

test('player: error, retry up to three times, ended then play starts again', () => {
  let s = go({ t: 'load', source: src }, { t: 'error', message: 'net' }); assert.equal(s.status, 'error');
  for (let i = 0; i < 5; i++) s = P.reduce(P.reduce(s, { t: 'retry' }), { t: 'error', message: 'net' });
  assert.equal(P.reduce(s, { t: 'retry' }).status, 'error');                               // gives up after MAX_TRIES
  s = go({ t: 'load', source: src }, { t: 'ready', duration: 9 }, { t: 'play' }, { t: 'ended' }, { t: 'play' });
  assert.equal(s.position, 0); assert.equal(s.status, 'playing');
  assert.equal(P.clock(3725), '1:02:05'); assert.equal(P.clock(65), '1:05');
});

const dq = (...as: D.Action[]) => as.reduce(D.reduce, D.empty);
const add = (id: string, ref = `p_${id}:0`, at = 1): D.Action => ({ t: 'add', id, ref, name: `${id}.mp4`, kind: 'video', at });

test('downloads: only a post\'s media item, never the same one twice, names made safe', () => {
  assert.equal(dq({ ...add('x'), ref: 'https://evil/x.mp4' } as D.Action).items.length, 0);
  assert.equal(dq(add('a'), { ...add('b'), ref: 'p_a:0' } as D.Action).items.length, 1);
  assert.deepEqual(D.refParts('p_a:3'), { pid: 'p_a', item: 3 });
  assert.equal(dq({ t: 'add', id: 'n', ref: 'p_n:0', name: '../../etc/pass:wd', kind: 'document', at: 1 }).items[0].name, '.._.._etc_pass_wd');
});

test('downloads: two at a time, progress, done, fail, retry, cancel, remove, storage', () => {
  let q = dq(add('a', undefined, 1), add('b', undefined, 2), add('c', undefined, 3));
  assert.deepEqual(D.next(q), ['a', 'b']);
  q = D.reduce(D.reduce(q, { t: 'start', id: 'a' }), { t: 'start', id: 'b' });
  assert.deepEqual(D.next(q), []);                                                        // two already running
  q = D.reduce(q, { t: 'progress', id: 'a', received: 50, total: 200 }); assert.equal(D.progress(q.items.find(i => i.id === 'a')!), 0.25);
  q = D.reduce(q, { t: 'done', id: 'a', localUri: 'file:///d/a.mp4', size: 200 });
  q = D.reduce(q, { t: 'fail', id: 'b', error: 'net' });
  const g = D.groups(q); assert.deepEqual([g.active.map(i => i.id), g.completed.map(i => i.id), g.failed.map(i => i.id)], [['c'], ['a'], ['b']]);
  q = D.reduce(q, { t: 'retry', id: 'b' }); assert.equal(q.items.find(i => i.id === 'b')!.state, 'queued');
  q = D.reduce(q, { t: 'cancel', id: 'c' }); assert.equal(q.items.find(i => i.id === 'c')!.state, 'cancelled');
  assert.equal(D.reduce(q, { t: 'cancel', id: 'a' }).items.find(i => i.id === 'a')!.state, 'done');   // a finished one isn't cancelled
  assert.equal(D.storageUsed(q), 200); assert.equal(D.size(1_500_000), '1.5 MB');
  assert.equal(D.reduce(q, { t: 'remove', id: 'a' }).items.some(i => i.id === 'a'), false);
});
