// Family Scam Shield (features.familyShield, needs rji + rjiShield; OFF). The check runs on the phone (lib/scamCheck.ts); the server gets a kind from a fixed list, and only after a tap.
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { create } from 'zustand';
import { CBtn, CCard, ct } from '../chat/ui';
import { Btn, Card, Field, Header, LoadState, Row, Screen, ToggleRow } from './UI';
import { S, T } from '../theme/tokens';
import { call, useSession } from '../lib/api';
import { block } from '../lib/blocked';
import { blockAndReport } from '../lib/blockReport';
import { t as $t, useSwitch } from '../lib/config';
import { scamKind, type ScamKind } from '../lib/scamCheck';
import { dateTime } from '../lib/locale';

const K = 'app.components.ScamShield.';
type Who = { id: string; name: string; handle: string };
type Mine = { warn: boolean; tell: boolean; otp: boolean; links: boolean; trusted: (Who & { state: 'asked' | 'yes' }) | null; asks: (Who & { state: 'asked' | 'yes' })[]; helpLine: string; words: string[] };
export const useFamilyOn = () => { const a = useSwitch('rji'), b = useSwitch('rjiShield'), c = useSwitch('familyShield'); return a && b && c; };
/** One copy for the account in use; another account never sees it. `known`: messages the person said are fine, until the app closes. */
const useMine = create<{ me: string | null; d: Mine | null; known: string[] }>(() => ({ me: null, d: null, known: [] }));
const keep = (d: Mine) => useMine.setState({ me: useSession.getState().activeId, d });
const load = () => { const me = useSession.getState().activeId; return call<Mine>('GET', '/family-shield').then(d => { if (useSession.getState().activeId === me) keep(d); }); };
/** no: why it could not be read; read: ask again. */
function useFamily(on: boolean) {
  const [no, setNo] = useState(''); const read = useCallback(() => { setNo(''); load().catch(e => setNo(wordsOf(e))); }, []);
  const me = useSession(s => s.activeId); const st = useMine(); const ok = on && st.me === me;
  useEffect(() => { if (on && useMine.getState().me !== me) { useMine.setState({ me: null, d: null, known: [] }); read(); } }, [on, me, read]);
  return { d: ok ? st.d : null, known: st.known, no, read };
}
const wordsOf = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const why = (k: ScamKind): string => ({
  police: $t(K + 'why_police', 'Police do not arrest anyone on a video call. Do not pay and do not share a code.'),
  otp: $t(K + 'why_otp', 'Nobody honest asks for your code or PIN. Do not share it.'),
  kyc: $t(K + 'why_kyc', 'Banks do not check your account in a chat. Open your bank’s own app instead.'),
  payment: $t(K + 'why_payment', 'You never pay a fee to get money, a job or a prize. Do not pay.'),
  link: $t(K + 'why_link', 'This link can be unsafe. Do not open it and do not install anything from it.'),
  other: $t(K + 'why_other', 'Take a moment. Do not pay and do not share a code.') })[k];
const named = (k: string): string => ({ police: $t(K + 'kind_police', 'Pretending to be police'), otp: $t(K + 'kind_otp', 'Asking for a code'), kyc: $t(K + 'kind_kyc', 'Fake account or KYC check'), payment: $t(K + 'kind_payment', 'Asking for money'), link: $t(K + 'kind_link', 'A suspicious link') } as Record<string, string>)[k] ?? $t(K + 'kind_other', 'A suspicious message');

type Msg = { id: string; from: string; text?: string; plain?: string; enc?: unknown; deleted?: boolean };
/** Above the typing box of a 1:1 chat: the newest of their last few messages that looks like a scam. */
export function ScamWarn({ msgs, peer, onShow }: { msgs: Msg[]; peer?: string; onShow: (words: string, bad?: boolean) => void }) {
  const more = useSwitch('shieldMore'); const on = useFamilyOn() && !!peer; const { d, known } = useFamily(on); const [busy, setBusy] = useState(false);
  if (!on || !d?.warn) return null;
  let hit: { id: string; kind: ScamKind } | null = null;
  for (const m of msgs.slice(-12).reverse()) { if (m.from === 'me' || m.deleted || known.includes(m.id)) continue; const kind = scamKind(m.enc ? m.plain : m.text, d); if (kind) { hit = { id: m.id, kind }; break; } }
  if (!hit) return null;
  const { id, kind } = hit; const fine = () => useMine.setState(s => ({ known: [...s.known, ...msgs.map(m => m.id)].slice(-500) }));
  const run = (f: () => Promise<void>) => { if (busy) return; setBusy(true); f().catch(e => onShow(wordsOf(e), true)).finally(() => setBusy(false)); };
  const tellable = d.tell && d.trusted?.state === 'yes';
  return <View key={id} accessibilityRole="alert"><CCard style={{ marginBottom: S.sm, gap: S.sm }}>
    <Text style={ct.h3}>{more ? $t(K + 'stop_looks', 'Stop. This looks like a scam.') : $t(K + 'looks', 'This looks like a scam')}</Text><Text style={ct.small}>{why(kind)}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <CBtn small kind="coral" title={$t(K + 'block', 'Block and report')} disabled={busy} onPress={() => run(async () => { const r = await blockAndReport({ account: () => useSession.getState().activeId, block: () => block(peer!, true), report: () => call('POST', '/reports', { target: peer, reason: 'Scam' }) }); onShow(r.words, !r.ok); if (r.ok) fine(); })} />
      {tellable ? <CBtn small kind="ghost" title={(more ? $t(K + 'ask_trust', 'Ask {name}, who you trust') : $t(K + 'tell', 'Tell {name}')).replace('{name}', d.trusted!.name)} disabled={busy} onPress={() => run(async () => { await call('POST', '/family-shield/tell', { kind }); onShow($t(K + 'told', '{name} knows you may need them').replace('{name}', d.trusted!.name)); })} /> : null}
      <CBtn small kind="ghost" title={$t(K + 'know', 'I know this person')} disabled={busy} onPress={fine} />
      {more ? <CBtn small kind="ghost" icon="phone" title={$t(K + 'lost', 'Lost money? Call {n}').replace('{n}', d.helpLine)} onPress={() => { Linking.openURL(`tel:${d.helpLine}`).catch(() => {}); }} /> : null}</View>
    {more ? <Text style={ct.small}>{$t(K + 'on_phone', 'Checked on this phone. The message was not sent to LoopVib.')}</Text> : null}</CCard></View>;
}

