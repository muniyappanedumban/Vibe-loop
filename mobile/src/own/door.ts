// From a plan to the owner's own app that does it: food in one, a ride in the other (server: own_apps.py; ownApps, OFF). LoopVib orders and pays nothing.
import { Platform } from 'react-native';
import { call } from '../lib/api';
import { openOwnApp } from '../lib/ownApps';
import type { Fam } from '../lib/sisterApps';

export type Way = 'food' | 'ride'; export const APP: Record<Way, string> = { food: 'dendo', ride: 'nxaride' };
type Row = Fam & { name: string; here: boolean; on: boolean };
/** The app for this need, when it works in this person's place and they didn't turn it off. */
export const doorOf = async (way: Way): Promise<Row | null> => { const p = Platform.OS === 'ios' || Platform.OS === 'android' ? Platform.OS : 'web'; const r = await call<{ items: Row[] }>('GET', `/own-apps?platform=${p}`); return r.items.find(a => a.id === APP[way] && a.here && a.on && a.link) ?? null; };
export const openDoor = async (a: Row): Promise<boolean> => (await openOwnApp(a)) !== 'none';
