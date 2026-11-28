// System states the owner spec lists (EM-17-137 slow network, EM-17-146 optional update, EM-17-151 unexpected error).
// Mounted once in App.tsx. None of them blocks the app: the update note can be dismissed per version, the slow-network
// pill disappears when requests get fast again, and the error screen offers Try again (remounts the app tree).
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking, Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useConfig, versionLt } from '../lib/config';
import { APP_VERSION } from '../lib/api';

/** lib/api reports each request's duration here; a rolling median over 8 requests > 4 s = slow. */
export const useNetSpeed = create<{ samples: number[]; slow: boolean }>(() => ({ samples: [], slow: false }));
export function reportLatency(ms: number) {
  const s = [...useNetSpeed.getState().samples, ms].slice(-8); const sorted = [...s].sort((a, b) => a - b);
  useNetSpeed.setState({ samples: s, slow: s.length >= 4 && sorted[Math.floor(sorted.length / 2)] > 4000 });
}

export function SlowNetworkPill() {
  const slow = useNetSpeed(s => s.slow);
  if (!slow) return null;
  return (
    <View pointerEvents="none" accessibilityRole="alert" accessibilityLabel="Slow connection. Things may take longer to load."
      style={{ position: 'absolute', top: 54, alignSelf: 'center', backgroundColor: 'rgba(0,0,0,.72)', borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 }}>
      <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>Slow connection · things may take longer</Text>
    </View>
  );
}

const STORE: Record<string, string> = { android: 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile', ios: 'https://apps.apple.com/' };  // fallback for older servers
type Upd = { updateAvailable: boolean; required: boolean; latest: string; url?: string; message?: string };
/** Update note. Store links + latest/minimum versions come from Admin → Our Apps (dendo-01 GET /apps/update);
 *  an older server without that endpoint falls back to access.latestAppVersion. "Later" is hidden when the update is required. */
export function UpdateNote() {
  const acc = useConfig(s => s.cfg.access); const [hidden, setHidden] = useState<string | null>(null); const [u, setU] = useState<Upd | null | undefined>(undefined);
  useEffect(() => { AsyncStorage.getItem('vibeloop.updateDismissed').then(setHidden).catch(() => {}); }, []);
  useEffect(() => {
    if (Platform.OS === 'web') return;
    const { call } = require('../lib/api');
    call('GET', `/apps/update?platform=${Platform.OS === 'ios' ? 'ios' : 'android'}&version=${encodeURIComponent(APP_VERSION)}`).then((r: Upd) => setU(r)).catch(() => setU(null));
  }, [acc?.latestAppVersion]);
  if (Platform.OS === 'web' || u === undefined) return null;
  const fb = acc?.latestAppVersion && acc.latestAppVersion !== '0.0.0' && versionLt(APP_VERSION, acc.latestAppVersion)
    ? { updateAvailable: true, required: false, latest: acc.latestAppVersion, url: STORE[Platform.OS] ?? STORE.android, message: acc?.updateMessage } : null;
  const d = u ?? fb;
  if (!d || !d.updateAvailable || !d.latest || (!d.required && hidden === d.latest)) return null;
  const url = d.url && /^https:\/\//.test(d.url) ? d.url : (STORE[Platform.OS] ?? STORE.android);
  const dismiss = () => { setHidden(d.latest); AsyncStorage.setItem('vibeloop.updateDismissed', d.latest).catch(() => {}); };
  return (
    <View style={{ position: 'absolute', left: 12, right: 12, bottom: 96, backgroundColor: '#1F1A3D', borderRadius: 16, padding: 14, flexDirection: 'row', alignItems: 'center', gap: 10 }} accessibilityRole="alert">
      <Text style={{ color: '#fff', flex: 1, fontWeight: '600' }}>{d.message || (d.required ? 'Please update VibeLoop to keep using it.' : 'A new version of VibeLoop is available.')} ({d.latest})</Text>
      <Pressable onPress={() => Linking.openURL(url).catch(() => {})} accessibilityRole="button"><Text style={{ color: '#C8F45A', fontWeight: '800' }}>Update</Text></Pressable>
      {d.required ? null : <Pressable onPress={dismiss} accessibilityRole="button" accessibilityLabel="Not now" hitSlop={10}><Text style={{ color: 'rgba(255,255,255,.7)', fontWeight: '700' }}>Later</Text></Pressable>}
    </View>
  );
}

/** Last-resort error screen: a crash in any screen shows this instead of a blank app. */
export class AppErrorBoundary extends React.Component<{ children: React.ReactNode }, { err: Error | null; key: number }> {
  state = { err: null as Error | null, key: 0 };
  static getDerivedStateFromError(err: Error) { return { err }; }
  componentDidCatch(err: Error) { try { console.warn('[vibeloop] screen crashed:', err?.message); } catch {} }
  render() {
    if (!this.state.err) return <React.Fragment key={this.state.key}>{this.props.children}</React.Fragment>;
    return (
      <View style={{ flex: 1, backgroundColor: '#120F24', alignItems: 'center', justifyContent: 'center', padding: 30 }}>
        <Text style={{ color: '#fff', fontSize: 24, fontWeight: '900', textAlign: 'center' }}>Something went wrong</Text>
        <Text style={{ color: 'rgba(255,255,255,.75)', textAlign: 'center', marginTop: 10 }}>Your data is safe. Try again — if it keeps happening, report it from Help.</Text>
        <Pressable onPress={() => this.setState(s => ({ err: null, key: s.key + 1 }))} accessibilityRole="button" style={{ marginTop: 22, backgroundColor: '#C8F45A', paddingHorizontal: 26, paddingVertical: 13, borderRadius: 999 }}>
          <Text style={{ fontWeight: '900', color: '#0B0B12' }}>Try again</Text>
        </Pressable>
      </View>
    );
  }
}
