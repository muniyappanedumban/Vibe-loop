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

const STORE: Record<string, string> = { android: 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile', ios: 'https://apps.apple.com/' };
export function UpdateNote() {
  const acc = useConfig(s => s.cfg.access); const latest = acc?.latestAppVersion; const [hidden, setHidden] = useState<string | null>(null);
  useEffect(() => { AsyncStorage.getItem('vibeloop.updateDismissed').then(setHidden).catch(() => {}); }, []);
  if (Platform.OS === 'web' || !latest || latest === '0.0.0' || !versionLt(APP_VERSION, latest) || hidden === latest) return null;
  const dismiss = () => { setHidden(latest); AsyncStorage.setItem('vibeloop.updateDismissed', latest).catch(() => {}); };
  return (
    <View style={{ position: 'absolute', left: 12, right: 12, bottom: 96, backgroundColor: '#1F1A3D', borderRadius: 16, padding: 14, flexDirection: 'row', alignItems: 'center', gap: 10 }} accessibilityRole="alert">
      <Text style={{ color: '#fff', flex: 1, fontWeight: '600' }}>{acc?.updateMessage || 'A new version of VibeLoop is available.'} ({latest})</Text>
      <Pressable onPress={() => Linking.openURL(STORE[Platform.OS] ?? STORE.android).catch(() => {})} accessibilityRole="button"><Text style={{ color: '#C8F45A', fontWeight: '800' }}>Update</Text></Pressable>
      <Pressable onPress={dismiss} accessibilityRole="button" accessibilityLabel="Not now" hitSlop={10}><Text style={{ color: 'rgba(255,255,255,.7)', fontWeight: '700' }}>Later</Text></Pressable>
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
