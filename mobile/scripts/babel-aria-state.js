// Web only: what an element says in accessibilityState also reaches the page (src/lib/ariaState.ts says why). The phone apps are built as before.
const path = require('path');
module.exports = function ariaState({ types: t }) {
  const HELPER = path.resolve(__dirname, '../src/lib/ariaState');
  return { name: 'vibeloop-aria-state', visitor: { JSXOpeningElement(p, state) {
    const n = p.node, file = state.filename || '';
    if (n.__aria || state.file.opts.caller?.platform !== 'web' || !/\/src\/.*\.tsx$/.test(file) || /\/node_modules\//.test(file)) return;
    const get = name => n.attributes.find(a => t.isJSXAttribute(a) && a.name.name === name); const st = get('accessibilityState');
    if (!st || !t.isJSXExpressionContainer(st.value)) return;
    n.__aria = true;
    if (!state.ariaId) {
      const program = p.findParent(x => x.isProgram()); state.ariaId = program.scope.generateUidIdentifier('ariaState');
      let from = path.relative(path.dirname(file), HELPER).split(path.sep).join('/'); if (!from.startsWith('.')) from = './' + from;
      program.unshiftContainer('body', t.importDeclaration([t.importSpecifier(state.ariaId, t.identifier('ariaState'))], t.stringLiteral(from)));
      program.scope.crawl();
    }
    const role = (get('role') || get('accessibilityRole'))?.value; const r = !role ? null : t.isJSXExpressionContainer(role) ? role.expression : role;
    const call = t.callExpression(t.cloneNode(state.ariaId), [t.cloneNode(st.value.expression, true), ...(r ? [t.cloneNode(r, true)] : [])]);
    n.attributes.unshift(t.jsxSpreadAttribute(call));     // first: an aria-… on the element itself wins
  } } };
};
