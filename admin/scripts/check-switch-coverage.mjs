// Fails when a feature/screen the server knows would have no control in the admin, or would read ON while it is OFF.
// Runs the REAL FEATURE_KEYS / SCREEN_KEYS / syncDefaults code from App.tsx against a server that knows brand-new keys,
// and checks both switch pages still render from those lists. No browser, database or dependency: node scripts/check-switch-coverage.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url'; import { stripTypeScriptTypes } from 'node:module';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../src'); const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const app = read('App.tsx'), all = read('pages/UserAppSettings.tsx'); const bad = [];
const grab = (re, what) => { const m = app.match(re); if (!m) { bad.push(`App.tsx: ${what} not found (renamed?) — update this check`); return ''; } return m[0]; };
const code = [grab(/const FEATURE_KEYS: string\[\] = \[[\s\S]*?\];/, 'FEATURE_KEYS'), grab(/const SCREEN_KEYS: string\[\] = \[[\s\S]*?\];/, 'SCREEN_KEYS'),
  'const CFG_DEFAULTS: any = { features: Object.fromEntries(FEATURE_KEYS.map(k => [k, true])), screens: {}, limits: {}, fees: {} };',
  grab(/type Defaults = \{[^\n]*\};/, 'type Defaults'), grab(/function syncDefaults\([\s\S]*?\n\}/, 'syncDefaults')].join('\n');
if (!bad.length) {
  const { f, s, d, n } = new Function(stripTypeScriptTypes(code) + `
    const srv = { features: { zzNewOff: false, zzNewOn: true, calls: false }, screens: { ZzNew: false }, limits: { zzLimit: 7 }, fees: {} };
    syncDefaults(srv); const n = FEATURE_KEYS.length; syncDefaults(srv); return { f: FEATURE_KEYS, s: SCREEN_KEYS, d: CFG_DEFAULTS, n };`)();
  if (!f.includes('zzNewOff') || !f.includes('zzNewOn')) bad.push('a new server feature gets no control');
  if (!s.includes('ZzNew')) bad.push('a new server screen gets no control');
  if (d.features.zzNewOff !== false || d.features.calls !== false) bad.push('a feature the server has OFF would read ON');
  if (d.limits.zzLimit !== 7) bad.push('a new server limit gets no dial');
  if (f.length !== n || new Set(f).size !== f.length) bad.push('duplicate controls');
}
const body = (src, name) => { const i = src.indexOf(`function ${name}(`); if (i < 0) { bad.push(`${name} not found (renamed?) — update this check`); return ''; } const j = src.indexOf('\n}\n', i); return src.slice(i, j); };
const ed = body(app, 'useLayerEditor');
if (!/useApi<Defaults>\('\/admin\/config\/defaults'\)/.test(ed) || !/syncDefaults\(defs\.data\)/.test(ed) || !/rs: \[[^\]]*defsRes\]/.test(ed)) bad.push('useLayerEditor no longer loads the server defaults before the pages draw');
if (!/FEATURE_KEYS\.map\(/.test(body(app, 'LimitsPage'))) bad.push('Feature Dials no longer lists every feature');
if (!/Object\.keys\(e\.eff\.limits\)/.test(body(app, 'LimitsPage'))) bad.push('Feature Dials no longer lists every limit');
const sw = body(all, 'AllSwitchesPage'); if (!/FEATURE_KEYS[^\n]*\.map\(/.test(sw) || !/SCREEN_KEYS[^\n]*\.map\(/.test(sw)) bad.push('All Switches no longer lists every feature and screen');
if (bad.length) { console.error('switch coverage FAILED\n- ' + bad.join('\n- ')); process.exit(1); }
console.log('switch coverage OK');
