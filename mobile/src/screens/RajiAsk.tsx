// RAJI 1.0: ask anything basic (owner approved the preview, 13 Dec 2026). Behind features.rji + features.raji01 (OFF) and the person's own switch.
// Everything shown comes from POST /raji/ask: the app adds no answer of its own.
import { t as $t, shownLang, useConfig, useShownLang, useSwitch } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import React, { useEffect, useRef, useState } from 'react';
import { isDefault } from '../lib/assistantLabel';
import { useAssistant } from '../lib/useAssistant';
import { View, Text, Linking, Platform, Pressable } from 'react-native';
import { useHoldToTalk } from '../lib/holdToTalk';
import { helpHear } from '../lib/hearHelp';
import { speakLang } from '../lib/speechLang';
import { SpeakLang } from '../components/SpeakLang';
import { inkOn } from '../lib/contrast';
import { RajiSources } from '../components/RajiSources';
import { RajiFestLine } from '../components/FestivalDay';
import { RajiWait } from '../components/RajiWait';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, Row, Toggle, LoadState } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Care } from './rjiKit';
import { call, online } from '../lib/api';
import { PlacesMap } from '../components/PlacesMap';
import { recentWhy } from '../lib/push';
import { careLine } from '../lib/rajiCare';
import { openLinkSafely } from '../lib/linkSafety';
import { RajiAnswer, RajiStatus, RajiTurn, RAJI_MAX, STARTERS, askable, noteUnder, leftToday, storeLinks, kmText, startLink, placeLine, mapReach } from '../lib/raji';
import { num } from '../lib/locale';
import { openRoute } from '../lib/guard';      // a tab (Profile, Create) opens too, not only a page

