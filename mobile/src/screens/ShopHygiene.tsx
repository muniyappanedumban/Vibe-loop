// Kitchen hygiene checks (owner 21 Dec; server backend/app/shop_hygiene.py, shopHygiene OFF). The store sends 6 photos taken with the live
// camera; RAJI looks first; a person decides. Route params: { id: store id }.
import React, { useCallback, useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Text, View, Pressable } from 'react-native';
import { useRoute } from '@react-navigation/native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { pickMedia, uploadPicked } from '../lib/media';
import { Screen, Header, Card, Btn, Field, LoadState } from '../components/UI';
import { MissingParam } from '../components/RouteGuard';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.ShopHygiene.';
type Check = { id: string; how: 'fixed' | 'random'; status: string; statusName: string; msLeft: number | null; slots: { name: string; sent: boolean }[]; raji: { slot: string; why: string }[]; step?: string | null; decision?: string | null };
const hm = (ms: number) => { const m = Math.ceil(ms / 60000); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };

export function ShopHygiene({ navigation }: any) {
  const sid = (useRoute<any>().params ?? {}).id as string | undefined;
  const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<number | null>(null); const [why, setWhy] = useState('');
  const load = useCallback(() => { setErr(null); if (sid) call<any>('GET', `/shop/stores/${sid}/hygiene`).then(r => { setD(r); setErr(null); }).catch(e => setErr(e?.message ?? 'Error')); }, [sid]);
  useEffect(load, [load]);
  if (!sid) return <MissingParam navigation={navigation} what="Store" />;
  const items: Check[] = d?.items ?? []; const now = items.find(c => c.status === 'open' || c.status === 'fix');
  const shoot = async (c: Check, i: number) => {
    const p = await pickMedia('camera', 'images'); if (!p) return;      // live camera only: the server also checks
    setBusy(i);
    try { const up = await uploadPicked(p); await call('PUT', `/shop/stores/${sid}/hygiene/${c.id}/photos/${i}`, { url: up.url, takenAt: Date.now(), camera: true }); load(); }
    catch (e: any) { setErr(e?.message ?? 'Error'); } finally { setBusy(null); }
  };
  const send = (c: Check) => call('POST', `/shop/stores/${sid}/hygiene/${c.id}/send`).then(load).catch(e => setErr(e?.message ?? 'Error'));
  const appeal = (c: Check) => call('POST', `/shop/stores/${sid}/hygiene/${c.id}/appeal`, { why }).then(() => { setWhy(''); load(); }).catch(e => setErr(e?.message ?? 'Error'));
  return <Screen><Header title={$t(K + 'title', 'Kitchen check')} sub={$t(K + 'sub', 'Six photos, twice a week. A person decides.')} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
    {d?.blocked || d?.hidden ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{d.blocked ? $t(K + 'blocked', 'Your store is blocked') : $t(K + 'hidden', 'Buyers can’t see your store now')}</Text><Text style={T.small}>{$t(K + 'hidden_note', 'Send a clean check, or ask for a second look.')}</Text></Card> : null}
    {d?.warnings ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'strikes', 'Strikes in the last weeks: {n}').replace('{n}', String(d.warnings))}</Text> : null}
    {now ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{now.how === 'random' ? $t(K + 'random', 'Random check') : $t(K + 'fixed', 'This week’s check')}</Text>
      {now.msLeft != null ? <Text style={T.small}>{$t(K + 'left', 'Send within {t}').replace('{t}', hm(now.msLeft))}</Text> : null}
      <View style={{ marginTop: S.sm, gap: S.sm }}>
        {now.slots.map((sl, i) => <Pressable key={sl.name} accessibilityRole="button" onPress={() => shoot(now, i)} disabled={busy != null} style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderBottomWidth: 1, borderColor: C.line }}>
          <Text style={T.body}>{sl.name}</Text><Text style={[T.small, { color: sl.sent ? linkInk() : C.inkSoft, fontWeight: '700' }]}>{busy === i ? $t(K + 'sending', 'Sending…') : sl.sent ? $t(K + 'sent', 'Sent') : $t(K + 'take', 'Take photo')}</Text></Pressable>)}
      </View>
      <Btn title={$t(K + 'send', 'Send for check')} disabled={now.slots.some(x => !x.sent)} onPress={() => send(now)} style={{ marginTop: S.md }} />
    </Card> : d ? <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'none', 'No check open now. You’ll get a message when one opens.')}</Text> : null}
    {items.filter(c => c !== now).slice(0, 8).map(c => <Card key={c.id} style={{ marginBottom: S.sm }}>
      <Text style={T.body}>{c.statusName}{c.step ? ` · ${c.step}` : ''}</Text>
      {c.raji.length ? <Text style={T.small}>{c.raji.map(f => `${f.slot}: ${f.why}`).join('\n')}</Text> : null}
      {c.decision ? <Text style={T.small}>{c.decision}</Text> : null}
      {c.status === 'fix' || c.status === 'late' ? <View style={{ marginTop: S.sm, gap: S.sm }}><Field value={why} onChangeText={setWhy} placeholder={$t(K + 'why', 'Why should a person look again?')} />
        <Btn small kind="ghost" title={$t(K + 'appeal', 'Ask for a second look')} disabled={why.trim().length < 3} onPress={() => appeal(c)} /></View> : null}
    </Card>)}
  </Screen>;
}
