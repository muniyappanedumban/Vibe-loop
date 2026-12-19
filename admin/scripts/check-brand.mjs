// R111 (owner): the admin build must not carry the retired company name. Runs at the end of `npm run build` over dist/ (contents and
// file names). Allowed only: the staging domains (dendoadd.in) and the support address (dendo.store), until the owner moves them.
import { readdirSync, readFileSync, statSync, existsSync } from 'node:fs';
import { join } from 'node:path';
// Owner, 17 Dec 2026: the website's line "A Product of Dendo" is named on the Websites page. Exactly these words.
const ALLOW = /A Product of Dendo|dendoadd\.in|dendo\.store/gi, BAD = /dendo/i;
const walk = d => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? walk(p) : [p]; });
if (!existsSync('dist')) { console.error('check-brand: no dist/ (run vite build first)'); process.exit(1); }
const hits = [];
for (const f of walk('dist')) {
  if (BAD.test(f.replace(ALLOW, ''))) hits.push(f + ' (file name)');
  if (/\.(js|css|html|json|svg|txt|webmanifest|map)$/.test(f) && BAD.test(readFileSync(f, 'utf8').replace(ALLOW, ''))) hits.push(f);
}
if (hits.length) { console.error('check-brand: the retired name is in the admin build:\n  ' + hits.join('\n  ')); process.exit(1); }
console.log('check-brand: admin build clean');
