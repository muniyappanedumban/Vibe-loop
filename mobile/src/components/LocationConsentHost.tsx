// R144 (shapes vibeloop2 abf0c7cd8): at sign-in and at an account switch, ask once with OUR words before the phone's prompt.
// Nothing is read or sent without a yes. Strict OFF: features.location_consent === true (server 404 while off).
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { askPlace } from '../lib/placePerm';
import { Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip } from './UI';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { useConsents, DOCS } from '../lib/consents';
import { mayAskPlace } from '../lib/locationConsent';
import { useRoute } from '../lib/guard';
import { useCovers } from '../lib/cover';
import { locationNotice, NOTICE_VERSION, notNowKey, sendPoint, shouldAsk, type Choice, type ConsentState } from '../lib/locationConsent';

/** Only for this account, and only what the phone already allows. */
const exactOpen = () => (useConfig.getState().cfg.features as any).location_precise === true;
const send = (who: string, wanted: Choice | null, trigger: 'login' | 'switch') => { const L = require('expo-location'); const choice = wanted === 'precise' && !exactOpen() ? 'approx' : wanted; return sendPoint({
  choice, mine: () => useSession.getState().activeId === who,
  permission: async () => { const p = await L.getForegroundPermissionsAsync(); return { granted: !!p?.granted, precise: p?.android?.accuracy === 'fine' || p?.ios?.accuracy === 'full' }; },
  position: async high => { const r = await L.getCurrentPositionAsync({ accuracy: high ? L.Accuracy.High : L.Accuracy.Low }); return { lat: r.coords.latitude, lng: r.coords.longitude, accuracyM: r.coords.accuracy ?? 1000 }; },
  post: p => call('POST', '/me/location', { ...p, trigger }) }); };

export function LocationConsentHost() {
  const on = useConfig(x => (x.cfg.features as any).location_consent === true);
  const precise = useConfig(x => (x.cfg.features as any).location_precise === true);
  const account = useSession(s => s.activeId); const seen = useRef<string | null>(null); const [ask, setAsk] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  /* APK215 fault 7: never on top of the Terms page. Wait until the papers are loaded and none that must be accepted is open;
     a server that never answers about the papers (old one) stops the wait after 4 seconds. */
  const [waited, setWaited] = useState(false); useEffect(() => { setWaited(false); const t = setTimeout(() => setWaited(true), 4000); return () => clearTimeout(t); }, [account]);
  const ready = useConsents(x => mayAskPlace(x.c, d => DOCS[d as keyof typeof DOCS]?.required === true, waited)); const papers = useRoute(x => x.overlay === 'consent'); const covered = useCovers(x => x.n > 0);      // the camera is open over the whole screen: the question waits, it stood on top of the shutter
  useEffect(() => {
    setAsk(null); setErr(null);   // a question for one account is never answered by another
    if (!on || !account || !ready || !online()) return; const trigger: 'login' | 'switch' = seen.current ? 'switch' : 'login'; seen.current = account; let live = true;
    (async () => {
      const s = await call<ConsentState>('GET', '/me/location-consent').catch(() => null); if (!live || useSession.getState().activeId !== account) return;
      const notNow = Number(await AsyncStorage.getItem(notNowKey(account)).catch(() => null)) || null; if (!live) return;
      const P = require('../lib/push') as typeof import('../lib/push');
      if (shouldAsk(on, s, notNow)) { if (useRoute.getState().module !== 'social' || await P.askedToday()) return; await P.markAsked(); if (live) setAsk(account); }
      else if (s) send(account, s.choice, trigger).catch(() => {}); // Glow side only ("never in Hush"), and never on the day another question was asked
    })();
    return () => { live = false; };
  }, [on, account, ready]);
  /** Closes only when the answer is saved: a lost "don't use" must never look done. */
  const decide = async (choice: Choice | 'later') => {
    const who = ask; const mine = () => useSession.getState().activeId === who; if (!who || busy || !mine()) return; setBusy(true); setErr(null);
    try {
      if (choice === 'later') await AsyncStorage.setItem(notNowKey(who), String(Date.now())).catch(() => {});
      else await call('PUT', '/me/location-consent', { choice, noticeVersion: NOTICE_VERSION });
    } catch (e: any) { if (mine()) setErr(e?.message || 'Your choice was not saved. Try again.'); setBusy(false); return; }
    setBusy(false); setAsk(a => (a === who ? null : a));
    if ((choice === 'approx' || choice === 'precise') && mine()) { const r = await askPlace(require('expo-location')).catch(() => null); if (r?.granted) send(who, choice, 'login').catch(() => {}); }
  };
  if (covered) return null;      // a camera over the whole screen: the question waits
  if (!ask || papers) return null;
  return <MoModal low transparent animationType="fade" visible onRequestClose={() => decide('later')}>
    <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.45)', justifyContent: 'flex-end' }}>
      <View style={{ backgroundColor: C.surface, padding: S.lg, borderTopLeftRadius: 20, borderTopRightRadius: 20 }} accessibilityViewIsModal>
        <Text style={T.h3} accessibilityRole="header">{$t("app.components.LocationConsentHost.use_your_location", "Use your location?")}</Text>
        <Text style={[T.body, { marginVertical: S.sm }]}>{locationNotice(precise)}</Text>
        {err ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]} accessibilityLiveRegion="assertive">{err}</Text> : null}
        <Btn title={$t("app.components.LocationConsentHost.approximate_about_1_km", "Approximate (about 1 km)")} disabled={busy} onPress={() => decide('approx')} />
        {precise ? <Btn kind="ghost" title={$t("app.components.LocationConsentHost.precise", "Precise")} disabled={busy} onPress={() => decide('precise')} style={{ marginTop: S.sm }} /> : null}
        <Btn kind="ghost" title={$t("app.components.LocationConsentHost.don_t_use_my_location", "Don’t use my location")} disabled={busy} onPress={() => decide('none')} style={{ marginTop: S.sm }} />
        <Btn kind="ghost" title={$t("app.components.LocationConsentHost.not_now", "Not now")} disabled={busy} onPress={() => decide('later')} style={{ marginTop: S.sm }} />
      </View>
    </View>
  </MoModal>;
}

