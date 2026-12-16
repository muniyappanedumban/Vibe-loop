// Owner 16 Dec: what admin switches off disappears from the app, its buttons too, on every screen, without editing each screen.
// A button whose press only opens a page, <Btn onPress={() => navigation.navigate('Blog')} />, is drawn through globalThis.__door
// (components/Gate.tsx): nothing is drawn when that page is off. Without __door, or with features.hideOffButtons off, all is as before.
// Only the press that ends in ONE navigate with a page name (or x.route). With parameters ("open this post") only buttons, rows and
// chips go, never a card with somebody's content. A press that chooses between pages, or does more than close and open, is left alone.
const BUTTON = /(Btn|Button|Row|Chip|Link|Pill)$/;
const CLOSERS = /^(close|onClose|done|onDone|dismiss|hide)$|^set[A-Z]/;
module.exports = function openDoors({ types: t }) {
  const ours = state => { const f = state.filename || ''; return /\/src\/.*\.tsx$/.test(f) && !/\/node_modules\//.test(f) && !/\/components\/Gate\.tsx$/.test(f); };
  const isGo = c => t.isCallExpression(c) && ((t.isMemberExpression(c.callee) && !c.callee.computed && t.isIdentifier(c.callee.property, { name: 'navigate' })) || t.isIdentifier(c.callee, { name: 'navigate' }));
  const isClose = c => t.isCallExpression(c) && t.isIdentifier(c.callee) && CLOSERS.test(c.callee.name);
  const go = fn => {
    if (!t.isArrowFunctionExpression(fn) || fn.async) return null;
    if (isGo(fn.body)) return fn.body;
    if (!t.isBlockStatement(fn.body)) return null;
    const xs = fn.body.body.map(s => t.isExpressionStatement(s) ? s.expression : null); if (!xs.length || xs.some(x => !x)) return null;
    const gos = xs.filter(isGo); return gos.length === 1 && xs.every(x => isGo(x) || isClose(x)) ? gos[0] : null;
  };
  return { name: 'vibeloop-open-doors', visitor: { JSXElement: { exit(p, state) {
    const n = p.node, o = n.openingElement; if (n.__door || !ours(state) || !t.isJSXIdentifier(o.name)) return; n.__door = true;
    const press = o.attributes.filter(a => t.isJSXAttribute(a) && a.name.name === 'onPress'); if (press.length !== 1 || !t.isJSXExpressionContainer(press[0].value)) return;
    const c = go(press[0].value.expression); if (!c || !c.arguments.length || c.arguments.length > 1 && !BUTTON.test(o.name.name)) return;
    const a = c.arguments[0]; const own = press[0].value.expression.params.length > 0;
    const name = t.isStringLiteral(a) ? t.cloneNode(a) : !own && t.isMemberExpression(a) && !a.computed && t.isIdentifier(a.object) && t.isIdentifier(a.property, { name: 'route' }) ? t.cloneNode(a) : null; if (!name) return;
    const door = () => t.memberExpression(t.identifier('globalThis'), t.identifier('__door'));
    const e = t.conditionalExpression(t.logicalExpression('&&', door(), t.unaryExpression('!', t.callExpression(door(), [t.arrowFunctionExpression([], name)]))), t.nullLiteral(), n);
    p.replaceWith(t.isJSXElement(p.parent) || t.isJSXFragment(p.parent) ? t.jsxExpressionContainer(e) : e);
  } } } };
};
