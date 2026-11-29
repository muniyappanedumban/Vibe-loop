import test from 'node:test';
import assert from 'node:assert/strict';
import { uploadLoop } from '../src/lib/uploadLoop.ts';
// A stand-in server with the same rules as backend/app/routes_uploads.py: empty chunk 400, wrong offset 409, too many bytes 400.
function server(file: Uint8Array) {
  const ups: Record<string, { size: number; data: number[]; done: boolean }> = {}; let n = 0;
  return { ups, deps: (over: any = {}) => ({
    size: async () => file.length,
    read: async (o: number, l: number) => { const b = file.slice(o, o + l); return { body: b, bytes: b.length }; },
    create: async (size: number) => { const uploadId = 'u' + ++n; ups[uploadId] = { size, data: [], done: false }; return { uploadId, received: 0 }; },
    status: async (id: string) => { const u = ups[id]; if (!u) throw { status: 404 }; return { received: u.data.length, size: u.size, done: u.done }; },
    put: async (id: string, off: number, body: any) => { const u = ups[id]; if (off !== u.data.length) return { status: 409, received: u.data.length };
      if (!body.length) return { status: 400, detail: 'Empty chunk' }; if (u.data.length + body.length > u.size) return { status: 400, detail: 'More bytes than the declared size' };
      u.data.push(...body); return { status: 200, received: u.data.length }; },
    complete: async (id: string) => { const u = ups[id]; if (u.data.length !== u.size) throw { status: 409 }; u.done = true; return { url: '/media/' + id }; }, ...over }) };
}
const file = Uint8Array.from({ length: 1950 }, (_, i) => i % 251); const o = { chunk: 1000, max: 1e9 };
test('sends every byte, in order, with the measured size', async () => {
  const s = server(file); await uploadLoop(s.deps(), {}, () => {}, o); assert.deepEqual(s.ups.u1.data, [...file]); assert.equal(s.ups.u1.size, 1950); });
test("owner's outbox item: an upload opened with the picker's bigger size starts again and finishes", async () => {
  const s = server(file); s.ups.old = { size: 5000, data: [...file], done: false }; const st: any[] = [];
  await uploadLoop(s.deps(), { uploadId: 'old', received: 1950 }, x => st.push(x), o); assert.deepEqual(s.ups.u1.data, [...file]); assert.deepEqual(st[0], {}); });
test('resumes the same file where it stopped', async () => {
  const s = server(file); s.ups.a = { size: 1950, data: [...file.slice(0, 700)], done: false }; await uploadLoop(s.deps(), { uploadId: 'a' }, () => {}, o); assert.deepEqual(s.ups.a.data, [...file]); });
test('a vanished session starts again; a finished one is not sent twice', async () => {
  const s = server(file); await uploadLoop(s.deps(), { uploadId: 'gone' }, () => {}, o); assert.equal(s.ups.u1.done, true);
  const r = await uploadLoop(s.deps(), { uploadId: 'u1' }, () => {}, o); assert.equal(r.url, '/media/u1'); assert.equal(Object.keys(s.ups).length, 1); });
test('an empty or missing file is refused before anything is sent', async () => {
  const s = server(file); await assert.rejects(uploadLoop(s.deps({ size: async () => 0 }), {}, () => {}, o), /pick it again/); assert.equal(Object.keys(s.ups).length, 0); });
test('a file that shrinks mid-upload stops with a clear message and a fresh start next time', async () => {
  const s = server(file); let last: any; await assert.rejects(uploadLoop(s.deps({ read: async () => ({ body: new Uint8Array(), bytes: 0 }) }), {}, x => { last = x; }, o), /changed while/); assert.deepEqual(last, {}); });
test('an offline error keeps the progress', async () => {
  const s = server(file); let last: any; await assert.rejects(uploadLoop(s.deps({ put: async () => { throw new Error('Offline'); } }), {}, x => { last = x; }, o), /Offline/); assert.equal(last.uploadId, 'u1'); });
test('never loops forever when the server makes no progress', async () => {
  const s = server(file); await assert.rejects(uploadLoop(s.deps({ put: async () => ({ status: 409, received: 0 }) }), {}, () => {}, o), /could not continue/); });
