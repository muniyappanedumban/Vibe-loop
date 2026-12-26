// Every read of the panel (useApi<T>('/x'), api<T>('/x')) with the fields its page expects. backend/scripts/panel_reads.py asks the server for them.
// Usage: node scripts/panel-reads.mjs <folder of a typescript 5 or 6 package> > reads.json      (typescript 7 can't be asked about types from a script yet)
// A path holds \u0001 where the page puts in an id or a choice.
import { createRequire } from 'node:module'; import { dirname, join, relative, resolve } from 'node:path'; import { existsSync, readFileSync } from 'node:fs'; import { fileURLToPath } from 'node:url';
const root = join(dirname(fileURLToPath(import.meta.url)), '..'); const ts = createRequire(import.meta.url)(resolve(process.argv[2])); const F = ts.TypeFlags;
const cfg = ts.parseJsonConfigFileContent(ts.readConfigFile(['tsconfig.app.json', 'tsconfig.json'].map(f => join(root, f)).find(existsSync), f => readFileSync(f, 'utf8')).config, ts.sys, root);
const program = ts.createProgram(cfg.fileNames, { ...cfg.options, noEmit: true }); const ch = program.getTypeChecker(); const PLAIN = F.StringLike | F.NumberLike | F.BooleanLike;

/** {k: plain | any | list | record | object}; none: may be null, opt: may be left out. */
function shape(t, depth = 0, seen = []) {
  if (t.isUnion()) {
    const parts = t.types.filter(x => !(x.flags & (F.Null | F.Undefined)));
    const s = parts.length === 1 ? shape(parts[0], depth, seen) : { k: parts.every(x => x.flags & PLAIN) ? 'plain' : 'any' }; return parts.length < t.types.length ? { ...s, none: true } : s;
  }
  if (t.flags & PLAIN) return { k: 'plain' };
  if (t.flags & (F.Any | F.Unknown | F.Null | F.Undefined | F.Void) || depth > 5 || seen.includes(t) || t.getCallSignatures().length) return { k: 'any' };
  const down = x => shape(x, depth + 1, [...seen, t]);
  if (ch.isTupleType(t)) return { k: 'list' };
  if (ch.isArrayType(t)) return { k: 'list', of: down(ch.getTypeArguments(t)[0]) };
  const index = t.getStringIndexType(), props = ch.getPropertiesOfType(t);
  if (index && !props.length) return { k: 'record', of: down(index) };
  return { k: 'object', has: Object.fromEntries(props.map(p => [p.name, { ...down(ch.getTypeOfSymbol(p)), ...(p.flags & ts.SymbolFlags.Optional ? { opt: true } : {}) }])) };
}
/** What an expression can be: its text, each of a few fixed words ('sessions' | 'posts'), or \u0001. */
const words = e => { const t = ch.getTypeAtLocation(e), all = t.isUnion() ? t.types : [t]; return all.length < 9 && all.every(x => x.isStringLiteral()) ? all.map(x => x.value) : ['\u0001']; };
const join2 = (a, b) => a.flatMap(x => b.map(y => x + y)).slice(0, 40);
const paths = e => !e ? [] : ts.isStringLiteralLike(e) ? [e.text] : ts.isTemplateExpression(e) ? e.templateSpans.reduce((a, s) => join2(a, words(s.expression).map(w => w + s.literal.text)), [e.head.text])
  : ts.isConditionalExpression(e) ? [...paths(e.whenTrue), ...paths(e.whenFalse)] : ts.isParenthesizedExpression(e) ? paths(e.expression)
  : ts.isBinaryExpression(e) && e.operatorToken.kind === ts.SyntaxKind.PlusToken ? join2(paths(e.left), paths(e.right).length ? paths(e.right) : words(e.right)) : [];
/** api('/x', { method: 'POST' … }) writes; so may api('/x', options). Only reads are asked. */
const writes = (name, o) => name === 'api' && o && (!ts.isObjectLiteralExpression(o) || o.properties.some(p => p.name?.getText() === 'method' && !/GET/.test(p.initializer?.getText() ?? '')));

const out = [];
for (const sf of program.getSourceFiles()) if (!sf.isDeclarationFile && sf.fileName.includes('/src/')) (function walk(n) {
  if (ts.isCallExpression(n) && ts.isIdentifier(n.expression) && ['useApi', 'api'].includes(n.expression.text) && !writes(n.expression.text, n.arguments[1])) {
    const at = `admin/${relative(root, sf.fileName)}:${sf.getLineAndCharacterOfPosition(n.getStart()).line + 1}`, s = n.typeArguments ? shape(ch.getTypeFromTypeNode(n.typeArguments[0])) : { k: 'any' };
    for (const path of paths(n.arguments[0])) if (path.startsWith('/')) out.push({ at, path, shape: s });
  }
  ts.forEachChild(n, walk);
})(sf);
if (out.length < 300) { console.error(`only ${out.length} reads found: the panel reads another way now, so this script has to follow`); process.exit(1); }
console.log(JSON.stringify(out));
