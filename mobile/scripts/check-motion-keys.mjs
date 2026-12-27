// QA gate for the owner-approved 266-place motion plan (vibeloop6).
//   node scripts/check-motion-keys.mjs            fail if any useMotion('…') / useMotionArt('…') key is NOT in the catalogue
//   node scripts/check-motion-keys.mjs --strict   also fail while any catalogue key is not used anywhere (run once all lanes land)
// Also checks the switch rules on a copy of motionAllowed(): Reduce Motion, master, area and place switches turn places off.
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url)); const src = path.resolve(here, '../src');
const CAT = JSON.parse(fs.readFileSync(path.join(src, 'lib/motionCatalogue.json'), 'utf8'));
const KEYS = new Set(CAT.map(r => r.key)); const strict = process.argv.includes('--strict');
const used = new Map(); const bad = [];
const walk = d => fs.readdirSync(d, { withFileTypes: true }).forEach(e => {
  const p = path.join(d, e.name); if (e.isDirectory()) return walk(p); if (!/\.tsx?$/.test(e.name)) return;
  const rel = path.relative(src, p); if (rel === path.join('lib', 'motion.tsx')) return; const s = fs.readFileSync(p, 'utf8');
  for (const m of s.matchAll(/useMotion(?:Art)?\(\s*['"]([^'"]+)['"]/g)) { (used.get(m[1]) ?? used.set(m[1], []).get(m[1])).push(rel); if (!KEYS.has(m[1])) bad.push(`${rel}: unknown motion key '${m[1]}'`); }
  for (const m of s.matchAll(/motionKey=\{?\s*['"]([^'"]+)['"]/g)) { (used.get(m[1]) ?? used.set(m[1], []).get(m[1])).push(rel); if (!KEYS.has(m[1])) bad.push(`${rel}: unknown motion key '${m[1]}'`); }
  // Maps of keys (lib/pageMotion.ts PAGE_MOTION): every value is a catalogue key, checked here; the hook then takes a key from the map.
  for (const m of s.matchAll(/PAGE_MOTION[^=]*=\s*\{([\s\S]*?)\};/g)) for (const k of m[1].matchAll(/:\s*['"]([^'"]+)['"]/g)) { (used.get(k[1]) ?? used.set(k[1], []).get(k[1])).push(rel); if (!KEYS.has(k[1])) bad.push(`${rel}: unknown motion key '${k[1]}'`); }
  // EmptyArt.tsx forwards its k prop (the empty-state art): the callers' literal keys are checked here.
  for (const m of s.matchAll(/<EmptyArt\s[^>]*?\bk=\{?\s*['"]([^'"]+)['"]/g)) { (used.get(m[1]) ?? used.set(m[1], []).get(m[1])).push(rel); if (!KEYS.has(m[1])) bad.push(`${rel}: unknown motion key '${m[1]}'`); }
  // MomentArt.tsx forwards its motionKey prop like MotionArt.tsx (the callers' literal keys are checked above); pageMotion.ts takes its keys from the checked map.
  if (!rel.endsWith('motionKit.tsx') && !rel.endsWith('MotionArt.tsx') && !rel.endsWith('MomentArt.tsx') && !rel.endsWith('EmptyArt.tsx') && !rel.endsWith('motionEvent.tsx') && !rel.endsWith('effectsKit.tsx') && !rel.endsWith('pageMotion.ts') && /useMotion\(\s*[^'")\s]/.test(s)) bad.push(`${rel}: useMotion() must take a string literal key (so this gate can check it)`);
});
walk(src);
// switch rules — same logic as lib/motion.tsx motionAllowed()
const ROWS = Object.fromEntries(CAT.map(r => [r.key, r]));
function allowed(cfg, key, reduced) { const r = ROWS[key]; if (!r || reduced) return false; const mod = key.startsWith('hush.') ? 'chat' : 'social';
  if (cfg?.theme?.[mod]?.motion?.enabled === false) return false; const m = cfg?.motion ?? {}; if (m.areas?.[r.area] === false) return false;
  const p = m.places?.[key]; return typeof p === 'boolean' ? p : r.default; }
const lib = fs.readFileSync(path.join(src, 'lib/motion.tsx'), 'utf8') + fs.readFileSync(path.join(src, 'lib/motionAllow.ts'), 'utf8');   // the switch body lives in motionAllow.ts (R114)
for (const frag of ["if (!r || reduced) return false", "motion?.enabled === false", "m.areas?.[r.area] === false", "typeof p === 'boolean' ? p : r.default"])
  if (!lib.includes(frag)) bad.push(`lib/motion.tsx: motionAllowed() changed — update this gate (missing: ${frag})`);
const on = CAT.find(r => r.default); const k = on.key; const mod = k.startsWith('hush.') ? 'chat' : 'social';
const cases = [[allowed({}, k, true), false, 'Reduce Motion'], [allowed({ theme: { [mod]: { motion: { enabled: false } } } }, k, false), false, 'master off'],
  [allowed({ motion: { areas: { [on.area]: false } } }, k, false), false, 'area off'], [allowed({ motion: { places: { [k]: false } } }, k, false), false, 'place off'],
  [allowed({}, k, false), true, 'default on'], [allowed({}, 'not.a.key', false), false, 'unknown key']];
for (const [got, want, what] of cases) if (got !== want) bad.push(`switch rule '${what}' gave ${got}, expected ${want}`);
const unused = [...KEYS].filter(x => !used.has(x));
console.log(`motion keys: ${KEYS.size} in catalogue · ${used.size} used · ${unused.length} not used yet`);
if (strict && unused.length) bad.push(`${unused.length} catalogue keys not used yet: ${unused.slice(0, 15).join(', ')}${unused.length > 15 ? ' …' : ''}`);
if (bad.length) { console.error(bad.join('\n')); process.exit(1); }
console.log('motion gate OK');
