// Tests for the Hush backup format (mobile/src/chat/backup.ts) — run: node mobile/scripts/backup-test.mjs
// Transpiles backup.ts with the app's own TypeScript, stubs the API/e2ee imports, and checks:
// 1) every message is collected across pages (not just the newest 100), incl. a same-millisecond page edge;
// 2) the KDF is PBKDF2-SHA512 at ≥210k rounds (matches Node's crypto) and short passphrases are refused;
// 3) files with out-of-range rounds are refused before any work (a crafted file can't freeze the app).
import { createRequire } from 'node:module'; import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto'; import assert from 'node:assert';
const here = path.dirname(new URL(import.meta.url).pathname); const req = createRequire(path.join(here, '../package.json'));
const ts = req('typescript'); const nacl = req('tweetnacl'); const util = req('tweetnacl-util');
const src = fs.readFileSync(path.join(here, '../src/chat/backup.ts'), 'utf8');
const js = ts.transpileModule(src, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true } }).outputText;
const mod = { exports: {} }; new Function('require', 'module', 'exports', js)(n => ({ tweetnacl: nacl, 'tweetnacl-util': util, '../lib/api': { call: async () => [] }, './e2ee': { decrypt: async () => null } })[n] ?? req(n), mod, mod.exports);
const B = mod.exports;

// 1) paging: 450 messages; 250 of them share ONE millisecond (more than a page), mimicking the server's (at, id) order
const all = Array.from({ length: 450 }, (_, i) => ({ id: 'm' + String(i).padStart(4, '0'), at: i < 100 ? 1000 + i : i < 350 ? 5000 : 6000 + i, from: 'me', kind: 'text', text: 't' + i }));
const get = async p => { const u = new URL('http://x' + p); const before = u.searchParams.get('before'); const bid = u.searchParams.get('beforeId'); const lim = Number(u.searchParams.get('limit'));
  const rows = all.filter(m => before == null || m.at < Number(before) || (bid && m.at === Number(before) && m.id < bid)).sort((a, b) => b.at - a.at || (a.id < b.id ? 1 : -1)).slice(0, lim); return rows.reverse(); };
const b = await B.collect([{ id: 'c1', title: 'Riya', group: false, members: [{ id: 'u', name: 'Riya' }] }], undefined, get);
assert.equal(b.convs[0].messages.length, 450, 'all 450 messages collected'); console.log('ok paging: 450/450 incl. 250 in one millisecond');

// 2) KDF strength + parity with Node
assert.ok(B.ROUNDS >= 210000); const salt = Buffer.from('0123456789abcdef');
assert.equal(Buffer.from(await B.deriveKey('correct horse battery', new Uint8Array(salt), 1000)).toString('hex'), crypto.pbkdf2Sync('correct horse battery', salt, 1000, 32, 'sha512').toString('hex'));
await assert.rejects(B.lock({ app: 'vibeloop-hush', v: 1, madeAt: 1, convs: [] }, 'short'), /at least 10/); console.log('ok kdf: pbkdf2-sha512', B.ROUNDS, '+ 10-char minimum');

// 3) rounds bounds checked before deriving
const bad = JSON.stringify({ format: 'vibeloop-hush-backup', v: 1, kdf: { alg: 'pbkdf2-sha512', rounds: 1e12, salt: 'AAAAAAAAAAAAAAAAAAAAAA==' }, nonce: 'A'.repeat(32), box: 'AA==' });
const t0 = Date.now(); await assert.rejects(B.unlock(bad, 'whatever-long'), /won't open/); assert.ok(Date.now() - t0 < 100, 'refused instantly');
await assert.rejects(B.unlock(bad.replace('1000000000000', '5'), 'whatever-long'), /won't open/); console.log('ok bounds: crafted round counts refused instantly');
// 4) the KDF yields: a timer set before locking fires before the lock finishes (UI thread isn't frozen)
let ticked = false; setTimeout(() => { ticked = true; }, 0); const pf = B.lock({ app: 'vibeloop-hush', v: 1, madeAt: 1, convs: [] }, 'a long passphrase'); await pf; assert.ok(ticked, 'event loop ran during KDF'); console.log('ok kdf yields to the UI');
const f = await B.lock({ app: 'vibeloop-hush', v: 1, madeAt: 1, convs: [] }, 'a long passphrase'); assert.equal((await B.unlock(f, 'a long passphrase')).app, 'vibeloop-hush'); console.log('ok round trip');
