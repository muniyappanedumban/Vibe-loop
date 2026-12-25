// Effects engine: the movements load late. Nothing here runs at start: a group's file (lib/effects/<group>.json, made by
// scripts/gen_effects.py) is read the first time one of its effects plays, then kept. The requires sit inside the function on purpose
// (test/effects.test.ts checks that no other file imports these files and that none is required at the top of this one).
import type { Def } from './effectsRules';

const loaded: Record<string, Record<string, Def>> = {};
function read(group: string): Def[] {
  switch (group) {
    case 'motion': return require('./effects/motion.json');
    case 'reveal': return require('./effects/reveal.json');
    case 'vibe': return require('./effects/vibe.json');
    case 'loading': return require('./effects/loading.json');
    case 'touch': return require('./effects/touch.json');
    case 'ambient': return require('./effects/ambient.json');
    case 'feedback': return require('./effects/feedback.json');
    case '3d': return require('./effects/3d.json');
    case 'kit': return require('./effects/kit.json');
    default: return [];
  }
}
/** One family's movement, or null for a name that isn't in the catalogue (then today's movement plays). */
export function familyDef(family: string): Def | null {
  const g = family.split('.')[0];
  if (!loaded[g]) { try { loaded[g] = Object.fromEntries(read(g).map(d => [d.key, d])); } catch { loaded[g] = {}; } }
  return loaded[g][family] ?? null;
}
