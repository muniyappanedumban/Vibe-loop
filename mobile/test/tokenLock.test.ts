// A sign-in (token, renewal code, place in the list, journal record) is read and then written only inside that account's lock; the lock is never taken twice by one call and never held over the network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const ts = createRequire(import.meta.url)('typescript');
const SRC = fileURLToPath(new URL('../src/', import.meta.url));
const TAKES = new Set(['alone', 'secure.alone', 'loadToken', 'saveAccountToken', 'activateAccount', 'forgetAccount', 'keepSignIn', 'refreshAccess']);   // take the lock themselves
const NET = new Set(['fetch', 'call', 'bg', 'must', 'bootstrap', 'refresh']);
const UNDER = new Set(['forget']);   // runs under its caller's lock: calling it counts as touching
const TOUCH = new Set(['secure.get', 'secure.set', 'secure.token', 'secure.clear', 'secure.forget', 'SecureStore.setItemAsync', 'SecureStore.deleteItemAsync', 'noteIn', 'noteOut', 'settle', ...UNDER]);
const OWN = new Set(['secure', 'readSecure']);   // the declarations that ARE the storage
function faults(text: string): string[] {
  const f = ts.createSourceFile('x.ts', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS); const bad: string[] = [];
  const at = (n: any) => `${f.getLineAndCharacterOfPosition(n.getStart()).line + 1}: ${n.getText().slice(0, 70)}`;
  const walk = (n: any, locked: boolean, skip: boolean) => {
    if ((ts.isVariableDeclaration(n) || ts.isFunctionDeclaration(n)) && n.name && ts.isIdentifier(n.name)) { if (OWN.has(n.name.text)) skip = true; if (UNDER.has(n.name.text)) locked = true; if (n.name.text === 'alone') skip = true; }
    if (ts.isCallExpression(n)) {
      const name = n.expression.getText();
      if (name === 'withJournal') { n.arguments.slice(0, 1).forEach((a: any) => walk(a, locked, skip)); n.arguments.slice(1).forEach((a: any) => walk(a, true, skip)); return; }   // its doors are used under the lock (asked of sessionJournal.ts below)
      if (!skip && locked && TAKES.has(name)) bad.push('lock taken twice ' + at(n));
      if (!skip && locked && NET.has(name)) bad.push('network under the lock ' + at(n));
      if (!skip && !locked && TOUCH.has(name)) bad.push('outside the lock ' + at(n));
      if (!skip && !locked && name === 'useSession.setState' && n.arguments[0] && ts.isObjectLiteralExpression(n.arguments[0]) && n.arguments[0].properties.some((p: any) => ['accounts', 'activeId'].includes(p.name?.getText?.()))) bad.push('list outside the lock ' + at(n));
      if (name === 'alone' || name === 'secure.alone') { walk(n.arguments[0], locked, skip); n.arguments.slice(1).forEach((a: any) => walk(a, true, skip)); return; }
    }
    ts.forEachChild(n, (c: any) => walk(c, locked, skip));
  };
  walk(f, false, false); return bad;
}
const read = (p: string) => readFileSync(SRC + p, 'utf8');
/** In the journal only what finishes a cut-off move touches tokens; the records themselves are written by whoever holds the lock. */
const journal = () => read('lib/sessionJournal.ts');
test('api.ts and sessionJournal.ts: nothing of a sign-in is touched outside its lock, no lock twice, no network under it', () => { assert.deepEqual(faults(read('lib/api.ts')), []); assert.deepEqual(faults(journal()), []); });
test('no other file touches tokens, records or the account list', () => {
  const all = (readdirSync(SRC, { recursive: true }) as string[]).map(String).filter(p => /\.tsx?$/.test(p) && !['lib/api.ts', 'lib/sessionJournal.ts'].includes(p.replaceAll('\\', '/'))); assert.ok(all.length > 100);
  for (const p of all) { const t = read(p); assert.ok(!/vibeloop\.token|vibeloop-session-new|noteIn\(|noteOut\(|withJournal\(/.test(t), p); assert.deepEqual(faults(t).filter(x => /^list/.test(x)), [], p); }
  for (const p of all) assert.ok(!/from '[^']*sessionJournal'/.test(read(p)), p);
});
test('the rule finds each fault', () => {
  const ok = "const g = (id) => alone(id, async () => { const t = await secure.get(id); await secure.set(id, null); settle(x); await forget(id); useSession.setState({ accounts: [] }); });"; assert.deepEqual(faults(ok), []);
  for (const [src, what] of [["async function f(id) { await secure.get(id); }", 'outside'], ["async function f(id) { await alone(id, async () => {}); await secure.set(id, null); }", 'outside'], ["const f = id => forget(id);", 'outside'], ["const f = a => noteIn(a);", 'outside'], ["const f = k => settle(k);", 'outside'],
    ["const f = () => useSession.setState({ accounts: [] });", 'list'], ["const f = () => useSession.setState({ activeId: null, token: null });", 'list'], ["const f = id => alone(id, async () => { await forgetAccount(id); });", 'twice'], ["const f = id => alone(id, async () => { await alone(id, async () => {}); });", 'twice'],
    ["const f = id => alone(id, async () => { await loadToken(); });", 'twice'], ["async function forget(id) { await saveAccountToken(id); }", 'twice'], ["const f = id => alone(id, async () => { await fetch('x'); });", 'network'], ["const f = id => alone(id, async () => { await call('GET', '/x'); });", 'network'],
    ["async function withX(secure) { const t = await secure.token('A'); }", 'outside'], ["async function withX(secure) { await secure.alone('A', async () => {}); await secure.forget('A'); }", 'outside'], ["const f = k => SecureStore.deleteItemAsync(k);", 'outside']] as const) assert.ok(faults(src).some(x => x.includes(what)), src);
});
test('the rule finds each fault in the real file', () => {
  const t = read('lib/api.ts'), j = journal(); const broken = (s: string, a: string, b: string) => { assert.ok(s.includes(a), a); return faults(s.replace(a, b)).length > 0; };
  assert.ok(broken(t, 'Promise<void> => alone(id, async () => { if (signIn', 'Promise<void> => (async (f: any) => f())(async () => { if (signIn')); assert.ok(broken(t, 'return await alone(activeId, async () => {', 'return await (async (f: any) => f())(async () => {'));
  assert.ok(broken(t, 'alone(acc.id, async () => {', '(async (f: any) => f())(async () => {')); assert.ok(broken(t, 'await forget(activeId); return null;', 'await forgetAccount(activeId); return null;')); assert.ok(broken(j, 'await secure.alone(id, async () => {', 'await (async (f: any) => f())(async () => {'));
});
