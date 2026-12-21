// R111 / R111a (owner, 2 Dec 2026): the shipped build carries no "dendo" (any case) except the support email and the dendoadd.in
// domains, which wait for the owner. Usage: node scripts/check-brand.mjs [dist dir]  (exit 1 with every hit listed)
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
// Owner, 17 Dec 2026: the line "A Product of Dendo" is shown beside the logo. Exactly these words, nothing else with the name.
const ALLOW = [/A Product of Dendo/gi, /support@dendo\.store/gi, /[a-z0-9.-]*\.?dendoadd\.in/gi];
export function brandHits(dir) {
  const hits = [];
  const walk = d => { for (const e of readdirSync(d, { withFileTypes: true })) { const f = e.name, p = join(d, f); if (e.isDirectory()) { walk(p); continue; }      // the entry's own type: no second look at the path (CodeQL file race)
    if (/dendo/i.test(f)) hits.push(`${p}: file name`);
    if (!/\.(html|js|mjs|css|json|txt|xml|svg|webmanifest|map)$/i.test(f)) continue;
    let s = readFileSync(p, 'utf8'); for (const a of ALLOW) s = s.replace(a, '');
    const m = s.match(/.{0,40}dendo.{0,40}/gi); if (m) hits.push(...m.map(x => `${p}: …${x}…`)); } };
  walk(dir); return hits;
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const dir = process.argv[2] || 'dist';
  let h; try { h = brandHits(dir); } catch (e) { if (e.code !== 'ENOENT') throw e; console.error(`no ${dir}: build first`); process.exit(2); }
  if (h.length) { console.error(`R111: "dendo" in the build (${h.length}):\n` + h.slice(0, 50).join('\n')); process.exit(1); }
  console.log(`R111 brand check: ${dir} has no "dendo" outside the allow-list`);
}
