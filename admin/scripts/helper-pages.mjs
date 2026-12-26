// The panel's pages and plain setting names as the Find helper on the server knows them (backend/app/data/admin_pages.json). `npm run helper:pages` after a page is added or renamed.
// With --check it only says whether the file is up to date (test/helperPages.test.ts asks the same).
import { readFileSync, writeFileSync } from 'node:fs';
const { sectionOf, subOf } = await import('../src/adminSections.ts'); const { HELP, HIDDEN_PAGES } = await import('../src/nav.ts'); const { WORDS } = await import('../src/wayfinder.ts'); const { settingWords } = await import('../src/plainWords.ts');
const FILE = new URL('../../backend/app/data/admin_pages.json', import.meta.url);
export function pagesText() {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8'); const a = app.indexOf('export const PAGES = [');
  const rows = [...app.slice(a, app.indexOf('\n];', a)).matchAll(/^\s*\['([a-z0-9]+)',\s*'([^']+)'/gm)].filter(m => !HIDDEN_PAGES.includes(m[1]))
    .map(m => ({ key: m[1], name: m[2], help: HELP[m[1]] ?? '', section: sectionOf(m[1]), sub: subOf(m[1]), words: WORDS[m[1]] ?? '' }));
  const { label, help } = settingWords(); const names = [...new Set([...Object.keys(label), ...Object.keys(help)])].sort();
  return '{"pages": [\n' + rows.map(r => ' ' + JSON.stringify(r)).join(',\n') + '\n],\n"settings": {\n' + names.map(k => ` ${JSON.stringify(k)}: ${JSON.stringify([label[k] ?? '', help[k] ?? ''])}`).join(',\n') + '\n}}\n';
}
export const saved = () => { try { return readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n'); } catch { return ''; } };
if (process.argv[1]?.endsWith('helper-pages.mjs')) {
  if (process.argv.includes('--check')) { if (saved() !== pagesText()) { console.error('admin_pages.json is old: run npm run helper:pages'); process.exit(1); } }
  else { writeFileSync(FILE, pagesText()); console.log('admin_pages.json written'); }
}
