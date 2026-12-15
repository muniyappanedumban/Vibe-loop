// The one hook for "LoopVib names and places". The rules are in ownLook.ts.
import { useConfig, useT } from './config';
import { useStore } from '../store/useStore';
import { OwnCfg, OwnLook, ownOn, ownOrTranslated, ownWordOf } from './ownLook';

const cfgOf = (s: any): OwnCfg => s.cfg.ownNames;
export const useOwnLook = (): OwnLook => useStore(s => (s.settings as any)?.ownLook) ?? {};
export const useOwn = (): boolean => { const f = useConfig(s => s.cfg.features); const c = useConfig(cfgOf); return ownOn(f, c, useOwnLook()); };
/** Outside React. */
export const isOwn = (): boolean => { const s = useConfig.getState(); return ownOn(s.cfg.features, cfgOf(s), (useStore.getState().settings as any)?.ownLook); };
export const ownCfg = (): OwnCfg => cfgOf(useConfig.getState());
export const setOwnLook = (p: Partial<OwnLook>) => { const now = (useStore.getState().settings as any)?.ownLook ?? {}; (useStore.getState().setSetting as any)('ownLook', { ...now, ...p }); };
/** word(id, plain): our name, or the plain name in the person's own language when only that is translated. */
export const useOwnWord = () => { const c = useConfig(cfgOf); const tr = useT(); return (id: string, plain: string) => ownOrTranslated(ownWordOf(id, c, plain), plain, tr); };
