// Ad pictures of many products at once (server: shop_many_pictures.py; shop + shopManyPictures + adPictures, OFF). The layouts are the ad picture maker's own (lib/adPicture).
// Name, price and photo come from the shop when the pictures are made. The preview before that is free; only "Make" counts.
import React, { useEffect, useRef, useState } from 'react';
import { usePageWindow } from '../lib/pageWidth';
import { Platform, Pressable, Text, View } from 'react-native';
import { DesignSheet, type SheetRef } from '../components/DesignSheet';
import { Btn, Card, Chip, Field, LoadState, ToggleRow, useToast } from '../components/UI';
import { AD_DESIGNS, AD_SIZES, LOOKS, SIZES, adParts, allOps, liftOf, markOp, pixels, type AdDesign, type AdMark, type AdSize } from '../lib/adPicture';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { asFileName, savePng } from '../lib/savePng';
import { showUrl } from '../lib/showUrl';
import { C, R, S, T } from '../theme/tokens';
import { many, type ManyItem } from './manyRules';
import { keep } from './storeApi';
import { Frame, Off, Pic, failed, useLoad, useStore, wrap } from './storeKit';
import { newKey } from './storeRules';
import type { Item } from './storeTypes';

const K = 'app.shop.many.'; const A = 'app.screens.AdPictures.'; type May = { most: number; left: number | null };
const clean = (b: string) => b.replace(/\s/g, '').replace(/^data:image\/png;base64,/, '');

