// The 30 face lenses this person may use (features.faceLenses + features.faceLens30, both OFF): the admin's list, in the page's order.
import { useMemo } from 'react';
import { useConfig } from './config';
import { LENS30, type Lens30 } from './lens30';
import { LENS_DEEP, LENS_FLAT, LENS_TINT } from './lensMore';
import { useEngineValues } from './socialEngines';
export function useLens30(): Lens30[] { const on = useConfig(c => (c.cfg.features as any).faceLenses === true && (c.cfg.features as any).faceLens30 === true); const { lensesOn, lensesFlat, lensesDeep, lensesTint } = useEngineValues('faceLens30') as { lensesOn: readonly string[]; lensesFlat: readonly string[]; lensesDeep: readonly string[]; lensesTint: readonly string[] };      /* the three new lists ship empty, so their type alone says nothing */ return useMemo(() => (on ? [...LENS30.filter(l => lensesOn.includes(l.id)), ...LENS_FLAT.filter(l => lensesFlat.includes(l.id)), ...LENS_DEEP.filter(l => lensesDeep.includes(l.id)), ...LENS_TINT.filter(l => lensesTint.includes(l.id))] : []), [on, lensesOn, lensesFlat, lensesDeep, lensesTint]); }
/** The same list in the camera's groups (vibeloop6's picker): the thirty, then flat, solid-looking and tints; a group that the admin left empty is left out. */
export type LensGroup = { key: 'thirty' | 'flat' | 'deep' | 'tint'; lenses: Lens30[] };
export function useLensGroups(): LensGroup[] {
  const all = useLens30();
  return useMemo(() => { const keys: LensGroup['key'][] = ['thirty', 'flat', 'deep', 'tint']; return keys.map(key => ({ key, lenses: all.filter(l => (l.family ?? 'thirty') === key) })).filter(g => g.lenses.length); }, [all]);
}
