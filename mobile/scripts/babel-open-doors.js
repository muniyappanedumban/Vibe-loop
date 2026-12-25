// Owner 16 Dec: what admin switches off disappears from the app, its buttons too, on every screen, without editing each screen.
// A button whose press only opens a page, <Btn onPress={() => navigation.navigate('Blog')} />, is drawn through globalThis.__door
// (components/Gate.tsx): nothing is drawn when that page is off. Without __door, or with features.hideOffButtons off, all is as before.
// Only the press that ends in ONE navigate with a page name (or a row of a menu list: x.route). With parameters ("open this post") only buttons, rows and
// chips go, never a card with somebody's content. A press that chooses between pages, or does more than close and open, is left alone.
const BUTTON = /(Btn|Button|Row|Chip|Link|Pill)$/;
const FROM_LIST = /^(route|to|open|opens)$/;      // a menu row: navigate(x.route), navigate(x.to)
const CLOSERS = /^(close|onClose|done|onDone|dismiss|hide)$|^set[A-Z]/;
module.exports = function openDoors({ types: t }) {
  const ours = state => { const f = state.filename || ''; return /\/src\/.*\.tsx$/.test(f) && !/\/node_modules\//.test(f) && !/\/components\/Gate\.tsx$/.test(f); };
  const isGo = c => t.isCallExpression(c) && ((t.isMemberExpression(c.callee) && !c.callee.computed && t.isIdentifier(c.callee.property, { name: 'navigate' })) || t.isIdentifier(c.callee, { name: 'navigate' }));
  const isClose = c => t.isCallExpression(c) && t.isIdentifier(c.callee) && CLOSERS.test(c.callee.name);
  const bare = e => t.isTSNonNullExpression(e) || t.isTSAsExpression(e) ? bare(e.expression) : e;
  const plain = e => t.isIdentifier(e) || (t.isMemberExpression(e) && !e.computed && plain(bare(e.object)));
  const go = fn => {
    if (t.isConditionalExpression(fn) && t.isIdentifier(fn.alternate, { name: 'undefined' })) return go(fn.consequent);
    if (!t.isArrowFunctionExpression(fn) || fn.async) return null;
    if (isGo(fn.body)) return fn.body;
    if (!t.isBlockStatement(fn.body)) return null;
    const only = fn.body.body.length === 1 && t.isTryStatement(fn.body.body[0]) ? fn.body.body[0].block : fn.body;
    const xs = only.body.map(s => t.isExpressionStatement(s) ? s.expression : null); if (!xs.length || xs.some(x => !x)) return null;
    const gos = xs.filter(isGo); return gos.length === 1 && xs.every(x => isGo(x) || isClose(x)) ? gos[0] : null;
  };
  // onPress={go('Blog')}, with const go = (r, p) => () => navigation.navigate(r, p) above it: the same button written shorter (26 Dec: 76 rows were missed)
  const short = (c, scope) => {
    if (t.isConditionalExpression(c) && t.isIdentifier(c.alternate, { name: 'undefined' })) return short(c.consequent, scope);
    if (!t.isCallExpression(c) || !t.isIdentifier(c.callee) || !t.isStringLiteral(c.arguments[0])) return null;
    const b = scope.getBinding(c.callee.name), f = b && t.isVariableDeclarator(b.path.node) ? b.path.node.init : null; if (!t.isArrowFunctionExpression(f) || !t.isIdentifier(f.params[0])) return null;
    const to = go(f.body); return to && t.isIdentifier(to.arguments[0], { name: f.params[0].name }) ? c : null;
  };
  return { name: 'vibeloop-open-doors', visitor: { JSXElement: { exit(p, state) {
    const n = p.node, o = n.openingElement; if (n.__door || !ours(state) || !t.isJSXIdentifier(o.name)) return; n.__door = true;
    const press = o.attributes.filter(a => t.isJSXAttribute(a) && a.name.name === 'onPress'); if (press.length !== 1 || !t.isJSXExpressionContainer(press[0].value)) return;
    const fn = press[0].value.expression, full = go(fn), c = full || short(fn, p.scope); if (!c || !c.arguments.length) return;
    const a = bare(c.arguments[0]), list = t.isMemberExpression(a) && !a.computed && FROM_LIST.test(a.property.name) && plain(bare(a.object));
    if (c.arguments.length > 1 && !BUTTON.test(o.name.name) && !(list && !/Card$/.test(o.name.name))) return;
    const own = !!full && (t.isConditionalExpression(fn) ? fn.consequent : fn).params.length > 0;
    const name = t.isStringLiteral(a) ? t.cloneNode(a) : list && !own ? t.cloneNode(a) : null; if (!name) return;
    const door = () => t.memberExpression(t.identifier('globalThis'), t.identifier('__door'));
    const e = t.conditionalExpression(t.logicalExpression('&&', door(), t.unaryExpression('!', t.callExpression(door(), [t.arrowFunctionExpression([], name)]))), t.nullLiteral(), n);
    p.replaceWith(t.isJSXElement(p.parent) || t.isJSXFragment(p.parent) ? t.jsxExpressionContainer(e) : e);
  } } } };
};
