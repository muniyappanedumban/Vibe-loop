// One help page for buyers, stores and delivery people (server: shop_help.py). RAJI answers from the person's own orders and our help pages; a person is always one tap away.
// Route: ShopHelp { from?: 'buyer' | 'store' | 'driver', id?: store, part?: order part, product?, ask?: the first question }
import { inkOn } from '../lib/contrast';
import React, { useEffect, useRef, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import * as Speech from 'expo-speech';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { uploadMedia } from '../lib/uploads';
import { C, R, S, T } from '../theme/tokens';
import { hereFor } from '../lib/hereFor';
import { openOwnById } from '../lib/ownApps';
import { keep, type HelpAnswer, type HelpRow } from './storeApi';
import { Pic, failed, hasPage, useLoad, wrap, goTo } from './storeKit';
import { hostOf } from './storeRules';

const K = 'app.shop.store.';

type Side = 'buyer' | 'store' | 'driver' | 'own' | 'lift' | 'liftDriver'; type Line = { me: true; text: string } | ({ me: false; asked: string } & HelpAnswer);
const FIRST: Record<Side, () => string[]> = {
  buyer: () => [$t(K + 'hq_where', 'Where is my order?'), $t(K + 'hq_bad', 'Something is wrong with my order'), $t(K + 'hq_back', 'I want my money back'), $t(K + 'hq_cancel', 'Cancel my order')],
  store: () => [$t(K + 'hq_today', 'What is there to do today?'), $t(K + 'hq_stock', 'What will run out?'), $t(K + 'hq_money', 'Where is my money?'), $t(K + 'hq_week', 'How was last week?')],
  own: () => [$t(K + 'hq_plan', 'I want dinner and an auto, home by 8'), $t(K + 'hq_food', 'Where is my food?'), $t(K + 'hq_late', 'My food is late'), $t(K + 'hq_miss', 'Something is missing'), $t(K + 'hq_much', 'I paid too much'), $t(K + 'hq_find', 'The driver cannot find me'), $t(K + 'hq_spent', 'What did I spend?'), $t(K + 'hq_safe', 'I do not feel safe')],
  lift: () => [$t(K + 'hl_go', 'I must be in town at 7. Find something cheap'), $t(K + 'hl_where', 'Where is my lift?'), $t(K + 'hl_parcel', 'Where is my parcel?'), $t(K + 'hl_absent', 'The driver did not come'), $t(K + 'hq_much', 'I paid too much'), $t(K + 'hq_safe', 'I do not feel safe')],
  liftDriver: () => [$t(K + 'hl_new', 'Read the new requests'), $t(K + 'hl_next', 'What is next?'), $t(K + 'hl_earn', 'What did I earn today?'), $t(K + 'hl_whynot', 'Why can’t I get requests?'), $t(K + 'hq_safe', 'I do not feel safe')],
  driver: () => [$t(K + 'hq_earn', 'What did I earn this week?')] };

export function ShopHelp({ navigation, route }: any) {
  const p = route?.params ?? {}, side: Side = p.from === 'store' || p.from === 'driver' || p.from === 'own' || p.from === 'lift' || p.from === 'liftDriver' ? p.from : 'buyer', storeId = side === 'store' && p.id ? String(p.id) : undefined;
  const h = useLoad(() => keep.help(), []), ownRaji = useSwitch('ownRaji'), liftRaji = useSwitch('liftRaji'), lift = side === 'lift' || side === 'liftDriver', apart = lift || side === 'own', ownOn = lift ? liftRaji : ownRaji, guides = useSwitch('shopGuides'); const { toast, show } = useToast(); const [q, setQ] = useState(''), [lines, setLines] = useState<Line[]>([]), [busy, setBusy] = useState(false); const asked = useRef(false), live = useRef(true);
  const ask = async (text: string, url?: string) => { if (busy || (!url && text.trim().length < 2)) return; setBusy(true); if (text) setLines(l => [...l, { me: true, text: text.trim() }]); setQ('');
    try { const r = await (lift ? keep.liftAsk({ ...(url ? { url } : { text: text.trim().slice(0, 300) }), side: side === 'lift' ? 'person' : 'driver', at: side === 'lift' ? await hereFor() : null }) : side === 'own' ? keep.ownAsk(url ? { url } : { text: text.trim().slice(0, 300) }) : keep.ask({ ...(url ? { url } : { text: text.trim().slice(0, 300) }), side, storeId, partId: p.part ? String(p.part) : undefined, productId: p.product ? String(p.product) : undefined })); if (!live.current) return;
      setLines(l => [...l, ...(r.heard ? [{ me: true as const, text: r.heard }] : []), { me: false, asked: r.heard || text, ...r }]); if (r.speak?.engine === 'device' && r.speak.text) Speech.speak(r.speak.text, { language: r.speak.lang, rate: r.speak.rate ?? 1 }); }
    catch (e) { if (live.current) { setQ(text); show(failed(e), 'err'); } } finally { if (live.current) setBusy(false); } };
  const rec = useVoiceRecorder(async f => { try { const up = await uploadMedia(f.uri, 'audio/m4a', 'voice.m4a'); ask('', up.url); } catch (e) { show(failed(e), 'err'); } }, m => show(m, 'err'));
  useEffect(() => () => { live.current = false; Speech.stop(); }, []); useEffect(() => { if ((apart ? ownOn : h.v?.raji) && p.ask && !asked.current) { asked.current = true; ask(String(p.ask)); } }, [h.v]);
  const go = async (r: HelpRow) => { if (r.app) { if (!(await openOwnById(r.app).catch(() => false))) show($t(K + 'h_noapp', 'The app can not be opened here right now.'), 'err'); } else if (r.url) { if (await confirm({ title: $t(K + 'p_out_t', 'Open {host}?').replace('{host}', hostOf(r.url)), message: $t(K + 'h_out', 'This page is not from LoopVib.'), ok: $t(K + 'p_out_ok', 'Open') })) Linking.openURL(r.url).catch(() => {}); } else if (r.to) navigation.navigate(r.to, r.params); };
  const person = () => { const said = lines.filter((l): l is { me: true; text: string } => l.me).map(l => l.text); navigation.navigate('ContactSupport', { subject: said[said.length - 1] ?? '', details: lines.map(l => (l.me ? l.text : `RAJI: ${l.say}`)).join('\n') }); };
  const d = h.v, raji = apart ? ownOn : d?.raji, spoken = apart ? raji : d?.voice, can = (to: string) => hasPage(navigation, to); const name = d?.stores.find(s => s.id === storeId)?.name;
  return <View style={{ flex: 1 }}><Screen><Header title={side === 'store' ? $t(K + 'h_store', 'Help for my store') : $t(K + 'help', 'Help')} sub={name ?? (raji ? $t(K + 'h_sub', 'RAJI answers day and night') : undefined)} />
    {lines.map((l, i) => l.me ? <View key={i} style={{ alignSelf: 'flex-end', maxWidth: '85%', backgroundColor: C.violet, borderRadius: R.lg, padding: S.md, marginBottom: S.sm }}><Text style={[T.body, { color: inkOn(C.violet) }]}>{l.text}</Text></View>
      : <View key={i} style={{ marginBottom: S.md }} accessibilityLiveRegion="polite"><View style={{ alignSelf: 'flex-start', maxWidth: '92%', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, borderRadius: R.lg, padding: S.md }}><Text style={T.body}>{l.say}</Text>{l.from ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'h_page', 'From the help page “{x}”').replace('{x}', l.from)}</Text> : null}</View>
        {l.rows.some(r => r.app || r.url || can(r.to)) ? <Card style={{ marginTop: S.sm }}>{l.rows.filter(r => r.app || r.url || can(r.to)).map((r, n) => <Row key={n} title={r.title} sub={r.sub || undefined} onPress={() => go(r)} right={r.price || r.picture ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>{r.price ? <Text style={[T.body, { fontWeight: '700' }]}>{inr(r.price)}</Text> : null}{r.picture ? <Pic uri={r.picture} size={48} /> : null}</View> : undefined} />)}</Card> : null}
        {i === lines.length - 1 && (l.chips.length || l.person) ? <View style={[wrap, { marginTop: S.sm }]}>{l.chips.filter(c => can(c.to)).map(c => <Chip key={c.label} label={c.label} onPress={() => navigation.navigate(c.to, c.params)} />)}{l.person ? <Btn small title={$t(K + 'h_person', 'Write to a person')} onPress={person} /> : null}</View> : null}</View>)}
    {busy ? <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'h_looking', 'Looking…')}</Text> : null}
    {side === 'own' && raji ? <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'h_own', 'RAJI gets it ready. You press and pay in the app. A person there decides about money back.')}</Text> : null}
    {lift && raji ? <Text style={[T.small, { marginBottom: S.md }]}>{side === 'lift' ? $t(K + 'h_lift', 'RAJI looks and explains. You choose, book and pay yourself. Your place is used for the answer and not kept.') : $t(K + 'h_liftd', 'RAJI reads and explains. You say yes or no yourself.')}</Text> : null}
    {raji ? <Card style={{ marginBottom: S.md }}><Field label={lines.length ? $t(K + 'h_more', 'Ask something else') : $t(K + 'h_ask', 'Ask anything')} value={q} onChangeText={setQ} maxLength={300} onSubmitEditing={() => ask(q)} returnKeyType="send" placeholder={side === 'buyer' ? $t(K + 'h_ph', 'A cotton sari below 1,000') : undefined} />
      <View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'h_send', 'Ask')} disabled={busy || q.trim().length < 2 || !online()} onPress={() => ask(q)} />{spoken ? <Btn small kind={rec.on ? 'danger' : 'ghost'} icon="mic" title={rec.on ? $t(K + 'h_stop', 'Stop') : $t(K + 'h_speak', 'Speak')} disabled={busy} onPress={() => (rec.on ? rec.stop() : rec.start())} /> : null}{lines.length ? <Btn small kind="ghost" title={$t(K + 'h_person', 'Write to a person')} onPress={person} /> : null}</View>
      {!lines.length ? <View style={[wrap, { marginTop: S.md }]}>{FIRST[side]().map(x => <Chip key={x} label={x} onPress={() => ask(x)} />)}</View> : null}</Card> : null}
    {!d ? <LoadState loading={!h.err} err={h.err} onRetry={h.load} offline={!online()} /> : null}
    {d ? <><Card>{d.order && side === 'buyer' && can('ShopOrder') ? <Row icon="archive" title={$t(K + 'h_order', 'My order')} sub={d.order.say} onPress={() => goTo(navigation, 'ShopOrder', { id: d.order!.id })} /> : null}{side === 'buyer' && can('ShopOrders') ? <Row icon="shop" title={$t(K + 'h_orders', 'All my orders')} onPress={() => goTo(navigation, 'ShopOrders')} /> : null}
        {d.stores.length ? <Row icon="shop" title={d.stores.length === 1 ? d.stores[0].name : $t(K + 'h_stores', 'My stores')} sub={$t(K + 'h_mystore', 'Orders, stock and money')} onPress={() => (d.stores.length === 1 ? navigation.navigate('ShopStoreHome', { id: d.stores[0].id }) : navigation.navigate('ShopStores'))} /> : null}
        {d.driver && can('ShopDriverMoney') ? <Row icon="wallet" title={$t(K + 'h_drive', 'My delivery money')} onPress={() => goTo(navigation, 'ShopDriverMoney')} /> : null}{guides ? <Row icon="play" title={$t(K + 'guides', 'Guides')} onPress={() => navigation.navigate('ShopGuides', { side, store: storeId })} /> : null}<Row icon="shield" title={$t(K + 'h_account', 'My account and safety')} onPress={() => navigation.navigate('SafetyCentre')} /></Card>
      <Card style={{ marginTop: S.md }}><Row icon="text" title={$t(K + 'h_tickets', 'My tickets')} sub={d.tickets ? $t(K + 'h_open', '{n} open').replace('{n}', String(d.tickets)) : undefined} onPress={() => navigation.navigate('SpeakUp', { tab: 'mine' })} /><Row icon="chat" title={$t(K + 'h_contact', 'Write to a person')} onPress={person} /><Row icon="flag" title={$t(K + 'h_danger', 'In danger?')} sub={$t(K + 'h_112', 'Call 112')} onPress={() => Linking.openURL('tel:112').catch(() => {})} /></Card></> : null}</Screen>{toast}</View>;
}
