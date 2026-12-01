// node mobile/scripts/sealed-policy-test.mjs — Sealed send gate: never plaintext when Sealed is on.
import { createRequire } from 'node:module'; import fs from 'node:fs'; import path from 'node:path'; import assert from 'node:assert';
const here = path.dirname(new URL(import.meta.url).pathname); const req = createRequire(path.join(here, '../package.json')); const ts = req('typescript');
const js = ts.transpileModule(fs.readFileSync(path.join(here, '../src/chat/sealed/policy.ts'), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const m = { exports: {} }; new Function('module', 'exports', js)(m, m.exports); const { sealedBlock } = m.exports;
assert.equal(sealedBlock({ sealedOn: false, scheduled: true, supported: false, ready: false }), null);             // Sealed off: old paths unchanged
assert.match(sealedBlock({ sealedOn: true, scheduled: true, supported: true, ready: true }), /can't be scheduled/);  // (c) scheduling refused
assert.match(sealedBlock({ sealedOn: true, scheduled: false, supported: false, ready: false }), /web app/);           // (c) native refused
assert.match(sealedBlock({ sealedOn: true, scheduled: false, supported: true, ready: false }), /not sent/);           // (b) not ready → not sent
assert.equal(sealedBlock({ sealedOn: true, scheduled: false, supported: true, ready: true }), null);                 // seal and send
console.log('ok sealed policy: 5 cases');
// files / voice / polls / cards go through chat.send, which can't seal: refused while Sealed is on, allowed when off
const { unsealedSendBlock, NOT_SEALED_YET } = m.exports;
assert.equal(unsealedSendBlock(true), NOT_SEALED_YET); assert.match(NOT_SEALED_YET, /Only text is sealed/);
assert.equal(unsealedSendBlock(false), null);
console.log('ok sealed policy: non-text refused while Sealed is on');
