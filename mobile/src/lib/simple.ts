// Simple LoopVib: THE one hook every screen asks (import { useSimple } from '../lib/simple'). True = draw the simple version.
// The rules themselves are pure, in simpleMode.ts (so tests can read them without React).
import { useConfig } from './config';
import { useStore } from '../store/useStore';
import { simpleOn } from './simpleMode';

export const useSimple = (): boolean => { const f = useConfig(s => s.cfg.features); const more = useStore(s => (s.settings as any)?.moreTools === true); return simpleOn(f, { moreTools: more }); };
/** Outside React (navigation helpers). */
export const isSimple = (): boolean => simpleOn(useConfig.getState().cfg.features, useStore.getState().settings);
/** "More tools": the person's own switch back to the full app, kept with their account. */
export const setMoreTools = (on: boolean) => (useStore.getState().setSetting as any)('moreTools', on);
export { simpleOn, SIMPLE_GLOW, SIMPLE_HUSH, SIMPLE_CREATE, simpleTabFor, showFloatingChat } from './simpleMode';