const K = 'app.screens.RajiAsk.';
export function RajiAsk({ navigation, route }: any) {
  const full = route?.params?.full === true;      // opened by "Show" under an answer on the RAJI home: that answer in full, and no second box or count
  const loop = useSwitch('loopLook'), as = useAssistant();      // the name, version and line the admin set (lib/assistantLabel)
  const [st, setSt] = useState<RajiStatus | null>(null); const [err, setErr] = useState<string | null>(null);
  const [turns, setTurns] = useState<RajiTurn[]>([]); const [txt, setTxt] = useState<string>(typeof route?.params?.text === 'string' ? route.params.text.slice(0, RAJI_MAX) : ''); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<RajiStatus>('GET', '/raji/status').then(setSt).catch(e => setErr(e?.message ?? $t('app.screens.RajiAsk.fb1', 'Could not load'))); };
  useEffect(load, []);
  useEffect(() => { if (full && st?.on && st.mine !== false && !turns.length) send(); }, [st]);      // eslint-disable-line react-hooks/exhaustive-deps
  const [own, setOwn] = useState<string | null>(null); const lang = speakLang(own, useShownLang());      // spoken in the person's own language, not always English
  const hold = useHoldToTalk(lang, w => setTxt(x => (x ? `${x} ${w}` : w).slice(0, RAJI_MAX)), why => { if (why) helpHear(why, lang); else setErr($t(K + 'no_mic', "This phone can't listen right now. Check the microphone permission, or type.")); });
  useEffect(() => { if (hold.can) call<{ lang?: string }>('GET', '/rji/settings').then(r => setOwn(r.lang ?? null)).catch(() => {}); }, [hold.can]);
  const speak = (code: string) => { const was = own; setOwn(code); call('PUT', '/rji/settings', { lang: code }).catch(e => { setOwn(was); setErr(e?.message ?? $t(K + 'fb2', 'That did not work. Try again.')); }); };
  const why = recentWhy();
  const turn = useRef(0);      // an answer that comes after Stop is dropped
  const stop = () => { turn.current++; setBusy(false); setTurns(t => t.map((x, i) => (i === t.length - 1 && !x.a ? { ...x, err: $t(K + 'stopped', 'You stopped this answer.') } : x))); };
  const send = async (q0?: string, at?: { lat: number; lng: number }, notifyWhy?: string, again = false) => {
    const q = (q0 ?? txt).trim(); if (busy || !askable(q)) return;
    const me = ++turn.current, live = () => me === turn.current;
    setBusy(true); if (!again) setTxt(''); setTurns(t => [...(again ? t.slice(0, -1) : t), { q, at, why: notifyWhy }]);
    try {
      const a = await call<RajiAnswer>('POST', '/raji/ask', { text: q, ...(at ?? {}), ...(notifyWhy ? { notifyWhy } : {}) }, 60000); if (!live()) return;
      setTurns(t => t.map((x, i) => (i === t.length - 1 ? { ...x, a } : x)));
      if (a.left !== undefined) setSt(s => (s ? { ...s, left: a.left } : s));
    } catch (e: any) {
      const c = careLine(q, shownLang(useConfig.getState().cfg), useConfig.getState().cfg.careRead);      // no internet, or a used-up day: words about self-harm or violence still get the care answer
      if (c && live()) setTurns(t => t.map((x, i) => (i === t.length - 1 ? { ...x, a: { label: 'RAJI', kind: 'refused', say: c.text, numbers: c.numbers.map(n => ({ n, name: n === '112' ? $t(K + 'all_emergencies', 'All emergencies') : 'Tele-MANAS' })) } } : x)));
      else if (live()) setTurns(t => t.map((x, i) => (i === t.length - 1 ? { ...x, err: e?.message ?? $t('app.screens.RajiAsk.fb2', 'That did not work. Try again.') } : x))); }
    finally { if (live()) setBusy(false); }
  };
  // "Why?" on the notification list: the question is asked once, as soon as RAJI is ready
  const asked = useRef(false); const whyRow = typeof route?.params?.why === 'string' ? route.params.why.slice(0, 60) : '';
  useEffect(() => { if (!whyRow || !st || st.mine === false || asked.current) return; asked.current = true; send($t(K + 'why_notif', 'Why did I get that notification?'), undefined, whyRow); }, [st, whyRow]);
  // "Near me" questions: RAJI asks for the place once; the person taps, the phone's own box asks, and the point goes with that one question only.
  const withPlace = async (q: string) => {
    try { const Location = require('expo-location'); const perm = await askPlace(Location);
      if (!perm.granted) { setErr($t(K + 'no_perm', 'Location is off for LoopVib. Name the town in your question instead.')); return; }
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }); await send(q, { lat: +c.coords.latitude.toFixed(4), lng: +c.coords.longitude.toFixed(4) });
    } catch { setErr($t(K + 'no_fix', "Couldn't find your place. Name the town in your question instead.")); } };
  const mine = (on: boolean) => call<{ mine: boolean }>('PUT', '/raji/me', { on }).then(r => setSt(s => (s ? { ...s, mine: r.mine } : s))).catch(e => setErr(e?.message ?? $t('app.screens.RajiAsk.fb2', 'That did not work. Try again.')));
  if (st && !st.on) return <Screen><Header title={as.name} /><OffNote text={$t(K + 'off', "RAJI isn't available right now.")} of={['rji', 'raji01']} /></Screen>;
  return (
    <Screen>
      <Header title={as.label} sub={isDefault(as, 'line') ? $t(K + 'sub', 'Your personal agent, 24/7') : as.line} />
      {full ? null : <RajiFestLine />}
      {as.whatsNew.length ? <View style={{ marginBottom: 8 }} accessibilityLabel={$t(K + 'whats_new', 'What is new')}><Text style={T.small}>{$t(K + 'whats_new', 'What is new')}</Text>{as.whatsNew.map((w, i) => <Text key={i} style={T.small}>· {w}</Text>)}</View> : null}
      <LoadState loading={!st && !err} err={err} onRetry={load} />
      {st ? <>
        {st.mine === false ? null : <>
          <View style={{ gap: S.sm, marginBottom: S.md }}>
            {turns.map((t, i) => <View key={i} style={{ gap: S.xs }}>
              <View style={{ alignSelf: 'flex-end', maxWidth: '86%', backgroundColor: C.violet, borderRadius: loop ? 24 : 18, borderBottomRightRadius: loop ? 8 : 18, paddingHorizontal: S.md, paddingVertical: S.sm }}><Text style={[T.body, { color: inkOn(C.violet) }]}>{t.q}</Text></View>
              {t.a ? <Card style={{ alignSelf: 'flex-start', maxWidth: '92%' }}>
                <Text style={T.body} selectable>{t.a.say}</Text>
                {t.a.kind === 'products' ? (t.a.cards ?? []).map(c => <View key={c.id} style={{ marginTop: S.sm, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
                  <Text style={T.h3}>{c.name}</Text><Text style={[T.small, { color: C.inkSoft }]}>{c.comingSoon ? `${c.line} · ${$t(K + 'soon', 'Not out yet')}` : c.line}</Text>
                  {storeLinks(c).length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>{storeLinks(c).map(l => <Btn key={l.label} small kind="ghost" title={l.label} onPress={() => openLinkSafely(l.url)} />)}</View> : null}
                </View>) : null}
                {t.a.kind === 'needPoint' ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="pin" disabled={busy} title={$t(K + 'use_place', 'Use my place for this answer')} onPress={() => withPlace(t.q)} /> : null}
                {t.a.kind === 'emergency' || t.a.numbers?.length ? <>
                  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{(t.a.numbers ?? []).map((n, j) => <Btn key={n.n} small kind={j ? 'ghost' : undefined} icon="bell" title={`${n.n} · ${n.name}`} onPress={() => { Linking.openURL(`tel:${n.n}`).catch(() => {}); }} />)}</View>
                  {[...(t.a.hospitals ?? []), ...(t.a.police ?? [])].map(p => <View key={p.id} style={{ marginTop: S.sm, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
                    <Text style={T.h3}>{p.name}</Text><Text style={[T.small, { color: C.inkSoft }]}>{kmText(p.km)}</Text>
                    <Btn small kind="ghost" style={{ marginTop: S.xs, alignSelf: 'flex-start' }} icon="pin" title={$t(K + 'on_map', 'Open on the map')} onPress={() => navigation.navigate('CityMap', { lat: p.lat, lng: p.lng })} /></View>)}
                  {t.a.needPoint ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="pin" disabled={busy} title={$t(K + 'use_place', 'Use my place for this answer')} onPress={() => withPlace(t.q)} /> : null}
                  {t.a.kind === 'emergency' && t.a.open ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="shield" title={$t(K + 'emergency_page', 'Open the emergency page')} onPress={() => navigation.navigate('Emergency')} /> : null}
                  {t.a.open === 'ContactSupport' ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.screens.RjiAi.person', 'Get help from a person')} onPress={() => navigation.navigate('ContactSupport')} /> : null}</> : null}
                {t.a.kind === 'directions' ? <>{[t.a.to, ...(t.a.others ?? [])].filter(Boolean).map((p, j) => <View key={p!.id} style={{ marginTop: S.sm, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
                    <Text style={T.h3}>{p!.name}</Text>{p!.km != null ? <Text style={[T.small, { color: C.inkSoft }]}>{kmText(p!.km)}</Text> : null}
                    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>
                      <Btn small kind={j ? 'ghost' : 'prism'} icon="send" title={$t(K + 'start', 'Start directions')} onPress={() => t.a!.inMap ? navigation.navigate('CityMap', { lat: p!.lat, lng: p!.lng, routeTo: { lat: p!.lat, lng: p!.lng, name: p!.name } })
                        : Linking.openURL(startLink(Platform.OS, p!)).catch(() => navigation.navigate('CityMap', { lat: p!.lat, lng: p!.lng }))} />
                      <Btn small kind="ghost" icon="pin" title={$t(K + 'on_map', 'Open on the map')} onPress={() => navigation.navigate('CityMap', { lat: p!.lat, lng: p!.lng })} /></View></View>)}
                  {!t.a.to && t.a.open ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="pin" title={$t(K + 'open_map', 'Open the map')} onPress={() => navigation.navigate('CityMap')} /> : null}</> : null}
                {t.a.kind === 'places' && t.a.at && t.a.places?.length ? <PlacesMap at={t.a.at} km={mapReach(t.a.places)} places={t.a.places} bg={t.a.bg} onOpen={p => navigation.navigate('CityMap', { side: 'glow', lat: p.lat, lng: p.lng, zoom: 17, place: p })} /> : null}
                {t.a.kind === 'places' ? (t.a.places ?? []).map((p, j) => <View key={p.id} style={{ marginTop: S.sm, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
                  <Text style={T.h3}>{t.a!.at ? `${j + 1}. ${p.name}` : p.name}</Text><Text style={[T.small, { color: C.inkSoft }]}>{placeLine(p)}</Text>
                  <Btn small kind="ghost" style={{ marginTop: S.xs, alignSelf: 'flex-start' }} icon="pin" title={$t(K + 'on_map', 'Open on the map')} onPress={() => navigation.navigate('CityMap', t.a!.at ? { side: 'glow', lat: p.lat, lng: p.lng, zoom: 17, place: p } : { lat: p.lat, lng: p.lng })} /></View>) : null}
                {t.a.kind === 'pet' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
                  {t.a.level === 'vet' || t.a.verdict === 'never' ? <Btn small icon="pin" title={$t(K + 'find_vet', 'Find a vet on the map')} onPress={() => navigation.navigate('CityMap')} /> : null}
                  <Btn small kind="ghost" icon="heart" title={$t(K + 'open_pets', 'Open Pet Corner')} onPress={() => navigation.navigate('PetCorner')} /></View> : null}
                {t.a.kind === 'trip' ? <>{(t.a.items ?? []).map((it, j) => <Text key={j} style={[T.small, { marginTop: S.xs }]}>{it.place}{it.area ? `, ${it.area}` : ''}{it.budget != null ? ` · ₹${num(it.budget, 3)}` : ''}</Text>)}
                  {t.a.open ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'open_travel', 'Open my travel list')} onPress={() => navigation.navigate(t.a!.open!)} /> : null}</> : null}
                {t.a.kind === 'app' && t.a.dated ? <RajiSources items={t.a.sources as any} agree={t.a.agree} /> : t.a.kind === 'app' && t.a.sources?.length ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'from', 'From Help')}: {t.a.sources.map(s => s.title).join(', ')}</Text> : null}
                {t.a.kind === 'make' && t.a.open ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="image" title={$t(K + 'open_maker', 'Open the maker')} onPress={() => navigation.navigate(t.a!.open!, t.a!.params)} /> : null}
                {t.a.kind === 'part' && t.a.open ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'open_part', 'Open it')} onPress={() => openRoute(t.a!.open!, t.a!.params)} /> : null}
                {t.a.kind === 'contacts' && t.a.open ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} icon="users" title={$t(K + 'open_contacts', 'Open Find people')} onPress={() => navigation.navigate(t.a!.open!, t.a!.params)} /> : null}
                {t.a.kind === 'unknown' && t.a.open ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'help', 'Open Help')} onPress={() => navigation.navigate(t.a!.open!)} /> : null}
                <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{noteUnder(t.a)}</Text>
              </Card> : t.err ? <View style={{ gap: S.xs }}><Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{t.err}</Text>
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{i === turns.length - 1 && !busy ? <Btn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={() => send(t.q, t.at, t.why, true)} /> : null}
                  <Btn small kind="ghost" title={$t('app.screens.RjiAi.person', 'Get help from a person')} onPress={() => navigation.navigate('ContactSupport', { subject: t.q.slice(0, 120) })} /></View></View>
                : <RajiWait />}
            </View>)}
          </View>
          {full ? null : <>
            <Field label={`${$t(K + 'ask', 'Ask RAJI')} (${txt.length}/${RAJI_MAX})`} value={txt} onChangeText={v => setTxt(v.slice(0, RAJI_MAX))} onSubmitEditing={() => send()} returnKeyType="send" />
            {busy ? <Btn kind="danger" title={$t('app.screens.RjiAi.stop_answer', 'Stop')} onPress={stop} /> : null}
            <Btn title={$t(K + 'send', 'Ask')} icon="send" disabled={busy || !online() || !askable(txt) || st.left === 0} onPress={() => send()} />
            {hold.can ? <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'hold', 'Hold to talk')} onPressIn={hold.down} onPressOut={hold.up}
              style={{ minHeight: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', marginTop: S.sm, borderWidth: 1, borderColor: C.line, backgroundColor: hold.on ? C.violetSoft : 'transparent' }}>
              <Text style={{ color: C.ink, fontWeight: '700' }}>{hold.on ? $t(K + 'listening', 'Listening… let go to stop') : $t(K + 'hold', 'Hold to talk')}</Text></Pressable> : null}
            {hold.can ? <SpeakLang lang={lang} onPick={speak} /> : null}
            <View style={{ height: S.md }} />
          {turns.length ? null : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
            {why ? <Chip label={$t(K + 'why_notif', 'Why did I get that notification?')} onPress={() => send($t(K + 'why_notif', 'Why did I get that notification?'), undefined, why)} /> : null}
            {STARTERS.map(q => <Chip key={q} label={q} onPress={() => send(q)} />)}</View>}
          </>}
        </>}
        {st.mine === false ? null : <Care />}{full ? null : <View style={{ height: S.md }} />}
        {full && st.mine !== false ? null : <Card style={{ marginBottom: S.md }}>
          <Row icon="spark" title={st.label ?? 'RAJI'} sub={st.mine === false ? $t(K + 'mine_off', 'You switched RAJI off. Switch it on to ask.') : leftToday(st.left) || $t(K + 'ready', 'Ask a question in simple words.')}
            right={<Toggle value={st.mine !== false} onChange={mine} label={$t(K + 'mine', 'RAJI on for me')} />} />
        </Card>}
        {!full ? <Btn kind="ghost" style={{ marginTop: S.md }} title={$t('app.screens.RjiAi.open_settings', 'RAJI settings')} onPress={() => navigation.navigate('RjiSettings')} /> : null}
      </> : null}
    </Screen>
  );
}
