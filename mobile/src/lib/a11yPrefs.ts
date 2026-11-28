// CAT10K M093.A07 voice speed (Read aloud) + M093.A06 caption background, synced from /me/a11y-prefs.
import { create } from 'zustand';
import { call } from './api';
import { catalogOn, itemId } from './catalog10k';

type P = { voiceRate: number; captionBg: 'style' | 'solid' | 'translucent' | 'none'; confetti: boolean };
export const useA11yPrefs = create<P>(() => ({ voiceRate: 1, captionBg: 'style', confetti: true }));
export const loadA11yPrefs = () => call<any>('GET', '/me/a11y-prefs').then(r => useA11yPrefs.setState({ voiceRate: r.voiceRate, captionBg: r.captionBg, confetti: r.confetti !== false })).catch(() => {});
export const saveA11yPrefs = (b: Partial<P>) => { useA11yPrefs.setState(b); return call('PUT', '/me/a11y-prefs', b); };
export const voiceRate = () => (catalogOn(itemId(93, 7, 2), 'hush') ? useA11yPrefs.getState().voiceRate : 1);
export const CAPTION_BG: Record<string, object | null> = { style: null, solid: { backgroundColor: '#000' }, translucent: { backgroundColor: 'rgba(0,0,0,0.55)' }, none: { backgroundColor: 'transparent' } };
