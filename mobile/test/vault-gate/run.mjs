// node test/vault-gate/run.mjs   needs no package of its own: react and zustand from mobile, rolldown and playwright (with its Chromium) from admin.
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
const here = path.dirname(fileURLToPath(import.meta.url)); const mobile = path.resolve(here, '../..'); const admin = path.resolve(process.env.ADMIN_DIR ?? path.join(mobile, '../admin'));
const tool = async n => { const r = createRequire(path.join(admin, 'x.js')); const m = await import(pathToFileURL(r.resolve(n)).href); return m.rolldown || m.chromium ? m : m.default; };
const { rolldown } = await tool('rolldown'); const { chromium } = await tool('playwright');
const stub = path.join(here, 'stubs.tsx'); const rn = path.join(here, 'rn.tsx');
const map = [[/^react-native$/, rn], [/(^|\/)useChat$/, stub], [/lib\/(api|config)$/, stub], [/^\.\/config$/, stub], [/\/api$/, stub], [/(^|\/)theme$/, stub], [/^\.\/ui$/, stub], [/ChatIcon$/, stub], [/\/(Blueprint|UI|Icon|tokens)$/, stub], [/RouteGuard$/, stub], [/MenuHost$/, stub], [/\/HushLock$/, stub], [/(^|\/)e2ee$/, stub], [/^@react-native-async-storage/, stub], [/^expo-(secure-store|local-authentication)$/, stub]];
const out = mkdtempSync(path.join(tmpdir(), 'vault-gate-')); let code = 1; let b;
try {
  const r = await rolldown({ tsconfig: false, input: path.join(here, 'main.tsx'), platform: 'browser', transform: { define: { 'process.env.NODE_ENV': '"production"' } }, plugins: [{ name: 'map', resolveId(id) { for (const [re, t] of map) if (re.test(id)) return t; return null; } }] });
  await r.write({ file: path.join(out, 'out.js'), format: 'iife', codeSplitting: false });
  b = await chromium.launch(process.env.PW_CHANNEL ? { channel: process.env.PW_CHANNEL } : {}); const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message)); await p.route(/^https?:/, x => x.abort());
  await p.setContent('<div id="r"></div><pre id="o"></pre>'); await p.addScriptTag({ content: readFileSync(path.join(out, 'out.js'), 'utf8') });
  const done = await p.waitForFunction(() => document.getElementById('o').textContent.endsWith('DONE'), null, { timeout: 90_000 }).then(() => true, () => false);
  const t = await p.textContent('#o'); console.log(t); if (errs.length) console.log('PAGE ERRORS', errs);
  const pass = (t.match(/^PASS /gm) ?? []).length; const fail = (t.match(/^FAIL /gm) ?? []).length; console.log(`${pass} passed, ${fail} failed`);
  code = done && !errs.length && !fail && pass > 0 ? 0 : 1;
} finally { await b?.close(); rmSync(out, { recursive: true, force: true }); }
process.exit(code);
