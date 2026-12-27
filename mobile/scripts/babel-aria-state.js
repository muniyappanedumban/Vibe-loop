// Web only: what an element says in accessibilityState and accessibilityValue also reaches the page (src/lib/ariaState.ts says why). The phone apps are built as before.
const path = require('path');
module.exports = function ariaState({ types: t }) {
  const HELPER = path.resolve(__dirname, '../src/lib/ariaState');
  return { name: 'vibeloop-aria-state', visitor: { JSXOpeningElement(p, state) {
    const n = p.node, file = state.filename || '';
    if (n.__aria || state.file.opts.caller?.platform !== 'web' || !/\/src\/.*\.tsx$/.test(file) || /\/node_modules\//.test(file)) return;
    const get = name => n.attributes.find(a => t.isJSXAttribute(a) && a.name.name === name), said = name => { const a = get(name); return a && t.isJSXExpressionContainer(a.value) ? a.value.expression : null; };
    const st = said('accessibilityState'), val = said('accessibilityValue'); if (!st && !val) return;
    n.__aria = true;
    const helper = name => {
      const ids = state.ariaIds ??= {}; if (ids[name]) return t.cloneNode(ids[name]);
      const program = p.findParent(x => x.isProgram()); const id = ids[name] = program.scope.generateUidIdentifier(name);
      let from = path.relative(path.dirname(file), HELPER).split(path.sep).join('/'); if (!from.startsWith('.')) from = './' + from;
      program.unshiftContainer('body', t.importDeclaration([t.importSpecifier(id, t.identifier(name))], t.stringLiteral(from)));
      program.scope.crawl(); return t.cloneNode(id);
    };
    const role = (get('role') || get('accessibilityRole'))?.value; const r = !role ? null : t.isJSXExpressionContainer(role) ? role.expression : role;
    // first: an aria-… on the element itself wins
    if (val) n.attributes.unshift(t.jsxSpreadAttribute(t.callExpression(helper('ariaValue'), [t.cloneNode(val, true)])));
    if (st) n.attributes.unshift(t.jsxSpreadAttribute(t.callExpression(helper('ariaState'), [t.cloneNode(st, true), ...(r ? [t.cloneNode(r, true)] : [])])));
  } } };
};
