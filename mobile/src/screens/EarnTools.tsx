// Earn: tip jar, pausing tips, my refund policy, gifts. What was received or sent can always be read; paying is behind the money switch.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadError, Screen, Section, Segmented, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { checkout, useMoney } from './Money2';
import { askGift, barWidth, giftLine, jarLine, jarReady, message, PAUSE, policyLine, policyReady, rupees, type Gift, tipLine, type GiftRow, type JarAnswer, type TipRow } from '../lib/earnTools';

const Bar = ({ p }: { p: number }) => <View accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: p }} style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 6 }}><View style={{ width: `${p}%`, height: 8, borderRadius: 4, backgroundColor: C.violet }} /></View>;
export function EarnTools({ route }: any) {
  const [tab, setTab] = useState<'jar' | 'rules' | 'gifts'>(route?.params?.tab ?? 'jar'); const { toast, show } = useToast();
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.EarnTools.support", "Support")} sub={$t("app.screens.EarnTools.your_tip_jar_rules_and_gifts", "Your tip jar, rules and gifts")} /><Segmented value={tab} onChange={setTab as any} options={[{ key: 'jar', label: 'Tip jar' }, { key: 'rules', label: 'Rules' }, { key: 'gifts', label: 'Gifts & tips' }] as any} />{tab === 'gifts' ? <Gifts /> : <Mine tab={tab} show={show} />}</Screen>{toast}</View>;
}
function Mine({ tab, show }: { tab: 'jar' | 'rules'; show: any }) {
  const me = useSession(s => s.activeId); const alive = useRef(true); const [a, setA] = useState<JarAnswer | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<null | 'close' | 'pause'>(null);
  const [title, setTitle] = useState(''); const [goal, setGoal] = useState(''); const [days, setDays] = useState(''); const [text, setText] = useState('');
  const load = async () => { setErr(null); try { const r = await call<JarAnswer>('GET', `/creators/${me}/tip-jar`); if (!alive.current) return; setA(r); if (r.jar) { setTitle(r.jar.title); setGoal(String(r.jar.goal / 100)); } if (r.refundPolicy) { setDays(String(r.refundPolicy.days)); setText(r.refundPolicy.text); } } catch (e: any) { if (alive.current) setErr(e.message); } };
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, []);
  const send = async (m: 'PUT' | 'DELETE', path: string, body: any, done: string) => { if (busy) return; setBusy(true); try { await call(m, path, body); show(done); if (alive.current) setAsk(null); await load(); } catch (e: any) { show(e.message, 'err'); } finally { if (alive.current) setBusy(false); } };
  if (err) return <LoadError msg={err} onRetry={load} />; if (!a) return <ListLoading style={{ marginTop: 24 }} />;
  const saveJar = () => { const r = jarReady(title, goal); r.ok ? send('PUT', '/me/tip-jar', r.body, a.jar ? 'Saved' : 'Your tip jar is open') : show(r.say, 'err'); };
  const saveRules = () => { const r = policyReady(days, text); r.ok ? send('PUT', '/me/refund-policy', r.body, 'Saved. It is shown before anybody pays you.') : show(r.say, 'err'); };
  const yes = (kind: 'close' | 'pause', words: string, title: string, go: () => void) => (ask === kind ? <Card style={{ marginTop: 8 }}><Text style={T.body}>{words}</Text><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: 8 }}><Btn small kind="danger" title={busy ? 'Saving…' : title} disabled={busy} onPress={go} /><Btn small kind="ghost" title={$t("app.screens.EarnTools.back", "Back")} disabled={busy} onPress={() => setAsk(null)} /></View></Card> : null);
  return tab === 'jar' ? <>
    {a.paused ? <Text style={[T.body, { marginVertical: 8 }]}>{$t("app.screens.EarnTools.tips_to_you_are_paused_so_nobody_sees_yo", "Tips to you are paused, so nobody sees your jar. Take it back under Rules.")}</Text> : null}
    {a.jar ? <Card style={{ marginVertical: 8 }}><Text style={T.h3}>{a.jar.title}</Text><Text style={T.body}>{jarLine(a.jar)}</Text><Bar p={barWidth(a.jar)} /></Card> : null}
    {!a.paused ? <><Field label={$t("app.screens.EarnTools.what_it_is_for", "What it is for")} value={title} onChangeText={setTitle} maxLength={80} /><Field label={$t("app.screens.EarnTools.goal_in_rupees", "Goal in rupees")} value={goal} onChangeText={setGoal} keyboardType="decimal-pad" maxLength={14} /><Btn title={busy ? 'Saving…' : a.jar ? 'Save' : 'Open my tip jar'} disabled={busy} onPress={saveJar} /></> : null}
    {a.jar && ask !== 'close' ? <Btn kind="ghost" title={$t("app.screens.EarnTools.close_the_jar", "Close the jar")} disabled={busy} style={{ marginTop: 8 }} onPress={() => setAsk('close')} /> : null}{yes('close', 'The jar and its count go. What was paid to you stays yours.', 'Close it', () => send('DELETE', '/me/tip-jar', undefined, 'Closed'))}
  </> : <>
    <Section title={$t("app.screens.EarnTools.pause_tips", "Pause tips")}><Text style={T.body}>{a.paused ? 'Tips to you are paused.' : 'Tips to you are on.'}</Text>{a.paused ? <Btn title={$t("app.screens.EarnTools.take_tips_again", "Take tips again")} disabled={busy} style={{ marginTop: 8 }} onPress={() => send('PUT', '/me/monetisation/pause', { paused: false, reason: '' }, 'Tips are on again')} /> : ask !== 'pause' ? <Btn kind="ghost" title={$t("app.screens.EarnTools.pause_tips", "Pause tips")} disabled={busy} style={{ marginTop: 8 }} onPress={() => setAsk('pause')} /> : null}{yes('pause', PAUSE, 'Pause tips', () => send('PUT', '/me/monetisation/pause', { paused: true, reason: '' }, 'Paused'))}</Section>
    <Section title={$t("app.screens.EarnTools.my_refund_policy", "My refund policy")}><Text style={T.small}>{$t("app.screens.EarnTools.shown_before_anybody_pays_you_vibeloop_s", "Shown before anybody pays you. LoopVib’s own refund rules always apply as well; this can’t make them weaker.")}</Text><Field label={$t("app.screens.EarnTools.refunds_within_how_many_days_0_to_30", "Refunds within how many days (0 to 30)")} value={days} onChangeText={setDays} keyboardType="number-pad" maxLength={2} /><Field label={$t("app.screens.EarnTools.in_your_words", "In your words")} value={text} onChangeText={setText} maxLength={600} multiline /><Btn title={busy ? 'Saving…' : 'Save'} disabled={busy} onPress={saveRules} /></Section>
  </>;
}
function Gifts() {
  const [d, setD] = useState<'received' | 'sent'>('received'); const [xs, setXs] = useState<{ gifts: GiftRow[]; tips: TipRow[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0);
  useEffect(() => { let live = true; setXs(null); setErr(null); Promise.all([call<GiftRow[]>('GET', `/me/gifts?direction=${d}`), call<TipRow[]>('GET', `/me/tips?direction=${d}`)]).then(([gifts, tips]) => live && setXs({ gifts, tips })).catch(e => live && setErr(e.message)); return () => { live = false; }; }, [d, n]);
  const row = (id: string, line: string, note: string | null) => <Card key={id} style={{ marginBottom: 8 }}><Text style={T.body}>{line}</Text>{note ? <Text style={T.small}>{note}</Text> : null}</Card>;
  return <><Segmented value={d} onChange={setD as any} options={[{ key: 'received', label: 'Received' }, { key: 'sent', label: 'Sent' }] as any} />
    {err ? <LoadError msg={err} onRetry={() => setN(n + 1)} /> : !xs ? <ListLoading style={{ marginTop: 24 }} /> : <>
      <Section title={$t("app.screens.EarnTools.gifts", "Gifts")}>{xs.gifts.length ? xs.gifts.map(g => row(g.id, giftLine(g), g.message)) : <Text style={T.small}>{$t("app.screens.EarnTools.none_yet", "None yet.")}</Text>}</Section>
      <Section title={$t("app.screens.EarnTools.tips", "Tips")}>{xs.tips.length ? xs.tips.map(t => row(t.orderId, tipLine(t), t.note)) : <Text style={T.small}>{$t("app.screens.EarnTools.none_yet", "None yet.")}</Text>}</Section></>}</>;
}
/** On a creator's profile: jar, gifts, and the creator's refund rule BEFORE anything is paid. Nothing when there is nothing. */
export function Support({ creatorId, name, show }: { creatorId: string; name: string; show: any }) {
  const on = useMoney(undefined, 'gift'); const [a, setA] = useState<JarAnswer | null>(null); const [gifts, setGifts] = useState<Gift[]>([]); const [pick, setPick] = useState<Gift | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; setA(null); setGifts([]); setPick(null); if (on) { call<JarAnswer>('GET', `/creators/${creatorId}/tip-jar`).then(r => live && setA(r)).catch(() => {}); call<Gift[]>('GET', '/earn/gifts').then(r => live && setGifts(Array.isArray(r) ? r : [])).catch(() => {}); } return () => { live = false; }; }, [on, creatorId]);
  if (!on || !a || (!a.jar && !gifts.length)) return null; // their refund rule not read: nothing is sold
  const send = async () => { if (!pick || busy) return; setBusy(true); try { await checkout('/earn/gifts/send', { to: creatorId, giftId: pick.id, message: message(msg) }, show); setPick(null); setMsg(''); } finally { setBusy(false); } };
  return <Section title={$t("app.screens.EarnTools.support", "Support")}>{a?.jar ? <Card style={{ marginBottom: 8 }}><Text style={T.h3}>{a.jar.title}</Text><Text style={T.small}>{jarLine(a.jar)}</Text><Bar p={barWidth(a.jar)} /></Card> : null}
    {gifts.length ? <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{gifts.map(g => <Btn key={g.id} small kind={pick?.id === g.id ? 'prism' : 'ghost'} title={`${g.name} ${rupees(g.price)}`} disabled={busy} onPress={() => setPick(pick?.id === g.id ? null : g)} />)}</View> : null}
    {pick ? <Card style={{ marginTop: 8 }}><Field label={$t("app.screens.EarnTools.message_optional", "Message (optional)")} value={msg} onChangeText={setMsg} maxLength={140} /><Text style={[T.body, { marginVertical: 8 }]}>{askGift(pick, name)}</Text><Text style={[T.small, { marginBottom: 8 }]}>{policyLine(a?.refundPolicy ?? null)}</Text><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small title={busy ? 'Opening…' : `Pay ${rupees(pick.price)}`} disabled={busy} onPress={send} /><Btn small kind="ghost" title={$t("app.screens.EarnTools.back", "Back")} disabled={busy} onPress={() => setPick(null)} /></View></Card> : null}</Section>;
}
