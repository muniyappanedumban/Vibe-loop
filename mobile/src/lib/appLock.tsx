// Whole-app lock (curated #014): optional. When on, LoopVib asks for the phone's own unlock (fingerprint, face or
// passcode) on launch and after it has been in the background longer than the chosen time. It covers the screen
// without unmounting the app, so you return exactly where you were. Device-only setting; not available on the web,
// and it can't be turned on unless the phone has a screen lock — we say so instead of pretending to protect you.
import { inkOn } from './contrast';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from './linkInk';
import { t as $t } from './config';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Platform, View, Text, Pressable } from 'react-native';
import * as LocalAuthentication from 'expo-local-authentication';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { C } from '../theme/tokens';
import { check, forgot, opened, useAppPin } from './appPin';
import { PinPad } from '../chat/vault';

const KEY = 'vl.appLock';
type Cfg = { on: boolean; afterSec: number };
type S = Cfg & { locked: boolean; loaded: boolean; set: (c: Partial<Cfg>) => Promise<string | null>; unlock: () => Promise<boolean> };

export async function deviceCanLock() {
  if (Platform.OS === 'web') return false;
  try { return (await LocalAuthentication.hasHardwareAsync()) && (await LocalAuthentication.isEnrolledAsync()) || (await LocalAuthentication.getEnrolledLevelAsync()) > 0; } catch { return false; }
}
export const useAppLock = create<S>((set, get) => ({
  on: false, afterSec: 60, locked: false, loaded: false,
  /** Returns an error message, or null when saved. Turning it on requires one successful unlock first. */
  set: async c => {
    if (c.on && !get().on) {
      if (!(await deviceCanLock())) return 'Set up a screen lock or fingerprint on this phone first.';
      const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Turn on app lock' }); if (!r.success) return 'Not confirmed';
    }
    const next = { on: c.on ?? get().on, afterSec: c.afterSec ?? get().afterSec }; set(next);
    await AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {}); return null;
  },
  unlock: async () => {
    const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Unlock LoopVib' });
    if (r.success) set({ locked: false }); return r.success;
  },
}));
AsyncStorage.getItem(KEY).then(v => { try { const c = JSON.parse(v || 'null'); if (c && typeof c.on === 'boolean') useAppLock.setState({ on: c.on, afterSec: Number(c.afterSec) || 60, locked: c.on && Platform.OS !== 'web' }); } catch { /* ignore */ } })
  .finally(() => useAppLock.setState({ loaded: true }));

/** Mount once at the app root, above navigation. */
export function AppLockOverlay() {
  const { on, locked, afterSec, unlock } = useAppLock(); const away = useRef<number | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    const sub = AppState.addEventListener('change', s => {
      if (s === 'background') away.current = Date.now();
      if (s === 'active' && away.current && useAppLock.getState().on && Date.now() - away.current >= afterSec * 1000) useAppLock.setState({ locked: true });
      if (s === 'active') away.current = null;
    });
    return () => sub.remove();
  }, [afterSec]);
  const { ready, pins } = useAppPin(); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState(false);
  useEffect(() => { if (on && locked && ready && !pins) unlock().then(ok => setMsg(ok ? null : 'Not unlocked')); }, [on, locked, ready]);
  if (!on || !locked || Platform.OS === 'web') return null;
  const run = async (fn: () => Promise<string | null>) => { if (busy) return; setBusy(true); setMsg(null); try { const no = await fn(); setMsg(no); if (!no) { setAsk(false); useAppLock.setState({ locked: false }); } } catch { setMsg("That didn't work. Try again."); } finally { setBusy(false); } };
  const typed = (pin: string) => run(async () => { const r = await check(pin); if ('error' in r) return r.error; await opened(r.as); return null; });
  if (!ready || pins) return (
    <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: C.bg, justifyContent: 'center', gap: 14, padding: vsp(24) }} accessibilityViewIsModal>
      {<>
        {pins ? <PinPad title={$t("app.lib.appLock.vibeloop_is_locked", "LoopVib is locked")} sub={$t("app.lib.appLock.type_pin", "Type your PIN")} onDone={typed} /> : null}
        <Text style={{ color: C.inkSoft, textAlign: 'center', minHeight: 20 }} accessibilityLiveRegion="polite">{busy ? 'Checking…' : msg}</Text>
        <Pressable accessibilityRole="button" disabled={busy} onPress={() => (ask ? run(async () => { await forgot(); return null; }) : setAsk(true))} style={{ minHeight: 44, justifyContent: 'center' }}>
          <Text style={{ color: linkInk(), fontWeight: '700', textAlign: 'center' }}>{ask ? $t("app.lib.appLock.sign_out_all", "Sign out every account on this phone") : $t("app.lib.appLock.forgot_pin", "Forgot your PIN?")}</Text></Pressable>
      </>}
    </View>);
  return (
    <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center', gap: 14, padding: vsp(24) }} accessibilityViewIsModal>
      <Text style={{ fontSize: vfs(22), fontWeight: '800', color: C.ink }} accessibilityRole="header">{$t("app.lib.appLock.vibeloop_is_locked", "LoopVib is locked")}</Text>
      <Text style={{ color: C.inkSoft, textAlign: 'center' }}>{$t("app.lib.appLock.use_your_fingerprint_face_or_phone_passc", "Use your fingerprint, face or phone passcode to continue.")}</Text>
      <Pressable onPress={() => unlock().then(ok => setMsg(ok ? null : 'Not unlocked'))} accessibilityRole="button" style={{ backgroundColor: C.violet, borderRadius: 14, paddingHorizontal: vsp(22), paddingVertical: vsp(12) }}>
        <Text style={{ color: inkOn(C.violet), fontWeight: '800' }}>{$t("app.lib.appLock.unlock", "Unlock")}</Text></Pressable>
      {msg ? <Text style={{ color: C.inkSoft }} accessibilityLiveRegion="polite">{msg}</Text> : null}
    </View>
  );
}
