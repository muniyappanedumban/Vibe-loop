// Directions without any key or road server of ours: to the place only (lib/raji.ts startLink; the starting point is never put in the link). With mapChoice (OFF) the person
// says which map: VibeMap inside the app, Google Maps as its own app, or the phone's own map app. Kept on this phone only.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Linking, Platform } from 'react-native';
import { create } from 'zustand';
import { startLink } from './raji';
import { openLinkSafely } from './linkSafety';
import { mapLink } from './travel';

export type MapApp = 'vibemap' | 'google' | 'phone';
export type Goal = { lat: number; lng: number; name?: string };
const KEY = 'vibeloop.mapApp';
export const useMapApp = create<{ app: MapApp; set: (a: MapApp) => void }>(put => ({ app: 'phone', set: app => { put({ app }); AsyncStorage.setItem(KEY, app).catch(() => {}); } }));
AsyncStorage.getItem(KEY).then(v => { if (v === 'vibemap' || v === 'google') useMapApp.setState({ app: v }); }).catch(() => {});
/** Google's own public link: its app opens when it is on the phone, else the browser. */
export const googleWay = (p: Goal) => `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;

export function openMapApp(p: Goal, app: MapApp = 'phone') {
  if (app === 'google') { Linking.openURL(googleWay(p)).catch(() => { void openLinkSafely(mapLink(p.lat, p.lng)); }); return; }
  if (Platform.OS === 'web') { void openLinkSafely(mapLink(p.lat, p.lng)); return; }      // a browser has no map app
  Linking.openURL(startLink(Platform.OS, p)).catch(() => { void openLinkSafely(mapLink(p.lat, p.lng)); });
}
