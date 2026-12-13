// STAND-IN until vibeloop2's refs/keep/vl2-simple-shell is merged: take THEIR file on conflict.
import { useConfig } from './config';
export const isSimple = () => (useConfig.getState().cfg.features as any)?.simpleMode === true;
export const useSimple = () => useConfig(s => (s.cfg.features as any)?.simpleMode === true);
