// Stamp card (LoopVib Business row 15; features.loopvibBusiness + bizStampCard, OFF). The shop sets one card and gives a stamp to a customer
// who JOINED the card themselves; a full card is the shop's own promise of a reward. No money, no points with a value, nothing is paid here.
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';

const K = 'app.screens.BusinessStamps.';
const useOn = () => useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).bizStampCard === true);
type Mine = { stamps: number; need: number; reward: string; full: boolean; used: number };
type ShopCard = { on: boolean; need: number; reward: string; joined: number; perDay: number; note: string };
const count = (m: Mine) => $t(K + 'count', '{n} of {need} stamps').replace('{n}', String(m.stamps)).replace('{need}', String(m.need));
/** The stamps as a row of dots, read out as a count. */
const Dots = ({ m }: { m: Mine }) => <View accessibilityLabel={count(m)} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
  {Array.from({ length: m.need }, (_, i) => <View key={i} style={{ width: 22, height: 22, borderRadius: 11, borderWidth: 2, borderColor: C.violet, backgroundColor: i < m.stamps ? C.violet : 'transparent' }} />)}</View>;

/** The owner's screen: the card, a stamp for a customer by their name, and "reward given". */
export function BusinessStampCard() {
  const on = useOn(); const { toast, show } = useToast(); const [d, setD] = useState<ShopCard | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [need, setNeed] = useState('8'); const [reward, setReward] = useState(''); const [cardOn, setCardOn] = useState(false); const [who, setWho] = useState(''); const [last, setLast] = useState<(Mine & { handle: string }) | null>(null);
  const take = (c: ShopCard) => { setD(c); setNeed(String(c.need)); setReward(c.reward); setCardOn(c.on); };
  const load = useCallback(() => { setErr(null); call<ShopCard>('GET', '/me/stamp-card').then(c => { take(c); setErr(null); }).catch(e => setErr(e?.message ?? 'Not loaded')); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const title = $t(K + 'title', 'Stamp card');
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={['loopvibBusiness', 'bizStampCard']} /></Screen>;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'Not done. Try again.'), 'err'); } finally { setBusy(false); } };
  const n = Math.max(3, Math.min(20, parseInt(need, 10) || 8));
  const save = () => run(async () => { take({ ...(d as ShopCard), ...(await call<ShopCard>('PUT', '/me/stamp-card', { on: cardOn, need: n, reward: reward.trim() })) }); show($t(K + 'saved', 'Saved')); });
  const give = (path: 'stamp' | 'used') => run(async () => { const r = path === 'stamp' ? await call<Mine & { handle: string }>('POST', '/me/stamp-card/stamp', { handle: who.trim() }) : await call<Mine & { handle: string }>('POST', '/me/stamp-card/used', { handle: who.trim() }); setLast(r); show(path === 'stamp' ? $t(K + 'stamped', 'Stamp given') : $t(K + 'marked', 'Marked as given')); });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={d ? $t(K + 'joined', '{n} customers joined').replace('{n}', String(d.joined)) : undefined} />
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'your_card', 'Your card')}</Text>
        <ToggleRow label={$t(K + 'card_on', 'Customers can join')} value={cardOn} onChange={setCardOn} />
        <Field label={$t(K + 'need', 'Stamps for a full card (3 to 20)')} value={need} onChangeText={setNeed} keyboardType="number-pad" maxLength={2} />
        <Field label={$t(K + 'reward', 'What the customer gets')} placeholder={$t(K + 'reward_hint', 'One free tea')} value={reward} onChangeText={setReward} maxLength={80} />
        <Btn small title={$t(K + 'save', 'Save')} disabled={busy || (cardOn && reward.trim().length < 3)} onPress={save} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></Card>
      <Card style={{ marginBottom: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'give', 'Give a stamp')}</Text>
        <Text style={T.small}>{$t(K + 'give_sub', 'Ask the customer for their LoopVib name. Only someone who joined your card can get a stamp, {n} a day at most.').replace('{n}', String(d.perDay))}</Text>
        <Field label={$t(K + 'who', "Customer's name")} placeholder="@name" value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={40} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
          <Btn small title={$t(K + 'stamp', 'Give one stamp')} disabled={busy || !d.on || who.trim().length < 2} onPress={() => give('stamp')} />
          <Btn small kind="ghost" title={$t(K + 'used', 'Reward given')} disabled={busy || who.trim().length < 2} onPress={() => give('used')} /></View>
        {!d.on ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'switch_first', 'Switch your card on and save it first.')}</Text> : null}
        {last ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite"><Text style={T.body}>{`${last.handle}: ${count(last)}`}{last.full ? ` · ${$t(K + 'full', 'Full: give the reward')}` : ''}</Text><Dots m={last} /></View> : null}</Card>
      <Text style={[T.small, { color: C.inkSoft }]}>{d.note}</Text></>}
  </Screen>{toast}</View>;
}

