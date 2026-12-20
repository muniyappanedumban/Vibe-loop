// The shop: other brands, a link and a promotion, nothing else (shopBrands, OFF). No install, no orders, no counting of either.
import { vsp } from '../../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, ToggleRow, useToast } from '../../components/UI';
import { openLinkSafely } from '../../lib/linkSafety';
import { date } from '../../lib/locale';
import { t as $t, useSwitch } from '../../lib/config';
import { shop } from '../../shop/api';
import type { BrandCard, Brands } from '../../shop/types';
import { bold, failed, gap, head, Pic, ShopPage, useLoad, wrap } from './bits';

const Off = ({ title }: { title: string }) => <ShopPage><Header title={title} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></ShopPage>;
const label = (b: BrandCard) => (b.label === 'sponsored' ? $t('app.shop.sponsored', 'Sponsored') : $t('app.shop.partner', 'Partner'));
export function ShopBrandList({ navigation }: any) {
  const on = useSwitch('shopBrands'); const [q, setQ] = useState(''); const [kind, setKind] = useState<string | null>(null); const [d, setD] = useState<Brands | null>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0); const [more, setMore] = useState(false);
  useEffect(() => navigation.addListener?.('focus', () => setN(x => x + 1)), [navigation]);
  useEffect(() => { if (!on) return; let go = true; const t = setTimeout(() => { setErr(null); shop.brands(q, kind).then(r => { if (go) setD(r); }).catch(e => { if (go) setErr(failed(e)); }); }, q ? 350 : 0); return () => { go = false; clearTimeout(t); }; }, [on, q, kind, n]);
  const next = async () => { if (!d?.next || more) return; const was = d; setMore(true); try { const r = await shop.brands(q, kind, was.next); setD(x => (x === was ? { ...r, items: [...was.items, ...r.items.filter(i => !was.items.some(y => y.id === i.id))] } : x)); } catch { /* scrolling again asks again */ } finally { setMore(false); } };
  const title = $t('app.shop.brands', 'Brands'); if (!on) return <Off title={title} />;
  return <ShopPage onRefresh={async () => setN(x => x + 1)} onEndReached={next}><Header title={title} sub={$t('app.shop.brands_sub', 'Opens their own page')} right={<Chip icon="gear" label={$t('app.shop.my_choice', 'My choice')} onPress={() => navigation.navigate('ShopBrandChoice')} />} />
    <Field placeholder={$t('app.shop.find_brand', 'Find a brand')} value={q} onChangeText={setQ} maxLength={60} />
    {d && d.kinds.length > 1 ? <View style={[wrap, { marginBottom: S.md }]}><Chip label={$t('app.shop.all', 'All')} active={!kind} onPress={() => setKind(null)} />{d.kinds.map(k => <Chip key={k.id} label={k.name} active={kind === k.id} onPress={() => setKind(k.id)} />)}</View> : null}
    {err ? <LoadState err={err} onRetry={() => setN(x => x + 1)} /> : !d ? <LoadState loading /> : !d.items.length ? <LoadState empty={q || kind ? $t('app.shop.brand_no', 'No brand found.') : $t('app.shop.brand_none', 'No brands to show now.')} /> : null}
    {d?.items.map(b => <Card key={b.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('ShopBrand', { id: b.id })}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Pic uri={b.picture} size={64} /><View style={{ flex: 1, minWidth: 0 }}><Text style={bold()}>{b.name}</Text><Text style={T.small}>{b.what}</Text><Text style={[T.small, { fontWeight: '700' }]}>{label(b)}</Text></View></View></Card>)}</ShopPage>;
}
export function ShopBrand({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const on = useSwitch('shopBrands'); const { d, load, state } = useLoad(() => (on ? shop.brand(id) : Promise.resolve(null)), [id, on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  if (!on) return <Off title={$t('app.shop.brands', 'Brands')} />;
  return <ShopPage onRefresh={load} toast={toast}><Header title={d?.name ?? $t('app.shop.brands', 'Brands')} sub={d ? label(d) : undefined} />{state}
    {d ? <><Pic uri={d.pictures?.[0] ?? d.picture} ratio={16 / 9} name={d.name} /><Text style={[bold(), gap]}>{d.what}</Text>{d.about ? <Text style={[{ color: C.ink, lineHeight: 21 }, gap]}>{d.about}</Text> : null}{d.until ? <Text style={[T.small, gap]}>{$t('app.shop.until', 'Until {d}').replace('{d}', date(d.until))}</Text> : null}
      <Btn style={gap} title={$t('app.shop.brand_open', 'Open {h}').replace('{h}', d.host)} disabled={busy} onPress={() => run(async () => { const r = await shop.brandTap(id); await openLinkSafely(r.url); })} />
      <Text style={[T.small, gap]}>{$t('app.shop.brand_note', 'You leave LoopVib. Orders, payment and help are with {a}.').replace('{a}', d.name)}</Text>
      <View style={[wrap, gap]}><Chip label={$t('app.shop.brand_hide', 'Hide this brand')} onPress={() => run(async () => { await shop.setBrandMe({ hide: id }); navigation.goBack(); })} /></View></> : null}</ShopPage>;
}
export function ShopBrandChoice() {
  const on = useSwitch('shopBrands'); const { d, load, put, state } = useLoad(() => (on ? shop.brandMe() : Promise.resolve(null)), [on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const set = async (b: Parameters<typeof shop.setBrandMe>[0]) => { if (busy) return; setBusy(true); try { put(await shop.setBrandMe(b)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  if (!on) return <Off title={$t('app.shop.brands', 'Brands')} />;
  return <ShopPage onRefresh={load} toast={toast}><Header title={$t('app.shop.brands', 'Brands')} sub={$t('app.shop.my_choice', 'My choice')} />{state}
    {d ? <><Card><ToggleRow label={$t('app.shop.brand_show', 'Show me brands')} value={d.show} onChange={x => set({ show: x })} />{d.show ? <ToggleRow label={$t('app.shop.brand_pick', 'Pick them for me, from what I looked at here')} value={d.pick} onChange={x => set({ pick: x })} /> : null}<Text style={T.small}>{$t('app.shop.brand_private', 'A brand only sees how many people came, never who.')}</Text></Card>
      {d.hidden.length ? <><Text style={head()}>{$t('app.shop.brand_hidden', 'Hidden brands')}</Text><Card style={{ paddingVertical: vsp(4) }}>{d.hidden.map(h => <Row key={h.id} title={h.name} right={<Chip label={$t('app.shop.brand_back', 'Show again')} onPress={() => set({ unhide: h.id })} />} />)}</Card></> : null}</> : null}</ShopPage>;
}
