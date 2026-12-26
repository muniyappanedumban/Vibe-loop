// The social engines page (owner 26 Dec 2026): one switch for each engine (all OFF) and its own values, which the admin sets with limits, per place and with
// history (backend app/social_engines.py → user_app SETTINGS, defaults.social). A value the server doesn't send is the one it ships with.
import { useMemo } from 'react';
import { useConfig } from './config';
import { EngineKey, EngineValues, valuesOf } from './engineValues';
export function useEngineValues<K extends EngineKey>(key: K): EngineValues<K> { const s = useConfig(c => (c.cfg.defaults as any)?.social); return useMemo(() => valuesOf(key, s), [key, s]); }
export const engineValues = <K extends EngineKey>(key: K): EngineValues<K> => valuesOf(key, (useConfig.getState().cfg.defaults as any)?.social);
