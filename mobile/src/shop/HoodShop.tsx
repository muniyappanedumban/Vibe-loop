// Products on a Hood's board (server: shop_hoods.py; shop + shopHoods + townBoard, OFF). The Hood's admins say who may show products; a store takes its own away.
import { vsp } from '../theme/tokens';
import { useNavigation } from '@react-navigation/native';
import React, { useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { CBtn, CInput, CToggle, ct } from '../chat/ui';
import { CC } from '../chat/theme';
import type { TagProduct } from '../components/ProductTags';
import { Chip } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { showUrl } from '../lib/showUrl';
import { S } from '../theme/tokens';
import { keep } from './storeApi';
import type { Item } from './storeTypes';

const K = 'app.shop.hood.'; type Show = (m: string, err?: boolean) => void;
export type HoodProduct = TagProduct & { mine?: boolean }; export type HoodRules = { mayShow?: boolean; open?: boolean; products?: 'none' | 'staff' | 'members'; paid?: boolean };
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, alignItems: 'center' } as const;

export function HoodProductCard({ p, onTake }: { p: HoodProduct; onTake?: () => void }) {
  const nav = useNavigation<any>(), src = showUrl(p.picture);
  return <View style={{ marginTop: 6 }}><Pressable accessibilityRole="button" accessibilityLabel={`${p.title}, ${p.price.display}`} onPress={() => nav.navigate('ShopProduct', { id: p.id, door: 'group' })}
    style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, padding: S.sm, borderRadius: 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line }}>
    {src ? <Image source={{ uri: src }} style={{ width: 56, height: 56, borderRadius: 10 }} accessible={false} /> : null}
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }} numberOfLines={2}>{p.title}</Text><Text style={ct.small} numberOfLines={1}>{[p.price.display, p.store?.name].filter(Boolean).join(', ')}</Text></View>
    <Text style={{ color: CC.ink, fontWeight: '800' }}>{$t(K + 'see', 'See it')}</Text></Pressable>
    {p.mine && onTake ? <Pressable accessibilityRole="button" hitSlop={10} onPress={onTake} style={{ paddingVertical: vsp(6) }}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t(K + 'take', 'Take my product away')}</Text></Pressable> : null}</View>;
}

/** Under the board: "Show a product" for a store, and the two choices of the Hood's admins. */
export function HoodShopBar({ tid, rules, admin, full, on: here, reload, show }: { tid: string; rules?: HoodRules; admin: boolean; full: boolean; on: string[]; reload: () => void; show: Show }) {
  const on = useSwitch('shopHoods'); const [items, setItems] = useState<Item[] | null>(null), [pick, setPick] = useState<Item | null>(null), [text, setText] = useState(''), [busy, setBusy] = useState(false);
  if (!on || !rules) return null;
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e?.message ?? $t(K + 'failed', "That didn't work. Try again."), true); } finally { setBusy(false); } };
  const open = () => run(async () => { const st = (await keep.mine()).items.filter(s => s.state === 'open' && ['owner', 'manager', 'products'].includes(s.role)); const got = await Promise.all(st.map(s => keep.products(s.id, 'live', ''))); setItems(got.flatMap(g => g.items)); });
  const close = () => { setItems(null); setPick(null); setText(''); }; const set = (x: Partial<HoodRules>) => run(async () => { await call('PUT', `/towns/${tid}/board/shop`, x); reload(); });
  const free = items?.filter(i => !here.includes(i.id)) ?? [];
  return <View style={{ marginTop: S.md, gap: S.sm }}>
    {rules.mayShow && !items && !full ? <View style={{ alignItems: 'flex-start' }}><CBtn small kind="ghost" title={busy ? '…' : $t(K + 'show', 'Show a product')} onPress={open} /></View> : null}
    {items ? <><Text style={ct.small}>{free.length ? $t(K + 'which', 'Which product?') : $t(K + 'none', 'All your products are here already, or none is in the shop yet.')}</Text><View style={row}>{free.map(i => <Chip key={i.id} label={i.name} active={pick?.id === i.id} onPress={() => setPick(i)} />)}</View>
      {pick ? <CInput placeholder={$t(K + 'say', 'Say something about it, if you like')} value={text} onChangeText={setText} maxLength={300} /> : null}
      <View style={row}>{pick ? <CBtn small kind="ink" title={busy ? '…' : $t(K + 'put', 'Show it here')} onPress={() => run(async () => { await call('POST', `/towns/${tid}/board/products`, { productId: pick.id, text: text.trim() }); close(); reload(); })} /> : null}<CBtn small kind="ghost" title={$t('app.chat.TownBoard.cancel', 'Cancel')} onPress={close} /></View></> : null}
    {admin ? <><Text style={ct.small}>{$t(K + 'who', 'Who may show products of their store here?')}</Text><View style={row}>{([['none', $t(K + 'w_none', 'Nobody')], ['staff', $t(K + 'w_staff', 'Admins')], ['members', $t(K + 'w_members', 'All members')]] as const).map(([k, n]) => <Chip key={k} label={n} active={rules.products === k} onPress={() => set({ products: k })} />)}</View>
      {rules.open ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.md }}><Text style={[ct.small, { flex: 1 }]}>{$t(K + 'paid', 'Paid posts may be shown, at most one after eight posts. They say Sponsored.')}</Text><CToggle label={$t(K + 'paid_l', 'Paid posts')} value={rules.paid !== false} onChange={(v: boolean) => set({ paid: v })} /></View>
        : <Text style={ct.small}>{$t(K + 'private', 'A private Hood never shows paid posts.')}</Text>}</> : null}</View>;
}
