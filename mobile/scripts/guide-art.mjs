// After a change in src/shop/guideArt.ts: node --no-warnings scripts/guide-art.mjs   (from mobile/; needs playwright of ../admin and Chrome)
// Writes the same drawings for the server's film (backend/app/shop_guide_film.py): one picture for each thing, and the scenes. test/shopGuides.test.ts says when it was forgotten.
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { mkdirSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
const { P, FILMS, sceneOf, xmlOf } = await import('../src/shop/guideArt.ts');
const { chromium } = createRequire(process.env.PLAYWRIGHT_FROM ?? new URL('../../admin/package.json', import.meta.url))('playwright');
const out = new URL('../../backend/app/assets/guides/', import.meta.url); mkdirSync(out, { recursive: true }); for (const f of readdirSync(out)) rmSync(new URL(f, out));
const b = await chromium.launch({ channel: 'chrome' }), p = await b.newPage({ viewport: { width: 400, height: 400 } });
for (const n of Object.keys(P)) { await p.setContent(`<body style="margin:0;background:transparent"><div style="width:400px;height:400px">${xmlOf(n)}</div>`); await p.screenshot({ path: new URL(`${n}.png`, out).pathname, omitBackground: true }); }
await b.close();
const films = Object.fromEntries([...Object.entries(FILMS), ['', [[], []]]].map(([k, s]) => [k, s.map((_, i) => ({ bg: sceneOf(k, i, 'do').bg, not: sceneOf(k, i, 'not').bg, layers: sceneOf(k, i, 'say').layers }))]));
writeFileSync(new URL('films.json', out), JSON.stringify({ made: createHash('sha256').update(JSON.stringify([P, FILMS])).digest('hex').slice(0, 16), films, do: sceneOf('', 0, 'do').layers.at(-1), no: sceneOf('', 0, 'not').layers.at(-1) }) + '\n');
