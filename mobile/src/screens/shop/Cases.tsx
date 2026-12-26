// A warning, money taken off or a stop in the shop: what happened, the proof, and "my side" (server: backend/app/shop_cases.py).
// Never behind the shop's switch: somebody who was warned can always read it and answer. A person decides, never a machine.
import { vfs, vsp } from '../../theme/tokens';
import React, { useCallback, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../../components/UI';
import { call, online } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { date, dateTime, inr } from '../../lib/locale';
import { pickMany } from '../../lib/media';
import { uploadMedia } from '../../lib/uploads';
import { canSend, caseNow, casesInOrder, MOST_PHOTOS, type CaseNow, type ShopCase as One, type ShopCaseFull } from '../../lib/shopCaseRules';
import { mediaUri } from '../../lib/mediaUri';

const failed = (e: any): string => e?.message ?? $t('app.shop.failed', 'That didn’t work. Try again.');
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };
const ink = { color: C.ink }; const head = { color: C.ink, fontWeight: '700' as const, fontSize: vfs(16) };
const titleOf = (c: One) => ({ warning: $t('app.shop.case.warning', 'A warning'), hide: $t('app.shop.case.hide', 'Taken out of the shop'), money: c.state === 'decided' ? $t('app.shop.case.money', 'Money taken off') : $t('app.shop.case.money_ask', 'Money may be taken off'), block: c.state === 'decided' ? $t('app.shop.case.block', 'Account stopped') : $t('app.shop.case.block_ask', 'Account may be stopped') })[c.kind];
const nowText = (c: One, n: CaseNow) => ({
  answer: $t('app.shop.case.n_answer', 'You can tell your side until {d}').replace('{d}', c.answerBy ? date(c.answerBy) : ''), late: $t('app.shop.case.n_late', 'Your time to answer has passed. You can still write until a person decides'),
  understood: $t('app.shop.case.n_understood', 'You said: I understand'), reading: $t('app.shop.case.n_reading', 'A person is reading your side'),
  stands: $t('app.shop.case.n_stands', 'Decided by a person'), final: $t('app.shop.case.n_final', 'Final answer: it stays'), back: $t('app.shop.case.n_back', 'You were right. This is taken back') })[n];
/** What it means for the person, in one line. */
const meansText = (c: One) => c.state === 'dropped' ? '' : c.kind === 'warning' ? $t('app.shop.case.m_warning', 'Nothing is taken off your money.')
  : c.kind === 'hide' ? (c.state === 'decided' ? $t('app.shop.case.m_hidden', 'Buyers don’t see it any more.') : $t('app.shop.case.m_hide', 'Buyers don’t see it until a person has decided.'))
  : c.kind === 'money' ? (c.state === 'decided' ? $t('app.shop.case.m_taken', 'It came out of your LoopVib wallet. Nothing else was touched.') : $t('app.shop.case.m_money', 'Nothing is taken before a person has decided.'))
  : c.state !== 'decided' ? $t('app.shop.case.m_block', 'You can go on until a person has decided.')
  : c.about === 'buyer' ? $t('app.shop.case.m_buyer', 'You can’t place new orders. Your old orders, bills, help and money back stay open.') : $t('app.shop.case.m_stopped', 'No new orders or jobs come. Open ones go on to their end, and what you earned is still paid.');

export function useGet<A>(path: string) {
  const [d, setD] = useState<A | null>(null); const [err, setErr] = useState<string | null>(null); const n = useRef(0);
  const load = useCallback(async () => { const me = ++n.current; setErr(null); try { const r = await call<A>('GET', path); if (me === n.current) setD(r); } catch (e) { if (me === n.current) setErr(failed(e)); } }, [path]);
  useFocusEffect(useCallback(() => { load(); return () => { n.current++; }; }, [load]));
  return { d, put: (x: A) => { n.current++; setD(x); }, load, state: !d ? <LoadState loading={!err} err={err} offline={!!err && !online()} onRetry={load} /> : null };
}

export function ShopCases({ navigation }: any) {
  const { d, load, state } = useGet<{ items: One[] }>('/shop/cases'); const now = Date.now();
  return <Screen onRefresh={load}><Header title={$t('app.shop.case.list', 'Warnings in the shop')} sub={$t('app.shop.case.list_sub', 'What happened, and your side')} />{state}
    {d && !d.items.length ? <LoadState empty={$t('app.shop.case.none', 'Nothing here. No warnings.')} /> : null}
    {d?.items.length ? <Card style={{ paddingVertical: vsp(4) }}>{casesInOrder(d.items, now).map(c => <Row key={c.id} icon={c.kind === 'warning' ? 'flag' : 'shield'} title={`${titleOf(c)}: ${c.mistake}`} sub={`${c.name}. ${nowText(c, caseNow(c, now))}`} onPress={() => navigation.navigate('ShopCase', { id: c.id })} />)}</Card> : null}
  </Screen>;
}

/** On "Account standing": only for somebody who has one. */
export function ShopCasesRow({ navigation }: any) {
  const [n, setN] = useState(0); useFocusEffect(useCallback(() => { let on = true; call<{ items: One[] }>('GET', '/shop/cases').then(r => { if (on) setN(r.items.length); }).catch(() => {}); return () => { on = false; }; }, []));
  return n ? <Card style={{ marginTop: S.md }}><Row icon="shop" title={$t('app.shop.case.list', 'Warnings in the shop')} sub={String(n)} onPress={() => navigation.navigate('ShopCases')} /></Card> : null;
}

