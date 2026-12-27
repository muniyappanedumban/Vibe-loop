// The web app opens fast on a slow network: a page's code is fetched when the page is first opened, not before the first screen (PERF-1).
// Web only, and only while the site is built; the phone app keeps everything in one file as before. Nothing changes in the source files:
//   import { Trips } from './src/screens/Trips'   ->   const Trips = lazyPage(() => import('./src/screens/Trips'), 'Trips')
// Done only when every use of every name of that import is a place where a component is drawn or registered. One other use (a function that is
// called, a value that is read) and the import stays as it was. src/lib/lazyPage.tsx draws the page, says when it can't come, and offers "Try again".
const path = require('path'), fs = require('fs');
const REGISTER = /\/(App\.tsx|src\/screens\/extras\/index\.ts)$/;      // the lists of pages
const WRAP = /^(needs|gate|bySide|withElder)$/;
// Never apart: what stands around every page (bars, gates, locks, dialogs, the frame of its sections)
const CORE = /^src\/(components\/(Gate|UI|OwnSections|PageGuard|Icon|Dialog|SystemStates|LaunchSplash|SideGate|HushLock|VaultGate|ConsentGate|Fx|Mark|Avatar|ModuleSwitch|FlashHost)\.tsx|navigation\/|theme\/|lib\/|chat\/FarRow\.tsx$)/;      // and what stands around every message (FarRow)
const APART = /^src\/(screens|shop|learn|ads|lift|own|chat\/screens|engines|components\/engines)\/|^src\/(components|chat)\/[A-Z]\w+\.tsx$/;      // engines (27 Dec): 780 KB of them stood in the first file of the web app, drawn by App.tsx; apart they come when their page opens
const NO_NOTIFY = /\/src\/(chat\/importantDigest|lib\/(myDayReminders|styleWeekly|appPin|push))\.ts$/;      // never notify in a browser: src/lib/notifyNone.ts
const EXT = ['.web.tsx', '.web.ts', '.tsx', '.ts'];

/** The file an import means, as src/…, when it may come later; else null. */
function target(file, root, source) {
  if (!source.startsWith('.')) return null;
  const b = path.resolve(path.dirname(file), source); const hit = EXT.map(e => b + e).find(f => fs.existsSync(f)); if (!hit) return null;
  const rel = path.relative(root, hit).split(path.sep).join('/');
  return APART.test(rel) && !CORE.test(rel) && !REGISTER.test('/' + rel) ? rel : null;
}

