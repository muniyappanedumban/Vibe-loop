// A store's one list, and Grow my store (server own_raji.py; ownStore and ownGrow, OFF). Orders of LoopVib open their own page; orders of another app are answered through that app, which alone decides who has them.
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Btn, Card, Chip, Row, Section, Tag, useToast } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr, clockTime } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { GrowthView } from './StoreGrow';
import { keep, type OneOrder } from './storeApi';
import { Frame, Num, Off, Wait, failed, goTo, hasPage, useLoad, useStore, wrap } from './storeKit';

const K = 'app.shop.store.';
const STATE = (s: string) => ({ new: $t(K + 'ol_new', 'New'), asking: $t(K + 'ol_asking', 'Waiting for the other app'), accepted: $t(K + 'ol_making', 'Being made'), ready: $t(K + 'ol_ready', 'Ready'), picked_up: $t(K + 'ol_way', 'On the way') } as Record<string, string>)[s] ?? s;
const DO = (s: string) => ({ accept: $t(K + 'ol_accept', 'Accept'), refuse: $t(K + 'ol_refuse', 'Not possible'), ready: $t(K + 'ol_isready', 'It is ready'), picked_up: $t(K + 'ol_taken', 'It was picked up'), done: $t(K + 'ol_done', 'Finished') } as Record<string, string>)[s] ?? s;

export function ShopStoreOneList({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('ownStore'), cook = useSwitch('shopKitchen'), shop = useSwitch('shop'), { store } = useStore(id), title = $t(K + 'ol_title', 'All orders in one list'); const l = useLoad(id && on ? () => keep.oneList(id) : null, [id, on]); const { toast, show } = useToast(), [from, setFrom] = useState('all'), [busy, setBusy] = useState(false);
  useEffect(() => { const t = setInterval(l.load, 20000); return () => clearInterval(t); }, [l.load]); if (!on) return <Off title={title} />;
  const v = l.v, all = v?.items ?? [], src = [...new Map(all.map(x => [x.source, x.sourceName])).entries()], rows = all.filter(x => from === 'all' || x.source === from);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e?.status === 409 ? $t(K + 'ol_gone', 'Somebody accepted it in the other app already.') : failed(e), 'err'); } finally { setBusy(false); l.load(); } };
  const step = (x: OneOrder, s: string) => run(async () => { if (s === 'refuse' && !(await confirm({ title: $t(K + 'ol_no_t', 'Say no to order {n}?').replace('{n}', x.number), message: x.title, ok: DO('refuse'), destructive: true }))) return; await keep.ownStep(x.id, s); });
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreOneList" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>
    {v.today.length ? <View style={[wrap, { marginBottom: S.md }]}>{v.today.map(x => <Num key={x.source} big={inr(x.total)} small={$t(K + 'ol_today', '{app} today, {n} orders').replace('{app}', x.name).replace('{n}', String(x.orders))} />)}</View> : null}
    {src.length > 1 ? <View style={[wrap, { marginBottom: S.md }]}><Chip label={`${$t(K + 'ol_all', 'All')} ${all.length}`} active={from === 'all'} onPress={() => setFrom('all')} />{src.map(([k, n]) => <Chip key={k} label={`${n} ${all.filter(x => x.source === k).length}`} active={from === k} onPress={() => setFrom(k)} />)}</View> : null}
    {!rows.length ? <Card><Text style={T.body}>{$t(K + 'ol_none', 'No order is running now.')}</Text></Card> : rows.map(x => <Card key={x.key} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm, alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{`${x.sourceName} ${x.number}`}</Text><Tag label={STATE(x.state)} color={x.state === 'new' ? C.danger : undefined} /></View>
      <Text style={[T.body, { marginTop: 4 }]}>{x.title}</Text><Text style={T.small}>{[x.total != null ? inr(x.total) : '', x.state === 'new' && x.answerBy ? $t(K + 'ol_by', 'answer until {t}').replace('{t}', clockTime(new Date(x.answerBy))) : ''].filter(Boolean).join(', ')}</Text>
      <View style={[wrap, { marginTop: S.md }]}>{x.source === 'loopvib' ? <Btn small title={$t(K + 'ml_order', 'Open the order')} onPress={() => navigation.navigate('ShopStoreOrder', { id, part: x.id })} /> : x.next.map(s => <Btn key={s} small kind={s === 'refuse' ? 'ghost' : undefined} title={DO(s)} disabled={busy} onPress={() => step(x, s)} />)}</View></Card>)}
    {shop && cook ? <Section title={$t(K + 'busy', 'Too much to do?')}><Card><Text style={T.small}>{$t(K + 'ol_busy', 'Adds time to new quick orders in LoopVib. Other apps are set in their own app.')}</Text><View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Btn small kind="ghost" title={$t(K + 'ol_15', 'Add 15 minutes')} disabled={busy} onPress={() => run(async () => { await keep.busy(id, 15); show($t(K + 'ol_15ok', '15 minutes added.')); })} /></View></Card></Section> : null}</> : null}</Frame>{toast}</View>;
}

