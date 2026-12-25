import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isShortId, normSid, spokenSid, SID_ALPHABET } from '../src/lib/shortId.ts';
import { infoProblem, isInfo, openingLine, NOTICE, CALL_112 } from '../src/lib/emergencyInfo.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('short ID: 5 characters, capitals and digits, both kinds, no look-alikes', () => {
  for (const ok of ['K7Q2M', 'k7q2m', 'K7Q 2M', 'P4-RX9']) assert.equal(isShortId(ok), true, ok);
  for (const no of ['KKQQM', '23456', 'K7Q2', 'K7Q2MM', 'K0Q2M', 'KOQ2M', 'K1Q2M', 'KIQ2M', 'KLQ2M']) assert.equal(isShortId(no), false, no);
  assert.equal(normSid(' p4 rx9 '), 'P4RX9'); assert.equal(spokenSid('k7q2m'), 'K 7 Q 2 M'); assert.doesNotMatch(SID_ALPHABET, /[01OIL]/);
});
test('emergency info: up to 2 contacts with real numbers, a listed blood group, short notes, not empty', () => {
  const c = { name: 'Raman S', relation: 'father', phone: '+91 98765 11100' };
  assert.equal(infoProblem({ contacts: [c] }), null);
  assert.match(infoProblem({ contacts: [{ ...c, relation: ' ' }] })!, /how you know/);   // the server refuses a blank one (vibeloop9)
  assert.match(infoProblem({ contacts: [c, c, c] })!, /up to 2/); assert.match(infoProblem({ contacts: [{ ...c, phone: '12' }] })!, /mobile number/);
  assert.match(infoProblem({ contacts: [], bloodGroup: 'Z+' })!, /blood group/); assert.match(infoProblem({ contacts: [] })!, /at least one/);
  assert.match(infoProblem({ contacts: [], medicalNotes: 'x'.repeat(301) })!, /300/);
});
test('never an ID document; the notice and the 112 line say what the owner agreed', () => {
  assert.equal(isInfo({ contacts: [], idDocument: 'x' }), false); assert.equal(isInfo({ contacts: [], passport: 'x' }), false);
  assert.match(NOTICE, /optional/); assert.match(NOTICE, /two senior staff/); assert.match(NOTICE, /15 minutes/); assert.match(NOTICE, /you are told/); assert.match(NOTICE, /delete it/);
  assert.match(CALL_112, /Call 112/);
  assert.doesNotMatch(NOTICE, /police/i);
});
test('the screens are strictly gated, ask consent, offer delete, and never say passport', () => {
  const s = __RFS(new URL('../src/screens/EmergencyInfo.tsx', import.meta.url), 'utf8');
  assert.match(s, /features\.emergency_info === true/); assert.match(s, /consent: true/); assert.match(s, /'DELETE', '\/me\/emergency-info'/); assert.match(s, /CALL_112/);
  assert.doesNotMatch(s, /passport|aadhaar|idDocument/i); assert.doesNotMatch(s, /useFeature\(/);
});
test('the ID chip is strictly gated and shows only a valid ID', () => {
  const s = __RFS(new URL('../src/components/ShortIdChip.tsx', import.meta.url), 'utf8');
  assert.match(s, /features as any\)\.short_id === true/); assert.match(s, /if \(!on \|\| !id \|\| !isShortId\(id\)\) return null;/);
  assert.match(__RFS(new URL('../src/screens/Hub.tsx', import.meta.url), 'utf8'), /<ShortIdChip id=\{srv\?\.user\?\.shortId\}/);
});
test('search sends an ID as capitals without spaces, only when ID search is on', () => {
  const s = __RFS(new URL('../src/screens/Connect.tsx', import.meta.url), 'utf8');
  assert.match(s, /short_id_search === true/); assert.match(s, /sidOn && isShortId\(k\) \? normSid\(k\) : k/);
});
test('own ID at the start and in Settings; another account\'s answer is dropped; a security notice is never folded into a stack', () => {
  const r = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
  assert.match(r('components/ShortIdChip.tsx'), /useSession\.getState\(\)\.activeId === account\) setMine/); for (const f of ['screens/GetStarted.tsx', 'screens/System.tsx']) assert.match(r(f), /<MyShortId /, f);
  assert.match(r('screens/System.tsx'), /n\.kind !== 'security' && g\[0\]\.kind === n\.kind/);
});
test('turned off: what was saved can still be found and deleted, nothing can be added', () => {
  const e = __RFS(new URL('../src/screens/EmergencyInfo.tsx', import.meta.url), 'utf8'); const off = e.slice(e.indexOf('if (!on) return'), e.indexOf('const setC ='));
  assert.match(off, /onPress=\{remove\}/); assert.doesNotMatch(off, /onPress=\{save\}|<Field/); assert.match(__RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /emergencyOn \|\| emergencyKept \?/);
});
test('emergency info, access and wallet start again when the account changes', () => {
  const r = (f: string) => __RFS(new URL('../src/screens/' + f, import.meta.url), 'utf8');
  assert.match(r('EmergencyInfo.tsx'), /fill\(null\); setInfo\(undefined\);[^\n]*\[on, account\]/); assert.match(r('MyAccess.tsx'), /setItems\(null\); load\(\); \}, \[mode, on, account\]/); assert.match(r('MyAccess.tsx'), /setW\(null\); load\(\); \}, \[on, account\]/);
});
test('who opened it: the role and reason only, listed with the feature on and off, behind the app lock when that is on', () => {
  assert.equal(openingLine({ id: 'r', by: 'super_admin', reason: 'missing_person', at: 1, minutes: 15 }), 'By LoopVib staff (super admin). Reason: missing person. For up to 15 minutes.');
  const e = __RFS(new URL('../src/screens/EmergencyInfo.tsx', import.meta.url), 'utf8'); assert.equal([...e.matchAll(/<Openings show=\{show\} \/>/g)].length, 2);
  const o = e.slice(e.indexOf('function Openings('), e.indexOf('export function EmergencyInfo(')); assert.doesNotMatch(o, /useConfig|features/); assert.ok(o.indexOf('askPerson(') > 0 && o.indexOf('askPerson(') < o.indexOf("'/me/emergency-info/openings'"));
});
test('creator fees: OFF unless the server says so, and every number is the server\'s', () => {
  const s = __RFS(new URL('../src/screens/Earn.tsx', import.meta.url), 'utf8'); const f = s.slice(s.indexOf('function FeesCard('), s.indexOf('/** PRD-187'));
  assert.match(s, /<Dashboard key=\{account\}/); assert.match(f, /creatorFees === true/); assert.match(f, /if \(!on\) return null/); assert.doesNotMatch(f, /[*\/] ?100\b/);
});
