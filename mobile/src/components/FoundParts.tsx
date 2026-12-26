// Small parts of Glow and of a person's own choices that the server had and the app had no button for (vibeloop4, 26 Dec).
// Each hides itself while its switch is off: a group out of a comment thread (commentToGroup), who you both know (connectionsCenter),
// new creators who are growing (risingCreators), what you need for a cooking video (rajiReelCart, with RAJI), helpers for a live.
// Pausing the search history has no switch: it is the person's own choice.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Avatar, Btn, Card, Chip, Row, Section, ToggleRow } from './UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { rupeeText } from '../lib/applyFee';
import { mediaUri } from '../lib/mediaUri';
import { saver } from '../lib/saver';
import { hushShown } from '../lib/sides';
import { useGet } from '../lib/useGet';
import { S, T, vsp } from '../theme/tokens';

type Show = (m: string, k?: 'ok' | 'err') => void;
type Who = { id: string; name: string; handle: string; hue?: number; avatar?: string | null };
const K = 'app.components.FoundParts.';
const at = (h: string) => `@${h.replace(/^@/, '')}`;
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.');

/** Paused: nothing you look for is kept, and your searches don't count in what others search for. */
export function KeepSearches({ fail }: { fail: (e: any) => void }) {
  type P = { historyPaused: boolean }; const [p, setP] = useState<P | null>(null);
  const keep = useRef(saver<P>({ set: setP, load: () => call<P>('GET', '/me/search-prefs'), fail })).current;
  useEffect(() => { if (online()) call<P>('GET', '/me/search-prefs').then(setP).catch(() => {}); }, []);
  return p ? <ToggleRow label={$t(K + 'keep_searches', 'Keep what I search for')} value={!p.historyPaused} onChange={v => { keep(() => call<P>('PUT', '/me/search-prefs', { historyPaused: !v })); }} /> : null;
}

/** On your own Drop, under a comment: a private Hush group with everybody who wrote in this thread. Asked twice, because people are added. */
export function CommentToGroup({ pid, cid, navigation, show }: { pid: string; cid: string; navigation: any; show: Show }) {
  const on = useSwitch('commentToGroup') && hushShown(); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const go = () => { if (!sure) return setSure(true); if (busy) return; setBusy(true);
    call<{ id: string }>('POST', `/posts/${pid}/comments/${cid}/to-group`, {}).then(c => { setSure(false); navigation.navigate('ChatRoom', { id: c.id }); }).catch(e => show(failed(e), 'err')).finally(() => setBusy(false)); };
  return <Pressable onPress={go} accessibilityRole="button" hitSlop={{ top: 14, bottom: 14, left: 8, right: 8 }} style={{ paddingVertical: vsp(4) }}>
    <Text style={T.small}>{sure ? $t(K + 'to_group_sure', 'Tap again: everybody in this thread joins') : $t(K + 'to_group', 'Make a group')}</Text></Pressable>;
}

const People = ({ list, navigation, right }: { list: Who[]; navigation: any; right?: (w: Who) => React.ReactNode }) => <>{list.map(w =>
  <View key={w.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Avatar name={w.name} hue={w.hue ?? 260} size={36} uri={mediaUri(w.avatar) ?? undefined} />
    <View style={{ flex: 1 }}><Row title={w.name} sub={at(w.handle)} onPress={() => navigation.push ? navigation.push('CreatorProfile', { id: w.id }) : navigation.navigate('CreatorProfile', { id: w.id })} right={right?.(w)} /></View></View>)}</>;

/** On another person's page: the friends you both have. A private person's friends are never named (the server gives the number only). */
export function SharedFriends({ uid, navigation }: { uid: string; navigation: any }) {
  const { d, err, load } = useGet<{ count: number; items: Who[] }>(`/users/${encodeURIComponent(uid)}/mutual`);
  if (err) return <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => { load(); }} /></Card>;
  if (!d) return <Card><Text style={T.small}>{$t(K + 'loading', 'Loading…')}</Text></Card>;
  return <Card><Text style={T.h3} accessibilityRole="header">{$t(K + 'both_know', 'Friends you both have')}</Text>
    <People list={d.items} navigation={navigation} />
    {d.count > d.items.length ? <Text style={T.small}>{d.items.length ? $t(K + 'and_more', 'and {n} more').replace('{n}', String(d.count - d.items.length)) : $t(K + 'only_number', '{n} friends in common').replace('{n}', String(d.count))}</Text> : null}
    {!d.count ? <Text style={T.small}>{$t(K + 'none_both', 'No friends in common yet.')}</Text> : null}</Card>;
}

