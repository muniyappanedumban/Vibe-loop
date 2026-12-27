// Social roadmap originals (vlq #248; API routes_soc_originals.py, switch socOriginals): Secret Cheer, First 100 Club,
// Color Day, 60-Second Fame. Each screen says plainly when the server has the feature off.
import { vfs } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, LoadError, LoadState, Row, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { stateName } from '../lib/india';

const off = (e: any) => (e?.status === 404 ? 'This isn’t switched on yet.' : e?.message ?? 'Something went wrong');

/** Cheers you received (never shows who sent them) + send one when opened with {userId, name}. */
export function Cheers({ route }: any) {
  const to: string | undefined = route?.params?.userId; const { toast, show } = useToast();
  const [d, setD] = useState<{ on: boolean; items: { id: string; text: string; at: number }[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [t, setT] = useState('');
  const load = () => { setErr(null); return call<any>('GET', '/me/cheers').then(setD).catch(e => setErr(off(e))); };
  usePulled(() => { if (!to) load(); });
  useEffect(() => { if (!to) load(); }, [to]);
  const send = () => call<any>('POST', `/users/${to}/cheer`, { text: t.trim() }).then(r => { setT(''); show(`Sent anonymously · ${r.left} left today`); }).catch(e => show(e?.status === 429 ? 'You can send 5 cheers a day' : off(e), 'err'));
  const report = (id: string) => call('POST', `/me/cheers/${id}/report`).then(() => { show('Reported and hidden'); load(); }).catch(e => show(off(e), 'err'));
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.SocOriginals.secret_cheer", "Secret Cheer")} sub={to ? `Send ${route?.params?.name ?? 'them'} a kind word — they won't see it's you` : 'Kind words people sent you'} />
    {to ? <Card><Field value={t} onChangeText={setT} placeholder={$t("app.screens.SocOriginals.say_something_kind", "Say something kind")} maxLength={200} multiline />
      <Btn title={$t("app.screens.SocOriginals.send_cheer", "Send cheer")} disabled={t.trim().length < 3} onPress={send} style={{ marginTop: 8 }} />
      <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.SocOriginals.cheers_are_anonymous_to_the_person_but_v", "Cheers are anonymous to the person, but LoopVib can see who sent one if it's reported.")}</Text></Card>
    : err ? <LoadError msg={err} onRetry={load} /> : d ? <>
      <Card style={{ marginBottom: 10 }}><Row icon="heart" title={$t("app.screens.SocOriginals.receive_cheers", "Receive cheers")} right={<Toggle value={d.on} onChange={v => call('PUT', '/me/cheers', { on: v }).catch(e => show(off(e), 'err')).then(load)} label={$t("app.screens.SocOriginals.receive_cheers", "Receive cheers")} />} /></Card>
      {d.items.length ? d.items.map(c => <Card key={c.id} style={{ marginBottom: 8 }}><Text style={T.body}>{c.text}</Text>
        <Btn small kind="ghost" title={$t("app.screens.SocOriginals.report", "Report")} onPress={() => report(c.id)} style={{ marginTop: 6, alignSelf: 'flex-start' }} /></Card>) : <Text style={T.small}>{$t("app.screens.SocOriginals.no_cheers_yet", "No cheers yet.")}</Text>}
    </> : <LoadState loading />}
  </Screen>{toast}</View>);
}

export function First100({ route }: any) {
  const uid: string | undefined = route?.params?.userId; const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); (uid ? Promise.resolve(uid) : call<any>('GET', '/me').then(m => m.id)).then(id => call<any>('GET', `/users/${id}/first100`)).then(setD).catch(e => setErr(off(e))); };
  useEffect(load, [uid]);
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.SocOriginals.first_100_club", "First 100 Club")} sub={$t("app.screens.SocOriginals.the_earliest_supporters_in_the_order_the", "The earliest supporters, in the order they followed")} />
    {err ? <LoadError msg={err} onRetry={load} /> : d ? <Card>
      {d.youreIn ? <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.SocOriginals.you_re_in_this_club", "You're in this club")}</Text> : null}
      {d.members.length ? d.members.map((m: any, i: number) => <Row key={m.handle} icon="trophy" title={`${i + 1}. ${m.name}`} sub={m.handle} />) : <Text style={T.small}>{$t("app.screens.SocOriginals.no_followers_yet", "No followers yet.")}</Text>}
    </Card> : <LoadState loading />}
  </Screen></View>);
}

