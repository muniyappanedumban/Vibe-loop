import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
// scripts/check_body_fields.mjs on a small app of its own: it finds exactly the planted faults, so it can't go blind unnoticed.
const SRC = `
export const call = <T = any>(method: string, path: string, body?: any): Promise<T> => null as any;
const enqueue = (it: any) => it;
type S = { text: string; include: string[] };
export function all(id: string, v: S, flag: boolean, anyb: any, pick: { only: string[] }) {
  call('POST', '/blink', { text: 'a', include: ['x'] });                         // L6
  call('POST', '/blink', { text: 'a', ...(flag ? { hideFrom: [1] } : {}) });     // L7
  const b = { text: 'a', close: true, audience: 'custom' }; call('POST', '/blink', b);   // L8
  const c: any = { text: 'a' }; c.visibility = 'x'; call('POST', '/blink', c);   // L9
  call('POST', '/blink', v);                                                     // L10
  enqueue({ path: '/blink', body: { text: 'q', include: [] } });                 // L11
  call<any>(flag ? 'POST' : 'PUT', \`/blink/\${id}\`, { text: 'a', secret: 1 });   // L12
  const aud = () => ({ audience: 'custom' }); call('POST', '/blink', { text: 'a', ...aud() });   // L13
  const save = (x: { only: string[] }) => call('POST', '/blink', x); save(pick); // L14
  call('POST', '/blink', anyb);                                                  // L15 by hand
  call('POST', '/free', { whatever: 1 });                                        // L16 by hand
  call('POST', '/nowhere', { a: 1 });                                            // L17 by hand
  call('POST', '/blink', { text: 'a', close: false }); call('POST', '/blink', undefined); call('GET', '/blink'); call('PUT', '/blink/1', { text: 'a', close: flag });
  enqueue({ path: '/blink', body: { text: 'q' } });
}
`;
const SCHEMA = { POST: { '/blink': { text: null, close: null }, '/blink/{id}': { text: null, secret: null }, '/free': null }, PUT: { '/blink/{id}': { text: null, close: null } } };
test('exactly the planted faults', () => {
  const d = mkdtempSync(path.join(tmpdir(), 'bf-')); try {
    mkdirSync(path.join(d, 'src')); writeFileSync(path.join(d, 'src', 'a.ts'), SRC.slice(1)); writeFileSync(path.join(d, 'package.json'), '{}'); writeFileSync(path.join(d, 'schema.json'), JSON.stringify(SCHEMA));
    writeFileSync(path.join(d, 'tsconfig.json'), JSON.stringify({ compilerOptions: { strict: true, target: 'ES2022', module: 'ESNext', types: [], skipLibCheck: true }, include: ['src'] }));
    const out = execFileSync(process.execPath, [new URL('../../scripts/check_body_fields.mjs', import.meta.url).pathname, path.join(d, 'schema.json'), d, '--all'], { encoding: 'utf8' }).split('\n').slice(1).filter(Boolean).map(l => l.trim()).sort();
    const L = (n: number) => `src/a.ts:${n}`;
    assert.deepEqual(out, [`!! ${L(5)} POST /blink: include`, `!! ${L(6)} POST /blink: hideFrom`, `!! ${L(7)} POST /blink: audience`, `!! ${L(8)} POST /blink: visibility`, `!! ${L(9)} POST /blink: include`, `!! ${L(10)} POST /blink: include`, `!! ${L(11)} PUT /blink/{id}: secret`,
      `!! ${L(12)} POST /blink: audience`, `!! ${L(13)} POST /blink: only`, `?? ${L(14)} POST body: any /blink`, `?? ${L(15)} POST route takes any dict /free whatever`, `?? ${L(16)} POST no such route /nowhere`].sort());
  } finally { rmSync(d, { recursive: true, force: true }); }
});