/** Settings > Privacy & data: see the choice, change it, or take it back. Moves only when the server has saved it. */
export function LocationChoiceCard() {
  const on = useConfig(x => (x.cfg.features as any).location_consent === true); const precise = useConfig(x => (x.cfg.features as any).location_precise === true);
  const account = useSession(s => s.activeId); const [now, setNow] = useState<Choice | null | undefined>(undefined); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setNow(undefined); setErr(null); if (!account || !online()) return; let live = true; call<ConsentState>('GET', '/me/location-consent').then(r => { if (live) setNow(r.choice); }).catch(() => {}); return () => { live = false; }; }, [on, account]);
  if (now === undefined || (!on && (now === null || now === 'none'))) return null;
  const pick = async (c: Choice) => { if (busy || c === now) return; setBusy(true); setErr(null); const who = account;
    try { await call('PUT', '/me/location-consent', { choice: c, noticeVersion: NOTICE_VERSION }); if (useSession.getState().activeId !== who) return; setNow(c); if (c !== 'none') await askPlace(require('expo-location')).catch(() => null); }
    catch (e: any) { setErr(e?.message || 'Not changed. Try again.'); } finally { setBusy(false); } };
  const opts: [Choice, string][] = [['none', 'Off'], ...(on ? [['approx', 'Approximate'] as [Choice, string]] : []), ...(on && precise ? [['precise', 'Precise'] as [Choice, string]] : [])];
  return <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.components.LocationConsentHost.my_location", "My location")}</Text><Text style={T.small}>{locationNotice(precise)}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{opts.map(([c, l]) => <Chip key={c} label={l} active={now === c || (c === 'none' && now === null)} onPress={() => pick(c)} />)}</View>
    {err ? <Text style={[T.small, { color: C.danger }]} accessibilityLiveRegion="assertive">{err}</Text> : null}</Card>;
}
