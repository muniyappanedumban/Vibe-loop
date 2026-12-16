// Buttons on/off (admin > Screen switches > Buttons): every button made with react-native's Pressable or TouchableOpacity goes through
// src/components/Press.tsx, which leaves out the ones the admin switched off. Done here so no screen has to be edited.
const OURS = /\/src\/.*\.tsx$/;
module.exports = function press({ types: t }) {
  return { name: 'vibeloop-press', visitor: { Program(path, state) {
    const f = (state.filename || '').replace(/\\/g, '/'); if (!OURS.test(f) || /\/node_modules\//.test(f) || /\/src\/components\/Press\.tsx$/.test(f)) return;
    const depth = f.split('/src/').pop().split('/').length - 1; const to = (depth ? '../'.repeat(depth) : './') + 'components/Press';
    for (const n of [...path.node.body]) {
      if (!t.isImportDeclaration(n) || n.source.value !== 'react-native' || n.importKind === 'type') continue;
      const mine = n.specifiers.filter(s => t.isImportSpecifier(s) && s.importKind !== 'type' && ['Pressable', 'TouchableOpacity'].includes(s.imported.name));
      if (!mine.length) continue;
      n.specifiers = n.specifiers.filter(s => !mine.includes(s));
      path.unshiftContainer('body', t.importDeclaration(mine, t.stringLiteral(to)));
    }
    path.scope.crawl();
  } } };
};
