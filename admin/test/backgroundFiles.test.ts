import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { inBackground, type ExportJob } from '../src/exportJobs.ts';

/** One job whose states the test decides, and a clock that only moves while the page waits. */
const run = async (states: Partial<ExportJob>[]) => {
  let t = 0; const did: string[] = []; const say = (x: string) => { did.push(x); return Promise.resolve(); };
  const end = await inBackground({ start: async () => { did.push('start'); return 'j1'; }, look: async () => (states.length > 1 ? states.shift() : states[0]) as ExportJob | undefined, save: () => say('save'), gone: () => say('gone'), straight: () => say('straight'), show: () => { did.push('show'); }, wait: async ms => { t += ms; }, now: () => t }).catch((e: Error) => e.message);
  return { end, did, t };
};

test('a file that is ready soon is saved at once and leaves nothing in the list', async () => {
  const r = await run([{ status: 'working' }, { status: 'ready' }]); assert.deepEqual([r.end, r.did], ['saved', ['start', 'save', 'gone']]); assert.ok(r.t < 1000);
});
test('one that takes a little longer shows in the list, and is still saved by itself', async () => {
  const r = await run([...Array(4).fill({ status: 'working' }), { status: 'ready' }]); assert.deepEqual([r.end, r.did], ['saved', ['start', 'show', 'save', 'gone', 'show']]);
});
test('a slow file waits in the list, and the page goes on', async () => {
  const r = await run([{ status: 'working' }]); assert.deepEqual([r.end, r.did], ['later', ['start', 'show']]); assert.ok(r.t >= 12_000 && r.t < 14_000);
});
test('one that fails says why and stays in the list for Try again', async () => {
  const r = await run([{ status: 'failed', error: 'Too many rows.' }]); assert.deepEqual([r.end, r.did], ['Too many rows. Try again under Files at the bottom.', ['start', 'show']]);
});
test('one that needs "Confirm it is you", or is too big to keep, comes straight from its address', async () => {
  const r = await run([{ status: 'failed', direct: true }]); assert.deepEqual([r.end, r.did], ['saved', ['start', 'gone', 'straight']]);
});
test('every admin file goes this way: downloadCsv is the door, and nothing else fetches a file address', () => {
  const api = readFileSync(new URL('../src/api.ts', import.meta.url), 'utf8'), f = api.slice(api.indexOf('export async function downloadCsv'), api.indexOf('export async function postDownload'));
  assert.match(f, /return inBackground\(/); assert.match(f, /!path\.startsWith\('\/admin\/'\) \|\| path\.startsWith\('\/admin\/exports\/'\)/);
});