export function ColorDay({ navigation }: any) {
  const loop = useSwitch('loopLook');
  const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<any>('GET', '/colorday').then(setD).catch(e => setErr(off(e))); };
  useEffect(load, []);
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.SocOriginals.color_day", "Color Day")} sub={$t("app.screens.SocOriginals.one_colour_a_day_post_something_in_it_wi", "One colour a day — post something in it with #colorday")} />
    {err ? <LoadError msg={err} onRetry={load} /> : d ? <>
      {loop ? <View accessible accessibilityLabel={`Today's colour: ${d.color.name}`} style={{ minHeight: 320, borderRadius: 34, backgroundColor: d.color.hex, justifyContent: 'flex-end', padding: 16, marginBottom: 10 }}>
        <View style={{ backgroundColor: '#0A0F1E', borderRadius: 28, padding: 20 }}><Text style={{ color: '#FFFFFF', fontWeight: '800', fontSize: vfs(36) }}>{d.color.name}</Text></View></View>
      : <View style={{ height: 120, borderRadius: 18, backgroundColor: d.color.hex, alignItems: 'center', justifyContent: 'center', marginBottom: 10 }} accessibilityLabel={`Today's colour: ${d.color.name}`}>
        <Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(22) }}>{d.color.name}</Text></View>}
      <Btn title={$t("app.screens.SocOriginals.post_in_today_s_colour", "Post in today's colour")} icon="camera" onPress={() => navigation.navigate('NewPost', { text: '#colorday ' })} />
      <Card style={{ marginTop: 10 }}>{d.posts.length ? d.posts.map((id: string) => <Row key={id} icon="image" title={$t("app.screens.SocOriginals.color_day_drop", "Color Day Drop")} onPress={() => navigation.navigate('PostDetail', { id })} />) : <Text style={T.small}>{$t("app.screens.SocOriginals.no_color_day_drops_yet_today", "No Color Day Drops yet today.")}</Text>}</Card>
    </> : <LoadState loading />}
  </Screen></View>);
}

export function Fame({ navigation }: any) {
  const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [now, setNow] = useState(Date.now());
  const load = () => { setErr(null); return call<any>('GET', '/fame').then(setD).catch(e => setErr(off(e))); };
  useEffect(() => { load(); const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  usePulled(load);
  useEffect(() => { if (d?.endsAt && now >= d.endsAt) load(); }, [now]);
  const left = d?.endsAt ? Math.max(0, Math.ceil((d.endsAt - now) / 1000)) : 0;
  return (<View style={{ flex: 1 }}><Screen>
    <Header title="60-Second Fame" sub={$t("app.screens.SocOriginals.a_new_emerging_creator_every_minute", "A new emerging creator every minute")} />
    {err ? <LoadError msg={err} onRetry={load} /> : d ? (d.creator ? <Card>
      <Text style={T.h2}>{d.creator.name}</Text><Text style={T.small}>{d.creator.handle} · {left}{$t("app.screens.SocOriginals.s_left", "s left")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
        {d.post ? <Btn small title={$t("app.screens.SocOriginals.see_their_drop", "See their Drop")} onPress={() => navigation.navigate('PostDetail', { id: d.post })} /> : null}
        <Btn small kind="ghost" title={$t("app.screens.SocOriginals.send_a_cheer", "Send a cheer")} onPress={() => navigation.navigate('Cheers', { userId: d.creator.id, name: d.creator.name })} />
      </View></Card> : <Card><Text style={T.small}>{$t("app.screens.SocOriginals.no_emerging_creators_right_now_check_bac", "No emerging creators right now — check back soon.")}</Text></Card>) : <LoadState loading />}
    <LocalTalent navigation={navigation} />
  </Screen></View>);
}

/** Emerging creators of your own state. Only people who asked to be shown. */
function LocalTalent({ navigation }: any) {
  const { toast, show } = useToast(); const [d, setD] = useState<{ state: string | null; on: boolean; canJoin: boolean; creators: { id: string; handle: string; name: string; post: string }[] } | null>(null);
  const load = () => call<any>('GET', '/fame/local').then(setD).catch(() => setD(null));
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  if (!d?.state) return null;
  const set = (on: boolean) => call('PUT', '/fame/local', { on }).catch(e => show(off(e), 'err')).then(load);
  return (<><Card style={{ marginTop: 12 }}>
    <Text style={T.h3}>{$t("app.screens.SocOriginals.local_talent", "Local Talent")} · {stateName(d.state) ?? d.state}</Text>
    {d.creators.length ? d.creators.map(c => <Row key={c.id} icon="star" title={c.name} sub={c.handle} onPress={() => navigation.navigate('PostDetail', { id: c.post })} />)
      : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.SocOriginals.no_local_creators", "No creators from your state yet.")}</Text>}
    {d.canJoin || d.on ? <Row icon="pin" title={$t("app.screens.SocOriginals.show_me_here", "Show me here")} sub={$t("app.screens.SocOriginals.show_me_here_sub", "Everyone can find out that you live in this state")}
      right={<Toggle value={d.on} onChange={set} label={$t("app.screens.SocOriginals.show_me_here", "Show me here")} />} /> : null}
  </Card>{toast}</>);
}