export function ShopStoreManyPictures({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopManyPictures'), { store } = useStore(id); const { toast, show } = useToast(); const { width } = usePageWindow(); const at = `/shop/stores/${encodeURIComponent(id)}/many-pictures`;
  const may = useLoad(id && on ? () => call<May>('GET', at) : null, [id, on]); const [q, setQ] = useState(''), [ask, setAsk] = useState(''); useEffect(() => { const t = setTimeout(() => setAsk(q), 350); return () => clearTimeout(t); }, [q]);
  const l = useLoad(id && on ? () => keep.products(id, 'live', ask) : null, [id, on, ask]); const [more, setMore] = useState<Item[]>([]), [next, setNext] = useState<string | null>(null); useEffect(() => { setMore([]); setNext(l.v?.next ?? null); }, [l.v]);
  const [pick, setPick] = useState<Item[]>([]), [size, setSize] = useState<AdSize>('post'), [design, setDesign] = useState<AdDesign>('shelf'), [colour, setColour] = useState('sky'), [price, setPrice] = useState(true), [name, setName] = useState(true);
  const [made, setMade] = useState<{ shop: string; items: ManyItem[] } | null>(null), [busy, setBusy] = useState(''), [mark, setMark] = useState<AdMark | null>(null); const sheets = useRef<Record<string, SheetRef | null>>({}), idem = useRef(newKey());
  useEffect(() => { if (on) call<{ mark: AdMark | null }>('GET', '/ads/pictures/mark').then(x => setMark(x.mark), () => {}); }, [on]);
  const title = $t(K + 'title', 'Pictures for many products'); if (!on) return <Off title={title} />;
  const go = async (k: string, f: () => Promise<void>) => { if (busy) return; setBusy(k); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(''); } };
  const most = may.v?.most ?? 0, room = many.room(may.v), toggle = (p: Item) => { if (pick.some(x => x.id === p.id)) setPick(pick.filter(x => x.id !== p.id)); else if (pick.length >= room) show($t(K + 'full', 'You can choose up to {n} now.').replace('{n}', String(room)), 'err'); else setPick([...pick, p]); };
  const ops = (x: ManyItem, shop: string) => { const w = many.words(x, { price, shop: name ? shop : '' }); return [...allOps(adParts(size, design, colour, w, true, liftOf(size, mark))), ...markOp(size, mark)]; };
  const sheet = (x: ManyItem, shop: string, shown: number, ref?: (r: SheetRef | null) => void) => <View key={x.id} accessibilityLabel={many.say(x, price)} style={{ borderRadius: R.md, overflow: 'hidden', borderWidth: 1, borderColor: C.line }}><DesignSheet ref={ref} ops={ops(x, shop)} w={SIZES[size].w} h={SIZES[size].h} shown={shown} photoUri={showUrl(x.photo)} photo2Uri={mark ? `data:image/png;base64,${mark.png}` : undefined} /></View>;
  const make = () => go('make', async () => { const r = await call<May & { shop: string; items: ManyItem[] }>('POST', at, { products: pick.map(p => p.id), idem: idem.current }); may.set({ most: r.most, left: r.left }); setMade(r); });
  const png = async (x: ManyItem) => { const s = sheets.current[x.id]; if (!s) throw new Error($t(A + 'not_ready', 'The picture is still loading. Please try again.')); const p = pixels(size); return clean(await s.png(p.width, p.height)); };
  const save = (xs: ManyItem[]) => go(xs.length > 1 ? 'all' : xs[0].id, async () => { let n = 0; for (const x of xs) if (await savePng(await png(x), asFileName(x.name, 'ad'))) n++; if (n) show($t(A + 'saved_n', '{n} pictures saved').replace('{n}', String(n))); });
  const post = () => go('post', async () => { const p = pixels(size), captured: any[] = [];
    for (const x of made!.items.slice(0, many.POST)) { const b = await png(x); let uri = `data:image/png;base64,${b}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `ad-${x.id}-${Date.now()}.png`); await f.write(b, { encoding: 'base64' }); uri = f.uri; } captured.push({ uri, mime: 'image/png', kind: 'image', name: `${asFileName(x.name, 'ad')}.png`, ...p }); }
    navigation.navigate('Main', { screen: 'Create', params: { captured } }, { pop: true }); });
  const again = () => { setMade(null); setPick([]); idem.current = newKey(); }; const col = Math.min(width >= 960 ? 260 : (width - 56) / 2, 260);
  const first = pick[0], look = first ? many.of(first) : null;
  const styles = <Card style={{ marginTop: S.md }}><View style={wrap}>{AD_SIZES.map(s => <Chip key={s} label={`${$t(`${A}size_${s}`, SIZES[s].name)} ${SIZES[s].use}`} active={size === s} onPress={() => setSize(s)} />)}</View>
    <View style={[wrap, { marginTop: S.md }]}>{AD_DESIGNS.filter(d => d.key !== 'inside').map(d => <Chip key={d.key} label={$t(`${A}design_${d.key}`, d.name)} active={design === d.key} onPress={() => setDesign(d.key)} />)}</View>
    <View style={[wrap, { marginTop: S.md }]}>{LOOKS.map(x => <Chip key={x.key} label={$t(`${A}colour_${x.key}`, x.name)} active={colour === x.key} onPress={() => setColour(x.key)} />)}</View>
    <ToggleRow label={$t(K + 'price', 'Show the price')} value={price} onChange={setPrice} /><ToggleRow label={$t(K + 'name', 'Show the name of the store')} value={name} onChange={setName} /></Card>;
  const items = [...(l.v?.items ?? []), ...more];
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreManyPictures" store={store} title={title} sub={made ? undefined : $t(K + 'sub', 'One picture for each product, all in the same look.')}
    footer={!made && pick.length ? <View style={{ padding: S.md, borderTopWidth: 1, borderColor: C.line, backgroundColor: C.surface }}><Btn icon="image" title={busy === 'make' ? '…' : $t(K + 'make', 'Make {n} pictures').replace('{n}', String(pick.length))} disabled={!!busy || !online()} onPress={make} /></View> : undefined}>
    <LoadState loading={!may.v && !may.err} err={may.err} onRetry={may.load} offline={!online()} />
    {made ? <><View style={wrap}><Btn small icon="download" title={busy === 'all' ? '…' : $t(K + 'save_all', 'Save all')} disabled={!!busy} onPress={() => save(made.items)} /><Btn small kind="ink" icon="plus" title={busy === 'post' ? '…' : $t(A + 'post', 'Use in a post')} disabled={!!busy} onPress={post} /><Btn small kind="ghost" title={$t(K + 'again', 'Other products')} disabled={!!busy} onPress={again} /></View>
      {made.items.length > many.POST ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'post_most', 'A post takes the first {n}.').replace('{n}', String(many.POST))}</Text> : null}
      <View style={[wrap, { marginTop: S.md, gap: S.md }]}>{made.items.map(x => <View key={x.id} style={{ width: col }}>{sheet(x, made.shop, col, r => { sheets.current[x.id] = r; })}<View style={{ alignItems: 'flex-start', marginTop: 6 }}><Chip icon="download" label={$t(K + 'save', 'Save')} onPress={() => save([x])} /></View></View>)}</View>{styles}
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'counted', 'These are counted. Change the look and save again as often as you like. When a price changes, make a new picture.')}</Text></> : may.v ? <>
      {look ? <View style={{ alignItems: 'center' }}>{sheet(look, store?.name ?? '', Math.min(width - 48, size === 'wide' ? 420 : 240))}</View> : null}{pick.length ? styles : null}
      <Text style={[T.small, { marginTop: S.md }]}>{may.v.left === null ? $t(K + 'up_to', 'Choose up to {n} products.').replace('{n}', String(most)) : may.v.left ? $t(K + 'left', 'Choose up to {n} products. You have {m} free pictures left now.').replace('{n}', String(room)).replace('{m}', String(may.v.left)) : $t(K + 'none_left', 'Your free pictures are used for now.')}</Text>
      <Field label={$t('app.shop.store.find_product', 'Find a product')} value={q} onChangeText={setQ} /><View style={{ height: S.md }} />
      <LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} empty={l.v && !items.length ? $t(K + 'no_live', 'No product is in the shop yet.') : null} />
      {items.map(p => { const sel = pick.some(x => x.id === p.id), no = !p.pictures[0]; return <Pressable key={p.id} accessibilityRole="checkbox" accessibilityState={{ checked: sel, disabled: no }} accessibilityLabel={p.name} disabled={no || !!busy} onPress={() => toggle(p)}
        style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, padding: S.md, marginBottom: S.sm, borderRadius: R.lg, backgroundColor: C.surface, borderWidth: 2, borderColor: sel ? C.violet : C.line, opacity: no ? 0.6 : 1 }}><Pic uri={p.pictures[0]} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={2}>{p.name}</Text><Text style={T.small}>{no ? $t(K + 'no_photo', 'Add a photo first') : many.price(p.price)}</Text></View></Pressable>; })}
      {next ? <Chip label={$t('app.shop.store.more', 'Show more')} onPress={() => keep.products(id, 'live', ask, next).then(r => { setMore(x => [...x, ...r.items]); setNext(r.next); }).catch(() => {})} /> : null}</> : null}
  </Frame>{toast}</View>;
}
