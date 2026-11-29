// Every key the admin writes with kvPut must be read by the server (or, declared below, by the admin itself): a switch that nothing reads must not look like one.
//   node scripts/check-readers.mjs            exit 1 on a write without a reader
//   node scripts/check-readers.mjs --self-test plants writes that must be found, and one that must not
import fs from 'node:fs'; import path from 'node:path';
const ROOT = path.resolve(import.meta.dirname, '..');
const walk = (d, re) => fs.readdirSync(d, { recursive: true }).filter(f => re.test(f)).map(f => path.join(d, f));
/** Read by the admin itself: where, and the words that prove it. */
const ADMIN_READS = { 'settings/moderation': { file: 'src/App.tsx', needs: /r\.data\?\.moderation\?\.reasons/, why: 'reason codes of the reports page' } };
export function serverReads(py) {
  const kv = new Set(), kill = new Set();
  for (const s of py) {
    for (const m of s.matchAll(/\bKV\s*,\s*\(\s*["'](\w+)["']\s*,\s*["']?([\w.]+)["']?/g)) { kv.add(m[1]); if (m[1] === 'kill') kill.add(m[2]); }
    for (const m of s.matchAll(/\bKV\.ns\s*==\s*["'](\w+)["']/g)) kv.add(m[1]);
    for (const m of s.matchAll(/\bkill_on\(\s*\w+\s*,\s*["'](\w+)["']/g)) { kv.add('kill'); kill.add(m[1]); }
    const f = s.indexOf('def kill_for('); if (f >= 0) for (const m of s.slice(f, s.indexOf('\n\n', f)).matchAll(/return\s+["'](\w+)["']/g)) kill.add(m[1]);
  }
  return { kv, kill };
}
/** The calls, with balanced brackets, so a nested call or object doesn't cut an argument short. */
export function writes(src) {
  const out = []; let i = -1;
  while ((i = src.indexOf('kvPut(', i + 1)) >= 0) {
    if (/const\s+$/.test(src.slice(Math.max(0, i - 8), i))) continue;
    const args = []; let d = 0, cur = '', j = i + 5;
    for (; j < src.length; j++) { const c = src[j]; if ('([{'.includes(c)) { d++; if (d === 1) continue; } if (')]}'.includes(c)) { d--; if (!d) break; } if (c === ',' && d === 1) { args.push(cur.trim()); cur = ''; } else cur += c; }
    args.push(cur.trim()); out.push({ ns: args[0], key: args[1], line: src.slice(0, i).split('\n').length, at: i });
  }
  return out;
}
const lit = e => /^'([^']*)'$/.exec(e ?? '')?.[1];
export function check(files, py, adminSrc) {
  const bad = []; const { kv, kill } = serverReads(py); let n = 0;
  const killKeys = new Set();
  for (const [name, src] of files) {
    for (const m of src.matchAll(/\{ key: '([\w.]+)'[^}]*\bkill: true/g)) killKeys.add(m[1]);
    const excl = /const kills = [^\n]*f\.key !== '(\w+)'/.exec(src)?.[1]; if (excl) killKeys.add('-' + excl);
    for (const m of src.matchAll(/const KILLS[^=]*=\s*\[([\s\S]*?)\];/g)) for (const k of m[1].matchAll(/\['(\w+)'/g)) killKeys.add(k[1]);
    for (const w of writes(src)) {
      n++; const ns = lit(w.ns); const at = `${name}:${w.line}`;
      if (!ns) { bad.push(`${at} kvPut with a namespace that isn't written out (${w.ns}): write it out`); continue; }
      const key = lit(w.key); const own = key && ADMIN_READS[`${ns}/${key}`];
      if (own) { if (!own.needs.test(adminSrc)) bad.push(`${at} ${ns}/${key}: the admin doesn't read it any more (${own.why})`); continue; }
      if (!kv.has(ns)) { bad.push(`${at} ${ns}/${key ?? w.key}: no code on the server reads "${ns}"`); continue; }
      if (ns === 'kill' && key && !kill.has(key)) bad.push(`${at} kill/${key}: no code on the server reads it`);
    }
    for (const m of src.matchAll(/api(?:<[^>]*>)?\(\s*[`']\/admin\/kv\/[^`']*[`']\s*,\s*\{\s*method: 'PUT'/g)) if (!/const kvPut/.test(src.slice(Math.max(0, m.index - 80), m.index))) bad.push(`${name}:${src.slice(0, m.index).split('\n').length} writes /admin/kv without kvPut`);
  }
  for (const k of killKeys) if (!k.startsWith('-') && !killKeys.has('-' + k) && !kill.has(k)) bad.push(`kill/${k} is offered as a switch and no code on the server reads it`);
  return { bad, n, kills: [...killKeys].filter(k => !k.startsWith('-') && !killKeys.has('-' + k)) };
}
const py = walk(path.join(ROOT, '../backend/app'), /\.py$/).map(f => fs.readFileSync(f, 'utf8'));
const files = walk(path.join(ROOT, 'src'), /\.tsx?$/).map(f => [path.relative(ROOT, f), fs.readFileSync(f, 'utf8')]);
const app = files.find(f => f[0] === 'src/App.tsx')[1];
if (process.argv.includes('--self-test')) {
  let fail = 0, ran = 0; const t = (name, want, src, p = py, a = app) => { ran++; const r = check([...files, ['planted.tsx', src]], p, a); const got = r.bad.length > 0; if (got !== want) { fail++; console.log('FAIL', name, r.bad); } else console.log('ok  ', name); };
  t('nothing planted', false, ''); t('a namespace nobody reads', true, "kvPut('flag', 'x', { on: true })"); t('settings beside the reason codes', true, "kvPut('settings', 'privacy', { a: f(1, 2) })");
  t('a namespace in a variable', true, "kvPut(ns, 'x', {})"); t('a kill switch nobody reads', true, "kvPut('kill', 'ai_generation', { on: true })"); t('one that is read', false, "kvPut('kill', 'payouts', { on: true })");
  t('a kill switch offered in a list', true, "const KILLS: [string][] = [['warp', 'Warp']];"); t('one offered among the flags', true, "x = [{ key: 'warp', label: 'Kill: warp', on: false, kill: true }]");
  t('a write past kvPut', true, "api('/admin/kv/flag/x', { method: 'PUT', body: {} })"); t('a nested call as the key', true, "kvPut('feature', g('a', 'b'), { on: 1 })"); t('reserved', false, "kvPut('reserved', v, { on: true })");
  t('the server stops reading payouts', true, '', py.map(s => s.replaceAll('("kill", "payouts")', '("kill", "gone")'))); t('the server stops reading reserved', true, '', py.map(s => s.replaceAll('"reserved"', '"gone"'))); t('the reports page stops reading the codes', true, '', py, app.replaceAll('r.data?.moderation?.reasons', 'null'));
  console.log(`${ran} self-tests, ${fail} failed`); process.exit(fail || ran !== 14 ? 1 : 0);
}
const r = check(files, py, app); r.bad.forEach(b => console.log('NO READER', b)); console.log(`${r.n} writes and ${r.kills.length} kill switches (${r.kills.join(', ')}) checked, ${r.bad.length} without a reader`);
process.exit(r.bad.length || r.n < 5 ? 1 : 0);