/** Answers a store sends often, in the person's language of the app. The person reads each one before it goes out. */
const READY = () => [$t(K + 'ra_ready', 'Your order is ready.'), $t(K + 'ra_late', 'Sorry, it takes about 15 minutes longer today.'), $t(K + 'ra_out', 'Sorry, this one is finished for today. Would you like something else?'), $t(K + 'ra_closed', 'We are closed today for the festival. We open again tomorrow.'), $t(K + 'ra_thanks', 'Thank you for your order. Please come again.')];
export function ShopStoreGrow({ route }: any) {
  const nav = useNavigation<any>(), id = String(route?.params?.id ?? ''), on = useSwitch('ownGrow'), offers = useSwitch('shopOffers'), pics = useSwitch('adPictures'), story = useSwitch('storyMaker'), { store } = useStore(id), title = $t(K + 'gr_title', 'Grow my store'); const l = useLoad(id && on ? () => keep.grow(id) : null, [id, on]); const v = l.v; const doors = useSwitch('growthView'), plan = useSwitch('contentPlan');
  if (!on && !doors && !plan) return <Off title={title} />;
  return <Frame id={id} page="ShopStoreGrow" store={store} title={title} sub={store?.name}><GrowthView id={id} />{plan && store?.role === 'owner' ? <Section title={$t(K + 'gr_plan', 'What to post')}><Row icon="calendar" title={$t(K + 'gr_plan_t', '12 weeks of posts')} sub={$t(K + 'gr_plan_s', 'Three ideas a week, with a first text')} onPress={() => nav.navigate('BizContentPlan')} /></Section> : null}{on ? <Wait v={v} err={l.err} load={l.load} /> : null}{v ? <>
    <View style={[wrap, { marginBottom: S.md }]}><Num big={String(v.seen)} small={$t(K + 'gr_seen', 'looks at your videos in 30 days')} /><Num big={String(v.videos)} small={$t(K + 'gr_videos', 'videos')} /></View>
    <Card><Text style={T.h3}>{$t("app.shop.StoreOwn.raji", "RAJI")}</Text><Text style={[T.body, { marginTop: 4 }]}>{v.postAt ? $t(K + 'gr_best', 'Most people look at {h}:00. Post your next video at {t}.').replace('{h}', String(v.best)).replace('{t}', v.postAt) : $t(K + 'gr_few', 'With {n} looks or more I can tell you the best hour.').replace('{n}', String(v.least))}</Text>
      {story && hasPage(nav, 'StoryMaker') ? <View style={{ alignItems: 'flex-start', marginTop: S.md }}><Btn small icon="film" title={$t(K + 'gr_make', 'Make a video')} onPress={() => goTo(nav, 'StoryMaker')} /></View> : null}</Card>
    <Section title={$t(K + 'gr_tools', 'Quick tools')}><Card>{pics && hasPage(nav, 'AdPictures') ? <Row icon="image" title={$t(K + 'gr_pic', 'A clean picture of a dish')} sub={$t(K + 'gr_pic_sub', 'From your own photo')} onPress={() => goTo(nav, 'AdPictures')} /> : null}
      {offers ? <Row icon="gift" title={$t(K + 'gr_offer', 'An offer for quiet hours')} sub={$t(K + 'gr_offer_sub', 'You choose the amount')} onPress={() => goTo(nav, 'ShopStoreOffers', { id })} /> : null}
      <Row icon="comment" title={$t(K + 'gr_reviews', 'Reviews of my products')} onPress={() => goTo(nav, 'ShopStorePage', { id })} /></Card></Section>
    <Section title={$t(K + 'gr_answers', 'Ready answers')}><Card><Text style={T.small}>{$t(K + 'gr_answers_sub', 'Press one to send it. You see it first.')}</Text>{READY().map(x => <Row key={x} icon="send" title={x} onPress={() => { Share.share({ message: x }).catch(() => {}); }} />)}</Card></Section></> : null}</Frame>;
}
