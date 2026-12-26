// The admin's choices for the engines (App settings, defaults.engines.*): one line to read them, with the usual value when the server says nothing.
import { useConfig } from '../lib/config';
export const choiceNow = <X,>(cfg: any, name: string, usual: X): X => { const v = cfg?.defaults?.engines?.[name]; return (v === undefined || v === null || typeof v !== typeof usual || Array.isArray(v) !== Array.isArray(usual) ? usual : v) as X; };
/** `usual` must be the same object each time (a constant of the file), or the page is drawn again and again. */
export const useChoice = <X,>(name: string, usual: X): X => useConfig(s => choiceNow(s.cfg, name, usual));
/** A number the admin sets (limits.*). */
export const useMost = (name: string, usual: number): number => useConfig(s => { const v = (s.cfg.limits as any)?.[name]; return typeof v === 'number' && isFinite(v) ? v : usual; });
