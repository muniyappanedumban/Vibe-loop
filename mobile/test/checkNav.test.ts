import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const root = fileURLToPath(new URL('..', import.meta.url));
function run(extra?: string, file = 'src/components/Probe.tsx', edit?: (d: string) => void) {
  const d = mkdtempSync(join(tmpdir(), 'nav-')); for (const x of ['src', 'App.tsx', 'scripts']) cpSync(join(root, x), join(d, x), { recursive: true });
  try { if (extra) writeFileSync(join(d, file), extra); edit?.(d); const r = spawnSync(process.execPath, ['scripts/check-nav.mjs'], { cwd: d, encoding: 'utf8' }); return { code: r.status, bad: JSON.parse(r.stdout).unregisteredTargets as string[], n: JSON.parse(r.stdout).navigateTargets as number }; }
  finally { rmSync(d, { recursive: true, force: true }); }
}
test('the app as it is passes', () => { const r = run(); assert.deepEqual(r.bad, []); assert.equal(r.code, 0); assert.ok(r.n > 150); });
test('a screen that does not exist is found however it is written', () => {
  for (const s of ["const a = { route: 'Nowhere' };", "const a = { screen: 'Nowhere', params: {} };", 'const a = { route: "Nowhere" };', "const a = { 'route': 'Nowhere' };", 'const a = { route: `Nowhere` };', "const a = [{ t: 'x',route:'Nowhere' }];", "nav.navigate('Nowhere')", "nav.navigate(ok ? 'PostDetail' : 'Nowhere')", "nav.navigate(ok ? 'Nowhere' : 'PostDetail', { id })"])
    { const r = run(s); assert.deepEqual(r.bad, ['Nowhere'], s); assert.equal(r.code, 1, 'CI must stop: ' + s); }
});
test('words that only look like it are left alone', () => { for (const s of ["const a = { subroute: 'Nowhere' };", "const a = { route: 'lowercase' };", "const a = { routeName: 'Nowhere' };", "const a = { title: 'Nowhere' };"]) assert.deepEqual(run(s).bad, [], s); });
test('optional rows are optional in their own file only', () => {
  assert.deepEqual(run("const a = { route: 'ProHub' };").bad, ['ProHub']);
  const hub = __RFS(join(root, 'src/screens/NavV2Hubs.tsx'), 'utf8'); assert.match(hub, /names\.includes\(x\.route\)/);   // what makes them optional
  assert.deepEqual(run(undefined, undefined, d => { const f = join(d, 'src/screens/NavV2Hubs.tsx'); writeFileSync(f, __RFS(f, 'utf8').replace("route: 'Jobs'", "route: 'Jobz'")); }).bad, ['Jobz']);
});
test('a notification of the server that names no screen of the app is found', () => {
  const s = readFileSync(join(root, 'scripts/check-nav.mjs'), 'utf8'); assert.match(s, /backend\/app/); assert.match(s, /alias\[m\[1\]\]/);
  const up = mkdtempSync(join(tmpdir(), 'nav2-'));
  try {
    for (const x of ['src', 'App.tsx', 'scripts']) cpSync(join(root, x), join(up, 'mobile', x), { recursive: true });
    cpSync(join(root, 'scripts'), join(up, 'backend/app'), { recursive: true });   // any folder: only its .py files are read
    writeFileSync(join(up, 'backend/app/a.py'), 'M.Notice(kind="x", route="Nowhere")\nqueue(u, "jobs", "t", "b", {"route": "JobApplication"})\n');
    const r = spawnSync(process.execPath, ['scripts/check-nav.mjs'], { cwd: join(up, 'mobile'), encoding: 'utf8' });
    assert.deepEqual(JSON.parse(r.stdout).unregisteredTargets, ['Nowhere']); assert.equal(r.status, 1);
  } finally { rmSync(up, { recursive: true, force: true }); }
});
