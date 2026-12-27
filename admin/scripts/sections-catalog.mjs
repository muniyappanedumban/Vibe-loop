// Writes src/pages/sectionsCatalog.ts from the app's own pages: the sections of each page in the order people see them, their names, and which can be moved
// (they stand directly in the page; the others sit inside a card). Run after sections were added in the app: npm run -s sections:catalog
import ts from '../../mobile/node_modules/typescript/lib/typescript.js';
import { execSync } from 'node:child_process'; import { readFileSync, writeFileSync } from 'node:fs'; import { fileURLToPath } from 'node:url';
const APP = fileURLToPath(new URL('../../mobile/', import.meta.url)), OUT = fileURLToPath(new URL('../src/pages/sectionsCatalog.ts', import.meta.url));
const was = eval('(' + /SECTION_CATALOG[^=]*= (\{.*?\});/s.exec(readFileSync(OUT, 'utf8'))[1] + ')'), ids = {}, names = {}, moves = [];
for (const f of execSync('grep -rl "<CollapsibleSection" src', { cwd: APP, encoding: 'utf8' }).trim().split('\n').sort()) {
  const s = ts.createSourceFile(f, readFileSync(APP + f, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const attr = (o, n) => { const a = o.attributes.properties.find(p => p.name?.getText() === n)?.initializer; if (!a) return null; if (ts.isStringLiteral(a)) return a.text; const e = a.expression; return ts.isStringLiteral(e) ? e.text : ts.isCallExpression(e) && e.expression.getText() === '$t' && e.arguments[1] && ts.isStringLiteral(e.arguments[1]) ? e.arguments[1].text : null; };
  const walk = n => {
    if ((ts.isJsxOpeningElement(n) || ts.isJsxSelfClosingElement(n)) && n.tagName.getText() === 'CollapsibleSection') {
      const screen = attr(n, 'screen'), id = attr(n, 'id'), title = attr(n, 'title'); let p = ts.isJsxOpeningElement(n) ? n.parent.parent : n.parent; while (p && !ts.isJsxElement(p) && !ts.isFunctionDeclaration(p)) p = p.parent;
      if (screen && id) { const l = (ids[screen] ??= []); if (!l.includes(id)) l.push(id); if (title) names[`${screen}.${id}`] ??= title; if (ts.isJsxElement(p) && /^C?Screen$/.test(p.openingElement.tagName.getText()) && !moves.includes(`${screen}.${id}`)) moves.push(`${screen}.${id}`); }
    }
    ts.forEachChild(n, walk);
  }; walk(s);
}
for (const [k, l] of Object.entries(was)) for (const id of l) if (!(ids[k] ??= []).includes(id)) ids[k].push(id);      // made while the app runs: named by hand once, kept
const sorted = o => Object.fromEntries(Object.entries(o).sort(([a], [b]) => (a < b ? -1 : 1)));
writeFileSync(OUT, `// Sections of the app's pages, in the order people see them. Written by scripts/sections-catalog.mjs (npm run -s sections:catalog), never by hand.
export const SECTION_CATALOG: Record<string, string[]> = ${JSON.stringify(sorted(ids))};
export const SECTION_NAMES: Record<string, string> = ${JSON.stringify(sorted(names))};
/** These stand directly in their page, so staff can move them and put their own sections between them. */
export const SECTION_MOVES: string[] = ${JSON.stringify(moves.sort())};
`);
console.log(`${Object.keys(ids).length} pages, ${Object.values(ids).flat().length} sections, ${moves.length} can be moved`);