function Photos({ urls }: { urls: string[] }) {
  const [big, setBig] = useState<string | null>(null);
  return <View style={{ gap: S.sm }}><View style={wrap}>{urls.map((u, i) => <Pressable key={u} accessibilityRole="imagebutton" accessibilityState={{ expanded: big === u }} accessibilityLabel={$t('app.shop.case.photo', 'Photo {n}').replace('{n}', String(i + 1))} onPress={() => setBig(big === u ? null : u)}><Image source={{ uri: mediaUri(u) ?? u }} style={{ width: 88, height: 88, borderRadius: 14, backgroundColor: C.line }} /></Pressable>)}</View>
    {big ? <Image accessibilityLabel={$t('app.shop.case.photo_big', 'The photo, larger')} source={{ uri: mediaUri(big) ?? big }} resizeMode="contain" style={{ width: '100%', height: 320, borderRadius: 18, backgroundColor: C.line }} /> : null}</View>;
}

export function ShopCase({ route }: any) {
  const id = encodeURIComponent(String(route?.params?.id ?? '')); const { d, put, load, state } = useGet<ShopCaseFull>(`/shop/cases/${id}`); const { toast, show } = useToast();
  const [write, setWrite] = useState(false); const [text, setText] = useState(''); const [pics, setPics] = useState<{ uri: string; url: string }[]>([]); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const add = () => run(async () => { for (const m of await pickMany('gallery', { allow: 'images', max: MOST_PHOTOS - pics.length })) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; setPics(x => [...x, { uri: m.uri, url }]); } });
  const send = () => run(async () => { put(await call<ShopCaseFull>('POST', `/shop/cases/${id}/answer`, { text: text.trim(), photos: pics.map(x => x.url) })); setWrite(false); setText(''); setPics([]); show($t('app.shop.case.sent', 'Sent. A person reads it')); });
  const ok = () => run(async () => { put(await call<ShopCaseFull>('POST', `/shop/cases/${id}/ok`, {})); });
  const said = d?.steps.filter(x => (x.what === 'decided' || x.what === 'dropped') && x.why) ?? [];
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={d ? titleOf(d) : $t('app.shop.case.one', 'Warning')} sub={d?.name} />{state}
    {d ? <>
      <Card style={{ gap: S.sm, marginBottom: S.md }}><Text style={head}>{d.mistake}</Text><Text style={ink}>{d.reason}</Text>
        {d.kind === 'warning' && d.number && d.state !== 'dropped' ? <Text style={T.small}>{$t('app.shop.case.number', 'Warning {a} of {b}').replace('{a}', String(d.number)).replace('{b}', String(d.of))}</Text> : null}
        {d.penalty ? <Text style={{ color: C.ink, fontWeight: '800', fontSize: vfs(22) }}>{inr(d.penalty)}</Text> : null}
        <Text style={T.small}>{dateTime(d.at)}</Text></Card>
      <Card style={{ gap: S.xs, marginBottom: S.md }}><Text accessibilityLiveRegion="polite" style={head}>{nowText(d, caseNow(d, Date.now()))}</Text>{meansText(d) ? <Text style={ink}>{meansText(d)}</Text> : null}{said.map((x, i) => <Text key={i} style={ink}>{x.why}</Text>)}</Card>
      {d.proof.length || d.more ? <Card style={{ gap: S.sm, marginBottom: S.md }}><Text style={head}>{$t('app.shop.case.proof', 'Photos of that order')}</Text>{d.proof.length ? <Photos urls={d.proof} /> : null}{d.more ? <Text style={T.small}>{$t('app.shop.case.more', 'Photos only our team can see: {n}').replace('{n}', String(d.more))}</Text> : null}</Card> : null}
      {d.answers.map((a, i) => <Card key={i} style={{ gap: S.sm, marginBottom: S.md }}><Text style={head}>{$t('app.shop.case.mine', 'My side')}</Text><Text style={ink}>{a.text}</Text>{a.photos.length ? <Photos urls={a.photos} /> : null}<Text style={T.small}>{dateTime(a.at)}</Text></Card>)}
      {write && d.canAnswer ? <Card style={{ gap: S.sm }}><Field label={$t('app.shop.case.what', 'What happened?')} value={text} maxLength={2000} multiline onChangeText={setText} />
        {pics.length ? <View style={wrap}>{pics.map((x, i) => <Pressable key={x.url} accessibilityRole="button" accessibilityLabel={$t('app.shop.case.remove', 'Remove photo {n}').replace('{n}', String(i + 1))} onPress={() => setPics(a => a.filter(y => y !== x))}><Image source={{ uri: x.uri }} style={{ width: 72, height: 72, borderRadius: 12 }} /></Pressable>)}</View> : null}
        {pics.length < MOST_PHOTOS ? <View style={wrap}><Chip label={$t('app.shop.case.add', 'Add photos')} onPress={add} /></View> : null}
        <Text style={T.small}>{$t('app.shop.case.once', 'You can send this once. Somebody who didn’t decide before reads it.')}</Text>
        <View style={wrap}><Btn small title={$t('app.shop.case.send', 'Send')} disabled={busy || !canSend(text)} onPress={send} /><Btn small kind="ghost" title={$t('app.shop.case.cancel', 'Cancel')} disabled={busy} onPress={() => setWrite(false)} /></View></Card> : null}
      {!write && (d.canAccept || d.canAnswer) ? <View style={wrap}>{d.canAccept ? <Btn small title={$t('app.shop.case.ok', 'I understand')} disabled={busy} onPress={ok} /> : null}{d.canAnswer ? <Btn small kind="ghost" title={$t('app.shop.case.no', 'This is not right')} disabled={busy} onPress={() => setWrite(true)} /> : null}</View> : null}
    </> : null}</Screen>{toast}</View>;
}
