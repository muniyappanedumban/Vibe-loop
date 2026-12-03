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
    if (t.isConditionalExpression(n)) return t.conditionalExpression(n.test, wrap(n.consequent, limit), wrap(n.alternate, limit));
    return n;
  };
  return { name: 'vibeloop-text-size', visitor: { ObjectProperty(p, state) {
    const file = state.filename || ''; if (!/\/src\/.*\.tsx$/.test(file) || /\/node_modules\//.test(file) || SKIP.test(file)) return;
    const k = t.isIdentifier(p.node.key) ? p.node.key.name : null; if (!k || !LIMIT[k] || p.node.computed || p.node.__fz) return;
    p.node.__fz = true; p.node.value = wrap(p.node.value, LIMIT[k]);
  } } };
};