/** On the RAJI Shield screen: the person's own control, and the people who asked them. */
export function FamilyControls() {
  const on = useFamilyOn(); const { d } = useFamily(on); const [who, setWho] = useState(''); const [pick, setPick] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { if (on) load().catch(() => {}); }, [on]);
  if (!on || !d) return null;
  const run = (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); setErr(''); f().catch(e => setErr(wordsOf(e))).finally(() => setBusy(false)); };
  const put = (b: object) => run(async () => keep(await call<Mine>('PUT', '/family-shield', b)));
  const answer = (id: string, yes: boolean) => run(async () => { await call('POST', `/family-shield/asks/${id}`, { yes }); await load(); });
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'Scam Shield for my family')}</Text>
    <Text style={T.small}>{$t(K + 'sub', 'Messages are checked on this phone. They are never sent anywhere.')}</Text>
    <ToggleRow label={$t(K + 'warn', 'Warn me')} value={d.warn} onChange={warn => put({ warn })} />
    <ToggleRow label={$t(K + 'warn_otp', 'Warn about OTP requests')} value={d.otp} onChange={otp => put({ otp })} />
    <ToggleRow label={$t(K + 'warn_links', 'Warn about payment links')} value={d.links} onChange={links => put({ links })} />
    <ToggleRow label={$t(K + 'let_tell', 'Let me tell family')} value={d.tell} onChange={tell => put({ tell })} />
    {d.tell ? <><Row icon="users" title={$t(K + 'trusted', 'My trusted person')} sub={d.trusted ? `${d.trusted.name} · ${d.trusted.state === 'yes' ? $t(K + 'said_yes', 'said yes') : $t(K + 'waiting', 'has not answered yet')}` : $t(K + 'nobody', 'Nobody yet')} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={d.trusted ? $t(K + 'change', 'Change') : $t(K + 'choose', 'Choose a friend')} onPress={() => setPick(v => !v)} />
        {d.trusted ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => run(async () => { await call('DELETE', '/family-shield/trusted'); await load(); })} /> : null}</View>
      {pick ? <><Field label={$t(K + 'their_name', 'Their LoopVib name')} placeholder="@name" value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={40} />
        <Btn small title={$t(K + 'ask', 'Ask them')} disabled={busy || who.trim().length < 2} onPress={() => run(async () => { keep(await call<Mine>('PUT', '/family-shield/trusted', { handle: who.trim() })); setPick(false); setWho(''); })} /></> : null}</> : null}
    {d.asks.map(a => <View key={a.id} style={{ marginTop: S.sm }}><Text style={T.body}>{(a.state === 'yes' ? $t(K + 'you_help', 'You are the trusted person of {name}') : $t(K + 'asks_you', '{name} asks you to be their trusted person')).replace('{name}', a.name)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>{a.state === 'asked' ? <Btn small title={$t(K + 'yes', 'Yes')} disabled={busy} onPress={() => answer(a.id, true)} /> : null}
        <Btn small kind="ghost" title={a.state === 'asked' ? $t(K + 'no', 'No') : $t(K + 'stop', 'Stop')} disabled={busy} onPress={() => answer(a.id, false)} /></View></View>)}
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'line', 'Cyber crime help line in India: {n}').replace('{n}', d.helpLine)}</Text></Card>;
}

/** What the trusted person opens from the notification. There is no message to see, and no way to ask for it. */
export function FamilyAlert({ route, navigation }: any) {
  const on = useFamilyOn(); const { d, no, read } = useFamily(on); const p = route?.params ?? {}; const dial = useCallback((n: string) => { Linking.openURL(`tel:${n}`).catch(() => {}); }, []);
  const who = d?.asks.find(a => a.id === p.id && a.state === 'yes'); const at = Number(p.at);
  if (!on || !who) return <Screen><Header title={$t(K + 'alert', 'Scam Shield')} />{!on || d ? <Text style={T.small}>{$t(K + 'gone', 'This isn’t available any more.')}</Text> : <LoadState loading={!no} err={no || null} onRetry={read} />}</Screen>;
  return <Screen><Header title={$t(K + 'may_need', '{name} may need you').replace('{name}', who.name)} sub={$t(K + 'pressed', 'Sent because {name} pressed the button').replace('{name}', who.name)} />
    <Card style={{ marginBottom: S.md }}><Row icon="shield" title={$t(K + 'kind_other', 'A suspicious message')} sub={named(String(p.kind))} />
      {at > 0 ? <Row icon="clock" title={$t(K + 'when', 'When')} sub={dateTime(new Date(at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} /> : null}</Card>
    <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'cant_read', 'You can’t read the message. You only see this warning.')}</Text>
    <View style={{ gap: S.sm }}><Btn title={$t(K + 'call', 'Call {name}').replace('{name}', who.name)} onPress={() => navigation.navigate('Call', { peer: who, media: 'audio' })} />
      <Btn kind="ghost" title={$t(K + 'report_line', 'Report to {n}').replace('{n}', d!.helpLine)} onPress={() => dial(d!.helpLine)} /></View></Screen>;
}
