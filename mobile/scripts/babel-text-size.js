// Curated 041: the in-app text size reaches sizes written inline too (about 380, Glow and Hush), without editing every screen.
// `fontSize: 13` becomes `fontSize: globalThis.__fz ? globalThis.__fz(13, 22) : 13`. theme/appearance sets __fz before the screens load, only when a
// size other than normal is chosen. Reading text only: bigger (decorative) sizes, games and text drawn on photos keep their size.
const LIMIT = { fontSize: 22, lineHeight: 32 };
const SKIP = /\/(games[^/]*|Games[^/]*|CanvasText|Lens|MokshaPatam)(\/|\.tsx$)/;
module.exports = function textSize({ types: t }) {
  const wrap = (n, limit) => {
    if (t.isNumericLiteral(n)) {
      if (n.value > limit) return n;
      const f = () => t.memberExpression(t.identifier('globalThis'), t.identifier('__fz'));
      return t.conditionalExpression(f(), t.callExpression(f(), [t.numericLiteral(n.value), t.numericLiteral(limit)]), t.numericLiteral(n.value));
    }
    // 27 Dec: sizes that go through the app's one size dial, vfs(13) and fs(13), follow the person's text size like a plain number (they stayed small before).
    if (t.isCallExpression(n) && t.isIdentifier(n.callee) && ['vfs', 'fs'].includes(n.callee.name) && n.arguments.length === 1 && t.isNumericLiteral(n.arguments[0])) {
      const f = () => t.memberExpression(t.identifier('globalThis'), t.identifier('__fz'));
      return t.conditionalExpression(f(), t.callExpression(f(), [n, t.numericLiteral(limit)]), t.cloneNode(n));
    }
    if (t.isConditionalExpression(n)) return t.conditionalExpression(n.test, wrap(n.consequent, limit), wrap(n.alternate, limit));
    return n;
  };
  const ours = state => { const f = state.filename || ''; return /\/src\/.*\.tsx$/.test(f) && !/\/node_modules\//.test(f) && !SKIP.test(f); };
  // The person's own font (theme/fonts.ts) goes in front of each text's own style, so whatever a screen sets still wins.
  const font = () => t.memberExpression(t.identifier('globalThis'), t.identifier('__ff'));
  const JSXOpeningElement = (p, state) => {
    const n = p.node; if (n.__ff || !ours(state) || !t.isJSXIdentifier(n.name) || !['Text', 'TextInput'].includes(n.name.name)) return;
    const from = p.scope.getBinding(n.name.name)?.path.parent; if (!t.isImportDeclaration(from) || from.source.value !== 'react-native') return;
    n.__ff = true; const a = n.attributes.find(x => t.isJSXAttribute(x) && x.name.name === 'style');
    if (a) { if (t.isJSXExpressionContainer(a.value)) a.value.expression = t.arrayExpression([font(), a.value.expression]); }
    else if (!n.attributes.some(x => t.isJSXSpreadAttribute(x))) n.attributes.push(t.jsxAttribute(t.jsxIdentifier('style'), t.jsxExpressionContainer(font())));
  };
  return { name: 'vibeloop-text-size', visitor: { JSXOpeningElement, ObjectProperty(p, state) {
    const file = state.filename || ''; if (!/\/src\/.*\.tsx$/.test(file) || /\/node_modules\//.test(file) || SKIP.test(file)) return;
    const k = t.isIdentifier(p.node.key) ? p.node.key.name : null; if (!k || !LIMIT[k] || p.node.computed || p.node.__fz) return;
    p.node.__fz = true; p.node.value = wrap(p.node.value, LIMIT[k]);
  } } };
};
