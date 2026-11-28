// CAT10K M098.A06 autoplay preference (server-synced via /me/media-prefs) + whether video may autoplay right now.
import { create } from 'zustand';
import NetInfo from '@react-native-community/netinfo';
import { call } from './api';

type S = { autoplay: 'always' | 'wifi' | 'never'; density: 'comfortable' | 'compact'; wifi: boolean; loaded: boolean };
export const useMediaPrefs = create<S>(() => ({ autoplay: 'wifi', density: 'comfortable', wifi: true, loaded: false }));
NetInfo.addEventListener(st => useMediaPrefs.setState({ wifi: st.type === 'wifi' || st.type === 'ethernet' || st.type === 'unknown' }));
export function loadMediaPrefs() { call<any>('GET', '/me/media-prefs').then(r => useMediaPrefs.setState({ autoplay: r.autoplay, density: r.density ?? 'comfortable', loaded: true })).catch(() => {}); }
export function setAutoplay(v: S['autoplay']) { useMediaPrefs.setState({ autoplay: v }); return call('PUT', '/me/media-prefs', { autoplay: v }); }
export const useAutoplayAllowed = () => useMediaPrefs(s => s.autoplay === 'always' || (s.autoplay === 'wifi' && s.wifi));
export function setDensity(v: S['density']) { useMediaPrefs.setState({ density: v }); return call('PUT', '/me/media-prefs', { density: v }); }