/** On a shop's page: the visitor's own card there, or the way to join. Nothing is shown when the shop has no card. */
export function StampCardBlock({ id }: { id: string }) {
  const on = useOn(); const navigation = useNavigation<any>(); const [d, setD] = useState<(Mine & { joined: boolean }) | null>(null); const [tell, setTell] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const path = `/stamp-cards/${encodeURIComponent(id)}`;
  const load = useCallback(() => { call<Mine & { joined: boolean }>('GET', path).then(setD).catch(() => setD(null)); }, [path]);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on || !d) return null;
  const go = (m: 'POST' | 'DELETE') => { if (busy) return; setBusy(true); call<{ tell?: string }>(m, `${path}/join`).then(r => { setTell(r.tell ?? null); load(); }).catch(() => {}).finally(() => setBusy(false)); };
  return <View style={{ marginTop: S.md, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
    <Text style={T.h3}>{$t(K + 'title', 'Stamp card')}</Text>
    <Text style={T.small}>{$t(K + 'offer', '{need} stamps: {reward}').replace('{need}', String(d.need)).replace('{reward}', d.reward)}</Text>
    {d.joined ? <><Dots m={d} /><Text style={[T.small, { marginTop: 4 }]}>{d.full ? $t(K + 'full_you', 'Your card is full. Ask the shop for your reward.') : count(d)}</Text>
      {tell ? <Text style={[T.small, { marginTop: 4 }]} accessibilityLiveRegion="polite">{tell}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        <Btn small kind="ghost" title={$t(K + 'all', 'My stamp cards')} onPress={() => navigation.navigate('MyStamps')} />
        <Btn small kind="ghost" title={$t(K + 'leave', 'Leave this card')} disabled={busy} onPress={() => go('DELETE')} /></View></>
      : <Btn small title={$t(K + 'join', 'Join this card')} disabled={busy} onPress={() => go('POST')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />}
  </View>;
}

/** The customer's own cards at every shop. */
export function MyStamps() {
  const on = useOn(); const [d, setD] = useState<{ items: (Mine & { shop: { id: string; name: string; handle: string }; cardOn: boolean })[]; note: string } | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<any>('GET', '/me/stamps').then(r => { setD(r); setErr(null); }).catch(e => setErr(e?.message ?? 'Not loaded')); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const title = $t(K + 'all', 'My stamp cards');
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={['loopvibBusiness', 'bizStampCard']} /></Screen>;
  return <Screen><Header title={title} />
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : d.items.length ? d.items.map(x => <Card key={x.shop.id} style={{ marginBottom: S.md }}>
      <Row icon="spark" title={x.shop.name} sub={x.cardOn ? $t(K + 'offer', '{need} stamps: {reward}').replace('{need}', String(x.need)).replace('{reward}', x.reward) : $t(K + 'paused', 'The shop has paused this card')} />
      <Dots m={x} /><Text style={[T.small, { marginTop: 4 }]}>{x.full ? $t(K + 'full_you', 'Your card is full. Ask the shop for your reward.') : count(x)}</Text></Card>)
      : <LoadState empty={$t(K + 'none', 'No stamp cards yet. Join one on a shop’s page.')} />}
    {d ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{d.note}</Text> : null}
  </Screen>;
}
