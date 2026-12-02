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
import { LOCATION_NOTICE, NOTICE_VERSION, notNowKey, pointFor, shouldAsk, type Choice, type ConsentState } from '../lib/locationConsent';

async function sendPoint(choice: Choice | null, trigger: 'login' | 'switch') {
  if (choice !== 'approx' && choice !== 'precise') return;
  const L = require('expo-location');
  const perm = await L.getForegroundPermissionsAsync(); if (!perm?.granted) return;                 // only what the phone already allows
  const precise = perm.android?.accuracy === 'fine' || perm.ios?.accuracy === 'full' || (!perm.android && !perm.ios);
  const pos = await L.getCurrentPositionAsync({ accuracy: choice === 'precise' ? L.Accuracy.High : L.Accuracy.Low });
  const p = pointFor(choice, pos.coords.latitude, pos.coords.longitude, pos.coords.accuracy ?? 1000, precise);
  if (p) await call('POST', '/me/location', { ...p, trigger });
}

export function LocationConsentHost() {
  const on = useConfig(x => (x.cfg.features as any).location_consent === true);
  const account = useSession(s => s.activeId); const seen = useRef<string | null>(null); const [ask, setAsk] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!on || !account || !online()) return; const trigger: 'login' | 'switch' = seen.current ? 'switch' : 'login'; seen.current = account; let live = true;
    (async () => {
      const s = await call<ConsentState>('GET', '/me/location-consent').catch(() => null); if (!live || useSession.getState().activeId !== account) return;
      const notNow = Number(await AsyncStorage.getItem(notNowKey(account)).catch(() => null)) || null;
      if (shouldAsk(on, s, notNow)) setAsk(account); else if (s) sendPoint(s.choice, trigger).catch(() => {});
    })();
    return () => { live = false; };
  }, [on, account]);
  const decide = async (choice: Choice | 'later') => {
    const who = ask; if (!who || busy) return; setBusy(true);
    try {
      if (choice === 'later') { await AsyncStorage.setItem(notNowKey(who), String(Date.now())).catch(() => {}); return; }
      await call('PUT', '/me/location-consent', { choice, noticeVersion: NOTICE_VERSION });
      if (choice !== 'none') { const L = require('expo-location'); const r = await L.requestForegroundPermissionsAsync().catch(() => null); if (r?.granted) await sendPoint(choice, 'login').catch(() => {}); }
    } catch {} finally { setBusy(false); setAsk(null); }
  };
  if (!ask) return null;
  return <MoModal transparent animationType="fade" visible onRequestClose={() => decide('later')}>
    <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.45)', justifyContent: 'flex-end' }}>
      <View style={{ backgroundColor: C.surface, padding: S.lg, borderTopLeftRadius: 20, borderTopRightRadius: 20 }} accessibilityViewIsModal>
        <Text style={T.h3} accessibilityRole="header">Use your location?</Text>
        <Text style={[T.body, { marginVertical: S.sm }]}>{LOCATION_NOTICE}</Text>
        <Btn title="Approximate (about 1 km)" disabled={busy} onPress={() => decide('approx')} />
        <Btn kind="ghost" title="Precise" disabled={busy} onPress={() => decide('precise')} style={{ marginTop: S.sm }} />
        <Btn kind="ghost" title="Don’t use my location" disabled={busy} onPress={() => decide('none')} style={{ marginTop: S.sm }} />
        <Btn kind="ghost" title="Not now" disabled={busy} onPress={() => decide('later')} style={{ marginTop: S.sm }} />
      </View>
    </View>
  </MoModal>;
}
