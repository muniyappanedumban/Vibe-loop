// The 30 face lenses this person may use (features.faceLenses + features.faceLens30, both OFF): the admin's list, in the page's order.
import { useMemo } from 'react';
import { useConfig } from './config';
import { LENS30, type Lens30 } from './lens30';
import { useEngineValues } from './socialEngines';
export function useLens30(): Lens30[] { const on = useConfig(c => (c.cfg.features as any).faceLenses === true && (c.cfg.features as any).faceLens30 === true); const { lensesOn } = useEngineValues('faceLens30'); return useMemo(() => (on ? LENS30.filter(l => lensesOn.includes(l.id)) : []), [on, lensesOn]); }