/** Search, before anything is typed: people who are gaining followers and aren't big yet. The server chooses; no numbers are shown. */
export function RisingPeople({ navigation }: { navigation: any }) {
  const on = useSwitch('risingCreators'); const { d } = useGet<{ items: { user: Who }[] }>(on ? '/discovery/rising?limit=8' : null);
  return on && d?.items.length ? <Section title={$t(K + 'rising', 'New voices')}><Card><People list={d.items.map(x => x.user)} navigation={navigation} /></Card></Section> : null;
}

/** In a live's host controls: up to five helpers who may remove people and comments. */
export function LiveHelpers({ mods, handle, act }: { mods?: string[]; handle: string; act: (path: string, body: any, ok: string) => void }) {
  if (!mods) return null;
  return <View style={{ marginTop: S.sm }}>
    <Btn small kind="ghost" title={$t(K + 'make_helper', 'Make them a helper')} disabled={!handle || mods.length >= 5} onPress={() => act('mods', { handle, on: true }, $t(K + 'is_helper', 'They can help you now'))} />
    <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'helpers', 'Helpers ({n}/5): they can remove people and comments.').replace('{n}', String(mods.length))}</Text>
    {mods.map(m => <Row key={m} icon="shield" title={at(m)} right={<Chip label={$t(K + 'stop_helper', 'Stop')} onPress={() => act('mods', { handle: m, on: false }, $t(K + 'no_helper', 'No longer a helper'))} />} />)}
  </View>;
}

type Need = { item: string; product: { id: string; name: string; price: number; store: { name: string } } | null };
/** Under one post: the groceries its words name, each with one product of the Shop. Shown only when something was found. The cart changes on the second tap; paying stays the Shop's. */
export function ReelList({ pid, navigation, show }: { pid: string; navigation: any; show: Show }) {
  const on = [useSwitch('rji'), useSwitch('rajiReelCart')].every(Boolean); const { d } = useGet<{ items: Need[] }>(on ? `/rji/reel-list/${encodeURIComponent(pid)}` : null);
  const [open, setOpen] = useState(false); const [not, setNot] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  const all = (d?.items ?? []).filter(x => x.product), want = all.filter(x => !not.includes(x.item)); if (!on || !all.length) return null;
  const add = () => { if (busy) return; setBusy(true); call<{ say: string }>('POST', '/rji/reel-list/add', { confirm: true, lines: want.map(x => ({ productId: x.product!.id, qty: 1 })) })
    .then(r => { show(r.say); navigation.navigate('ShopCart'); }).catch(e => show(failed(e), 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: S.md }}>
    <Row icon="shop" title={$t(K + 'need', 'What you need for this')} sub={$t(K + 'need_sub', '{n} things from the Shop').replace('{n}', String(all.length))} onPress={() => setOpen(v => !v)} />
    {open ? <>{all.map(x => <ToggleRow key={x.item} label={`${x.product!.name} · ${rupeeText(x.product!.price)} · ${x.product!.store.name}`} value={!not.includes(x.item)} onChange={v => setNot(n => v ? n.filter(y => y !== x.item) : [...n, x.item])} />)}
      <Btn small disabled={busy || !want.length} title={$t(K + 'to_cart', 'Add {n} to my cart').replace('{n}', String(want.length))} onPress={add} style={{ marginTop: S.sm }} />
      <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'need_note', 'Nothing is ordered or paid until you check out.')}</Text></> : null}</Card>;
}

/** Today's price of a product in our own shop, under a link to it. Any other link shows nothing, and is not asked about. OFF: linkShopPrice. */
export function ShopPrice({ url }: { url: string }) {
  const on = useSwitch('linkShopPrice'); const own = on && /[?&]s=ShopProduct(&|$)/.test(url);
  const { d } = useGet<{ product: { id: string; title: string; price: number } | null }>(own ? `/me/links/shop-price?url=${encodeURIComponent(url)}` : null);
  const p = d?.product; if (!p) return null;
  return <Row icon="shop" title={p.title} sub={rupeeText(p.price)} onPress={() => require('../../App').navRef?.navigate?.('ShopProduct', { id: p.id })} />;
}
