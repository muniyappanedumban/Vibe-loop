// R144 (shapes vibeloop2 abf0c7cd8): at sign-in and at an account switch, ask once with OUR words before the phone's prompt.
// Nothing is read or sent without a yes. Strict OFF: features.location_consent === true (server 404 while off).
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { LOCATION_NOTICE, NOTICE_VERSION, notNowKey, sendPoint, shouldAsk, type Choice, type ConsentState } from '../lib/locationConsent';

/** Only for this account, and only what the phone already allows. */
const send = (who: string, choice: Choice | null, trigger: 'login' | 'switch') => { const L = require('expo-location'); return sendPoint({
  choice, mine: () => useSession.getState().activeId === who,
  permission: async () => { const p = await L.getForegroundPermissionsAsync(); return { granted: !!p?.granted, precise: p?.android?.accuracy === 'fine' || p?.ios?.accuracy === 'full' }; },
  position: async high => { const r = await L.getCurrentPositionAsync({ accuracy: high ? L.Accuracy.High : L.Accuracy.Low }); return { lat: r.coords.latitude, lng: r.coords.longitude, accuracyM: r.coords.accuracy ?? 1000 }; },
  post: p => call('POST', '/me/location', { ...p, trigger }) }); };

export function LocationConsentHost() {
  const on = useConfig(x => (x.cfg.features as any).location_consent === true);
  const account = useSession(s => s.activeId); const seen = useRef<string | null>(null); const [ask, setAsk] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    setAsk(null); setErr(null);   // a question for one account is never answered by another
    if (!on || !account || !online()) return; const trigger: 'login' | 'switch' = seen.current ? 'switch' : 'login'; seen.current = account; let live = true;
    (async () => {
      const s = await call<ConsentState>('GET', '/me/location-consent').catch(() => null); if (!live || useSession.getState().activeId !== account) return;
      const notNow = Number(await AsyncStorage.getItem(notNowKey(account)).catch(() => null)) || null; if (!live) return;
      if (shouldAsk(on, s, notNow)) setAsk(account); else if (s) send(account, s.choice, trigger).catch(() => {});
    })();
    return () => { live = false; };
  }, [on, account]);
  /** Closes only when the answer is saved: a lost "don't use" must never look done. */
  const decide = async (choice: Choice | 'later') => {
    const who = ask; const mine = () => useSession.getState().activeId === who; if (!who || busy || !mine()) return; setBusy(true); setErr(null);
    try {
      if (choice === 'later') await AsyncStorage.setItem(notNowKey(who), String(Date.now())).catch(() => {});
      else await call('PUT', '/me/location-consent', { choice, noticeVersion: NOTICE_VERSION });
    } catch (e: any) { if (mine()) setErr(e?.message || 'Your choice was not saved. Try again.'); setBusy(false); return; }
    setBusy(false); setAsk(a => (a === who ? null : a));
    if ((choice === 'approx' || choice === 'precise') && mine()) { const r = await require('expo-location').requestForegroundPermissionsAsync().catch(() => null); if (r?.granted) send(who, choice, 'login').catch(() => {}); }
  };
  if (!ask) return null;
  return <MoModal transparent animationType="fade" visible onRequestClose={() => decide('later')}>
    <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.45)', justifyContent: 'flex-end' }}>
      <View style={{ backgroundColor: C.surface, padding: S.lg, borderTopLeftRadius: 20, borderTopRightRadius: 20 }} accessibilityViewIsModal>
        <Text style={T.h3} accessibilityRole="header">Use your location?</Text>
        <Text style={[T.body, { marginVertical: S.sm }]}>{LOCATION_NOTICE}</Text>
        {err ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]} accessibilityLiveRegion="assertive">{err}</Text> : null}
        <Btn title="Approximate (about 1 km)" disabled={busy} onPress={() => decide('approx')} />
        <Btn kind="ghost" title="Precise" disabled={busy} onPress={() => decide('precise')} style={{ marginTop: S.sm }} />
        <Btn kind="ghost" title="Don’t use my location" disabled={busy} onPress={() => decide('none')} style={{ marginTop: S.sm }} />
        <Btn kind="ghost" title="Not now" disabled={busy} onPress={() => decide('later')} style={{ marginTop: S.sm }} />
      </View>
    </View>
  </MoModal>;
}