module.exports = function lazyPages({ types: t }, opts = {}) {
  const root = path.resolve(__dirname, '..');
  const drawn = (p, list) => {      // p: the path of a use
    let q = p; if (q.parentPath.isMemberExpression() && q.key === 'object' && !q.parent.computed) q = q.parentPath;      // NS.Page
    const u = q.parentPath; if (!list) return false;
    if (u.isObjectProperty() && q.key === 'value') return true;
    if (u.isJSXExpressionContainer() && u.parentPath.isJSXAttribute() && u.parentPath.node.name.name === 'component') return true;      // <Stack.Screen component={Page}>
    return u.isCallExpression() && q.listKey === 'arguments' && t.isIdentifier(u.node.callee) && WRAP.test(u.node.callee.name);
  };
  const safe = (b, ns, list) => b.constantViolations.length === 0 && b.referencePaths.length > 0 && b.referencePaths.every(p => {
    if (p.isJSXIdentifier()) { const u = p.parentPath; if (ns) return u.isJSXMemberExpression() && (u.parentPath.isJSXOpeningElement() || u.parentPath.isJSXClosingElement()); return u.isJSXClosingElement() || (u.isJSXOpeningElement() && !u.node.attributes.some(a => a.type === 'JSXAttribute' && a.name.name === 'ref')); }
    return (!ns || p.parentPath.isMemberExpression()) && drawn(p, list);
  });
  // Drawn by App() itself, beside the pages (the player, notices, the call): a piece, never a page. As a page each of them took a share of the window while it came, and a slow line showed a pile of wheels.
  const inApp = p => { const f = p.findParent(q => q.isFunctionDeclaration()); return !!f && f.node.id?.name === 'App'; };
  // The bars, the tour and the place for a notice stand beside a page too, drawn by a small function of App: without them the page is still whole, with their "didn't load" it shared the window.
  const PIECE = /\/(ChatTabBar|HushTabBar|Tour|PromoSlot)$/;
  const beside = b => b.referencePaths.every(p => p.isJSXIdentifier() && inApp(p));
  return { name: 'vibeloop-lazy-pages', visitor: { Program: { enter(prog, state) {      // enter: before JSX and imports are rewritten by the preset
    const file = (state.filename || '').split(path.sep).join('/'); if (!file.startsWith(root.split(path.sep).join('/') + '/') || /\/node_modules\//.test(file) || /\/src\/lib\/lazyPage\.tsx$/.test(file)) return;
    const list = REGISTER.test(file), part = !list && !/\/src\/(chat\/CallHost|components\/Gate)\.tsx$/.test(file), made = [];      // part: a piece of a page. The call above all pages is a page of its own
    let use = null;
    for (const d of prog.get('body')) {
      if (!d.isImportDeclaration() || d.node.importKind === 'type') continue;
      if (d.node.source.value === 'expo-notifications' && NO_NOTIFY.test(file)) { d.node.source = t.stringLiteral(/\/chat\//.test(file) ? '../lib/notifyNone' : './notifyNone'); continue; }
      const specs = d.get('specifiers').filter(s => s.node.importKind !== 'type'); if (!specs.length) continue;
      const to = target(file, root, d.node.source.value); if (!to) continue;
      const all = specs.map(s => { const b = prog.scope.getBinding(s.node.local.name); const group = list && !s.isImportNamespaceSpecifier() && !!b && b.referencePaths.length > 0 && b.referencePaths.every(p => p.parentPath.isMemberExpression() && p.key === 'object');      // adsScreens.AdsMore: an object of pages
        return { s, name: s.node.local.name, ns: s.isImportNamespaceSpecifier() || group, pre: group ? s.node.imported.name + '.' : '', b }; });
      const live = all.filter(x => x.b && x.b.referencePaths.length); if (!live.length || !live.every(x => safe(x.b, x.ns, list))) continue;      // a name used only as a type has no use here
      if (opts.seen) { opts.seen(file, to); continue; }
      use = use || prog.scope.generateUidIdentifier('lazyPage');
      const load = () => t.arrowFunctionExpression([], t.callExpression(t.import(), [t.stringLiteral(d.node.source.value)]));
      const one = (name, inline) => t.callExpression(t.cloneNode(use), [load(), t.stringLiteral(name), t.booleanLiteral(inline)]);
      for (const x of live) {
        if (!x.ns) { made.push(t.variableDeclaration('const', [t.variableDeclarator(t.identifier(x.name), one(x.s.isImportDefaultSpecifier() ? 'default' : x.s.node.imported.name, part || PIECE.test(d.node.source.value) || beside(x.b)))])); continue; }
        const names = [...new Set(x.b.referencePaths.map(p => p.parent.property.name))];
        made.push(t.variableDeclaration('const', [t.variableDeclarator(t.identifier(x.name), t.objectExpression(names.map(n => t.objectProperty(t.identifier(n), one(x.pre + n, part)))))]));
      }
      d.remove();
    }
    if (!made.length) return;
    const from = path.relative(path.dirname(file), root + '/src/lib/lazyPage').split(path.sep).join('/');
    const imp = t.importDeclaration([t.importSpecifier(t.cloneNode(use), t.identifier('lazyPage'))], t.stringLiteral(from.startsWith('.') ? from : './' + from));
    prog.unshiftContainer('body', [imp, ...made]); prog.scope.crawl();      // first in the file: the lists below are filled while the file runs
  } } } };
};
