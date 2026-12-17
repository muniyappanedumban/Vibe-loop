// The party in a small window over other pages (features.partyWindow, OFF). What plays now, and on which pages the window stays away.
import { create } from 'zustand';
import { SENSITIVE } from './quietRules';

export type PartyNow = { convId: string; who: string; state: any; at: number };
export const usePartyWindow = create<{ now: PartyNow | null }>(() => ({ now: null }));
export const openPartyWindow = (convId: string, who: string, state: any, at: number) => usePartyWindow.setState({ now: { convId, who, state, at } });
export const closePartyWindow = () => usePartyWindow.setState({ now: null });

/** Calls are fine (people talk while they watch). Never over sign-in, security, money or a camera, and not where another video plays with sound. */
const OTHER_VIDEO: ReadonlySet<string> = new Set(['Motion', 'Studio', 'BlinkViewer', 'BlinkChain', 'Duet']);
export const windowStays = (route: string | null): boolean => !!route && (route === 'Call' || route === 'GroupCall' || !(SENSITIVE.has(route) || OTHER_VIDEO.has(route)));
/** A chat kept behind the lock never leaves its page. */
export const mayShrink = (o: { on: boolean; locked?: boolean; video?: string | null }): boolean => o.on && !o.locked && !!o.video;
