// Our own apps (features.ownApps, OFF; each app has its own on/off in admin's App Family): every app is its own page, opened with its id. Without an id: all of them, to choose.
// The app opens, or its page in the right store. Orders and rides stand in the list that is there already (OneTap) and in My orders.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useState } from 'react';
import QRCode from 'react-native-qrcode-svg';
import * as Clipboard from 'expo-clipboard';
import { Image, Platform, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { openLinkSafely } from '../lib/linkSafety';
import { openOwnApp, ownAppHere } from '../lib/ownApps';
import { mediaUri } from '../lib/mediaUri';
import { PART, stepOf, type Me, type PartKey } from '../lib/ownPeople';
import { isOver, stateWord, total, type OneTapOrder } from '../lib/onetapRules';
import { bold, failed, gap, useLoad, useSoft, wrap } from './shop/bits';

export type OwnApp = { id: string; name: string; line: string; iconUrl: string | null; /** it works in this person's place */ here: boolean; link: { platform: string; url: string; kind: string; appUrl: string | null; package?: string } | null; /** the phone pages, for the codes a computer shows */ stores?: { android?: string | null; ios?: string | null };
  on: boolean; tell?: boolean; canJoin: boolean; joined: 'no' | 'waiting' | 'yes' };
const PHONE = Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web';
const e = encodeURIComponent; type List = { items: OwnApp[] };
export const ownApi = {
  list: () => call<List>('GET', `/own-apps?platform=${PHONE}`),
  set: (id: string, b: { on?: boolean; tell?: boolean }) => call<List>('PUT', `/own-apps/${e(id)}?platform=${PHONE}`, b),
  join: (id: string) => call<{ url: string }>('POST', `/own-apps/${e(id)}/join`, {}),
  joined: (id: string, state: string, code: string) => call('POST', `/own-apps/${e(id)}/joined`, { state, code }),
  apart: (id: string) => call('DELETE', `/own-apps/${e(id)}/join`),
  link: (app: string, url: string) => call('POST', '/onetap/links', { app, url }),
};

function Logo({ a, size = 52 }: { a: OwnApp; size?: number }) {
  const soft = useSoft(); const u = a.iconUrl ? mediaUri(a.iconUrl) ?? a.iconUrl : null;
  return <View style={{ width: size, height: size, borderRadius: size * 0.27, overflow: 'hidden', alignItems: 'center', justifyContent: 'center', backgroundColor: u ? C.night : soft }}>{u ? <Image source={{ uri: u }} style={{ width: size, height: size }} accessibilityIgnoresInvertColors /> : <Text style={{ color: linkInk(), fontWeight: '800', fontSize: size * 0.42 }}>{a.name[0]}</Text>}</View>;
}
/** A computer can't install a phone app: one code for each phone. */
function Codes({ a }: { a: OwnApp }) {
  const all = ([['android', 'Android'], ['ios', 'iPhone']] as const).filter(([k]) => a.stores?.[k]);
  return all.length ? <><Text style={[T.small, gap]}>{$t('app.own.codes', 'Scan with your phone to get the app')}</Text><View style={[wrap, { gap: S.lg, marginTop: S.sm }]}>{all.map(([k, l]) => <View key={k} style={{ alignItems: 'center', gap: 6 }}><View accessible accessibilityLabel={$t('app.own.code_for', 'Code for {p}').replace('{p}', l)} style={{ backgroundColor: '#fff', padding: vsp(8), borderRadius: 12 }}><QRCode value={a.stores![k]!} size={112} /></View><Text style={T.small}>{l}</Text></View>)}</View></> : null;
}
/** The person's own "follow my order" link from the app: shown in My orders. LoopVib only opens it. */
function AddLink({ a, busy, run, done }: { a: OwnApp; busy: boolean; run: (fn: () => Promise<unknown>) => void; done: () => void }) {
  const [open, setOpen] = useState(false); const [url, setUrl] = useState('');
  return <Card style={{ ...gap, paddingVertical: open ? S.md : 4 }}><Row icon="link" title={$t('app.own.add_link', 'Follow an order here')} sub={$t('app.own.add_link_sub', 'Add the share link from {a}').replace('{a}', a.name)} onPress={() => setOpen(v => !v)} />
    {open ? <><Field placeholder={$t("app.screens.OwnApp.https", "https://")} value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" maxLength={400} /><Btn small title={$t('app.own.add', 'Add to My orders')} disabled={busy || !/^https:\/\/\S{4,}$/.test(url.trim())} onPress={() => run(async () => { await ownApi.link(a.id, url.trim()); setUrl(''); setOpen(false); done(); })} /></> : null}</Card>;
}

export const CODE: Record<string, string> = { dendo: 'food', nxaride: 'ride' };      // own_apps.CODE: what the list of orders and rides calls them; a later app stands there with its own id
type Parts = { k: PartKey; route: string; icon: 'users' | 'heart' | 'search' | 'text'; name: string; sub: string; only?: string }[];
const parts = (): Parts => [{ k: 'together', route: 'OwnTogether', icon: 'users', name: $t('app.own.p.together', 'Order together'), sub: $t('app.own.p.together_sub', 'Everyone adds their own, one person orders'), only: 'food' },
  { k: 'family', route: 'OwnFamily', icon: 'heart', name: $t('app.own.p.family', 'For my family'), sub: $t('app.own.p.family_sub', 'You order, they receive') },
  { k: 'lost', route: 'OwnLost', icon: 'search', name: $t('app.own.p.lost', 'I forgot something'), sub: $t('app.own.p.lost_sub', 'In a ride'), only: 'ride' },
  { k: 'notes', route: 'OwnNotes', icon: 'text', name: $t('app.own.p.notes', 'My food and my door'), sub: $t('app.own.p.notes_sub', 'Only people you say yes to see this') }];

/** What is on its way in this app, as the app told it; or the link the person added. Without either nothing is drawn. */
function Coming({ a, n, again }: { a: OwnApp; n: number; again: (text: string) => void }) {
  const on = useSwitch('oneTapOrders'); const { d } = useLoad(() => (on ? call<{ items: OneTapOrder[] }>('GET', '/onetap/orders') : Promise.resolve({ items: [] as OneTapOrder[] })), [on, n]);
  const mine = (d?.items ?? []).filter(o => o.app === (CODE[a.id] ?? a.id)); const now = mine.filter(o => !isOver(o.state) || (o.state === 'link' && Date.now() - o.at < 86_400_000)).slice(0, 5);
  const last = CODE[a.id] === 'food' && a.here ? mine.find(o => (o.state === 'done' || o.state === 'delivered') && o.text) : undefined;
  const words = a.id === 'nxaride' ? [$t('app.own.s_asked', 'Asked'), $t('app.own.s_taken', 'Taken'), $t('app.own.s_ride', 'On the way'), $t('app.own.s_there', 'There')] : [$t('app.own.s_sent', 'Sent'), $t('app.own.s_taken', 'Taken'), $t('app.own.s_way', 'On the way'), $t('app.own.s_here', 'Here')];
  return <>{now.map(o => { const s = stepOf(o.state); return <Card key={o.id} style={gap}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{o.state === 'link' ? $t('app.own.follow', 'Follow it there') : stateWord(o.state)}</Text><Text style={bold()}>{total(o)}</Text></View>{o.text ? <Text style={T.small}>{o.text}</Text> : null}
    {s !== null ? <View accessible accessibilityLabel={words[s - 1]} style={{ flexDirection: 'row', gap: 6, marginTop: S.md }}>{words.map((w, i) => <View key={w} style={{ flex: 1 }}><View style={{ height: 5, borderRadius: 3, backgroundColor: i < s ? C.violet : C.line }} /><Text style={[T.small, { marginTop: 5, fontWeight: i === s - 1 ? '800' : '500' }]}>{w}</Text></View>)}</View> : null}
    {o.url ? <Btn small style={gap} title={$t('app.own.see_map', 'See where it is')} onPress={() => { openLinkSafely(o.url!); }} /> : null}</Card>; })}
    {last ? <Card style={gap}><Text style={bold()}>{$t('app.own.again', 'Order again')}</Text><Text style={T.small}>{last.text}</Text><Btn small kind="ghost" style={gap} title={$t('app.own.p.copy_open', 'Copy and open')} onPress={() => again(last.text!)} /></Card> : null}</>;
}
/** The parts around the app that admin has on and the person kept. */
function Around({ a, navigation }: { a: OwnApp; navigation: any }) {
  const on = { together: useSwitch(PART.together), family: useSwitch(PART.family), lost: useSwitch(PART.lost), notes: useSwitch(PART.notes) }; const any = Object.values(on).some(Boolean);
  const { d } = useLoad(() => (any ? call<Me>('GET', '/own-people/me') : Promise.resolve(null)), [any]); const list = parts().filter(p => on[p.k] && d?.parts[p.k].allowed && d.parts[p.k].on && (!p.only || p.only === CODE[a.id]));
  return list.length ? <Card style={{ ...gap, paddingVertical: vsp(4) }}>{list.map(p => <Row key={p.k} icon={p.icon} title={p.name} sub={p.sub} onPress={() => navigation.navigate(p.route)} />)}</Card> : null;
}
/** "Show me": each part on or off for this person; one that admin has off is not listed. */
function ShowMe({ show }: { show: (m: string, k?: 'err') => void }) {
  const { d, put } = useLoad(() => call<Me>('GET', '/own-people/me'), []); const [busy, setBusy] = useState(false); const list = parts().filter(p => d?.parts[p.k].allowed);
  const set = async (k: PartKey, v: boolean) => { if (busy) return; setBusy(true); try { put(await call<Me>('PUT', '/own-people/me', { parts: { [k]: v } })); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  return list.length ? <Card style={gap}><Text style={bold()}>{$t('app.own.show_me', 'Show me')}</Text>{list.map(p => <ToggleRow key={p.k} label={p.name} value={d!.parts[p.k].on} onChange={v => { set(p.k, v); }} />)}</Card> : null;
}

export function OwnApp({ route, navigation }: any) {
  const id = route?.params?.id ? String(route.params.id) : null; const on = useSwitch('ownApps'), orders = useSwitch('oneTapOrders'), raji = useSwitch('ownRaji'), week = useSwitch('ownWeek');
  const { d, load, put, state } = useLoad(() => (on ? ownApi.list() : Promise.resolve({ items: [] } as List)), [on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [has, setHas] = useState<boolean | null>(null); const [added, setAdded] = useState(0);
  const a = id ? d?.items.find(x => x.id === id) : undefined; const link = a?.link;
  React.useEffect(() => { let go = true; setHas(null); if (a && link) ownAppHere(a).then(h => { if (go) setHas(h); }).catch(() => {}); return () => { go = false; }; }, [a?.id, link?.url]);      // eslint-disable-line react-hooks/exhaustive-deps
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const set = (x: OwnApp, b: { on?: boolean; tell?: boolean }) => run(async () => put(await ownApi.set(x.id, b)));
  // Back from the app's own sign-in page: the code is used once and not kept.
  const back = route?.params?.code && route?.params?.state ? { state: String(route.params.state), code: String(route.params.code) } : null;
  React.useEffect(() => { if (!on || !id || !back) return; navigation.setParams?.({ state: undefined, code: undefined }); run(async () => { await ownApi.joined(id, back.state, back.code); put(await ownApi.list()); show($t('app.own.joined_ok', 'Joined')); }); }, [on, back?.code]);      // eslint-disable-line react-hooks/exhaustive-deps
  const page = (title: string, sub: string | undefined, body: React.ReactNode) => <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} sub={sub} />{body}</Screen>{toast}</View>;
  const ours = $t('app.own.title', 'Our other apps');
  if (!on) return page(ours, undefined, <LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} />);
  if (!id) return page(ours, $t('app.own.choose', 'Show only what you use'), <>{state}{d && !d.items.length ? <LoadState empty={$t('app.own.none', 'Nothing here yet.')} /> : null}
    {d?.items.map(x => <Card key={x.id} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Logo a={x} size={44} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{x.name}</Text>{x.line ? <Text style={T.small}>{x.line}</Text> : null}</View>{x.on ? <Chip label={$t('app.own.see', 'See')} onPress={() => navigation.navigate('OwnApp', { id: x.id })} /> : null}</View><ToggleRow label={$t('app.own.show', 'Show {a}').replace('{a}', x.name)} value={x.on} onChange={v => { if (!busy) set(x, { on: v }); }} /></Card>)}
    {raji || week ? <Card style={{ paddingVertical: vsp(4) }}>{raji ? <Row icon="chat" title={$t('app.own.raji', 'Help with food and rides')} sub={$t('app.own.raji_sub', 'Ask RAJI by voice or text')} onPress={() => navigation.navigate('ShopHelp', { from: 'own' })} /> : null}{week ? <Row icon="calendar" title={$t('app.own.week', 'My lunch week')} sub={$t('app.own.week_sub', 'Five lunches, with your limit')} onPress={() => navigation.navigate('LunchWeek')} /> : null}</Card> : null}{d ? <ShowMe show={show} /> : null}</>);
  if (!a) return page(ours, undefined, state ?? <LoadState empty={$t('app.own.gone', 'This app isn’t shown here now.')} />);
  const open = link?.kind === 'app_store' ? $t('app.own.open_ios', 'Open in the App Store') : has === false ? $t('app.own.install', 'Install {a}') : $t('app.own.open', 'Open {a}');
  const codes = PHONE === 'web' && !!(a.stores?.android || a.stores?.ios);
  const apart = () => run(async () => { if (await confirm({ title: $t('app.own.apart_q', 'Take {a} apart from LoopVib?').replace('{a}', a.name), message: $t('app.own.apart_m', 'Its orders no longer show here. Nothing is deleted in {a}.').replace('{a}', a.name), ok: $t('app.own.apart', 'Take apart') })) { await ownApi.apart(a.id); put(await ownApi.list()); } });
  return page(a.name, a.line || undefined, <>
    <Card><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Logo a={a} /><Text style={[{ color: C.ink, flex: 1 }]}>{a.here ? $t('app.own.takes', '{a} takes the order and the payment.').replace('{a}', a.name) : $t('app.own.not_here', 'Not open in your area yet.')}</Text></View>
      {!a.here ? (a.tell !== undefined ? <ToggleRow label={$t('app.own.tell', 'Tell me when it comes')} value={a.tell} onChange={tell => { if (!busy) set(a, { tell }); }} /> : null) : <>
        {link ? <Btn style={gap} title={open.replace('{a}', a.name)} disabled={busy} onPress={() => run(async () => { if ((await openOwnApp(a)) === 'none') show($t('app.own.no_open', 'It couldn’t be opened on this phone.'), 'err'); })} />
          : !codes ? <Text style={[{ color: C.ink }, gap]}>{PHONE === 'web' ? $t('app.own.no_web', 'No page for a computer yet. Open LoopVib on your phone.') : $t('app.own.no_link', 'No link for this phone yet.')}</Text> : null}
        {codes ? <Codes a={a} /> : null}</>}
    </Card>
    {orders ? <><Coming a={a} n={added} again={text => run(async () => { await Clipboard.setStringAsync(text); show($t('app.own.p.copied', 'Copied. Paste it in the app.')); if ((await openOwnApp(a)) === 'none') show($t('app.own.no_open', 'It couldn’t be opened on this phone.'), 'err'); })} /><Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="archive" title={$t('app.own.orders', 'My orders and rides')} onPress={() => navigation.navigate('OneTap')} /></Card>{a.here ? <AddLink a={a} busy={busy} run={run} done={() => { setAdded(x => x + 1); show($t('app.own.added', 'Added to My orders')); }} /> : null}</> : null}
    <Around a={a} navigation={navigation} />
    <Card style={gap}>
      {a.joined !== 'no' ? <Row title={a.joined === 'yes' ? $t('app.own.joined', 'Joined: its orders are in My orders') : $t('app.own.waiting', 'Waiting for your yes in {a}').replace('{a}', a.name)} right={<Chip label={$t('app.own.apart', 'Take apart')} onPress={apart} />} />
        : a.canJoin && a.here ? <Row title={$t('app.own.join', 'Join my account')} sub={$t('app.own.join_sub', 'Its orders show in My orders. You can take it apart any time.')} right={<Chip label={$t('app.own.join_go', 'Join')} onPress={() => run(async () => { const r = await ownApi.join(a.id); await openLinkSafely(r.url); })} />} /> : null}
      <ToggleRow label={$t('app.own.show', 'Show {a}').replace('{a}', a.name)} value={a.on} onChange={v => { if (!busy) set(a, { on: v }); }} />
    </Card></>);
}
