// The store's side: products that open another store's page (paste a link, is this right?, links that need care) and the brand check (server: shop_links.py, shop_brands.py).
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Row, Section, Tag, useToast } from '../components/UI';
import { ApiError } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { openLink } from '../lib/guard';
import { C, S, T } from '../theme/tokens';
import { ban, type Looked } from './bannerApi';
import { keep } from './storeApi';
import { Frame, Off, Pic, Wait, failed, photosUp, useLoad, useStore, wrap } from './storeKit';
import { ProductForm } from './StoreProducts';
import { bodyOfItem, draft, draftOf, lacks, newKey, type Draft } from './storeRules';

const K = 'app.shop.links.';
const useRun = (show: (m: string, k?: any) => void) => { const [busy, setBusy] = useState(''); const run = async (word: string, f: () => Promise<void>) => { if (busy) return; setBusy(word); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(''); } }; return { busy, run }; };
/** "ask": this store isn't on the list yet; the person can ask for it. */
const mayAsk = (e: unknown): boolean => e instanceof ApiError && e.status === 409 && (e.body?.detail?.code ?? e.body?.code) === 'ask';

export function ShopStoreLinks({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopLinks'), { store } = useStore(id); const l = useLoad(id && on ? () => ban.links(id) : null, [id, on]); const { toast, show } = useToast(), { busy, run } = useRun(show);
  const [url, setUrl] = useState(''), [got, setGot] = useState<Looked | null>(null), [d, setD] = useState<Draft | null>(null), [ask, setAsk] = useState(false), [tried, setTried] = useState(false); const key = useRef(newKey());
  const title = $t(K + 'title', 'Products of other pages'); if (!on) return <Off title={title} />;
  const begin = (r: Looked) => { const f = r.found; setGot(r); setD(f ? draftOf({ name: f.name ?? '', about: f.about ?? '', price: f.price ?? null, brand: f.brand ?? '', barcode: f.barcode ?? '' } as any) : draft()); setTried(false); key.current = newKey(); };
  const look = () => run($t(K + 'reading', 'Reading the page…'), async () => { setAsk(false); try { begin(await ban.look(id, url.trim())); } catch (e) { if (mayAsk(e)) setAsk(true); throw e; } });
  const theirs = () => run($t(K + 'pics', 'Bringing in the pictures…'), async () => { const r = await ban.pictures(id, got!.url); setD(x => x && { ...x, pictures: [...x.pictures, ...r.pictures].slice(0, 10) }); });
  const own = () => run($t(K + 'pics', 'Bringing in the pictures…'), async () => { const u = await photosUp('gallery', 10 - (d?.pictures.length ?? 0)); if (u.length) setD(x => x && { ...x, pictures: [...x.pictures, ...u].slice(0, 10) }); });
  const send = () => run($t(K + 'sending', 'Sending…'), async () => { if (!d || !got) return; const asks = d.kindId ? (await keep.asks(d.kindId)).asks : []; if (lacks(d, asks).length) { setTried(true); throw new Error($t(K + 'fill', 'Fill in what is missing first.')); }
    await keep.add(id, { ...bodyOfItem(d, true), url: got.url, orderWays: ['outside'], key: key.current } as any); setGot(null); setD(null); setUrl(''); l.load(); show($t(K + 'sent', 'Sent. It is checked, then people see it.')); });
  const again = (pid: string) => run($t(K + 'reading', 'Reading the page…'), async () => { const x = await ban.check(id, pid); l.set({ ...l.v!, items: l.v!.items.map(i => (i.id === pid ? x : i)) }); });
  const care = l.v?.items.filter(i => ['gone', 'off', 'silent', 'price'].includes(i.state)) ?? [], fine = l.v?.items.filter(i => !care.includes(i)) ?? [];
  const line = (i: (typeof fine)[number]) => <Card key={i.id} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Pic uri={i.picture} /><View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={2}>{i.name}</Text><Text style={T.small}>{i.host}</Text><Text style={[T.small, care.includes(i) ? { color: C.danger } : null]}>{i.says}{i.hidden ? `. ${$t(K + 'hidden', 'Hidden from people')}` : ''}</Text></View></View>
    <View style={[wrap, { marginTop: S.sm }]}><Chip label={$t(K + 'check', 'Look again')} onPress={() => again(i.id)} /><Chip label={$t(K + 'change', 'Change it')} onPress={() => navigation.navigate('ShopStoreProduct', { id, product: i.id })} /><Chip label={$t(K + 'open', 'Open the page')} onPress={() => openLink(i.url)} /></View></Card>;
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreProducts" store={store} title={title} sub={$t(K + 'sub', 'People buy on that page. LoopVib only opens it.')}>
    {busy ? <Card style={{ marginBottom: S.md }}><Text accessibilityLiveRegion="polite" style={T.body}>{busy}</Text></Card> : null}
    {!d ? <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'paste', 'The link of the product')} value={url} onChangeText={x => { setUrl(x); setAsk(false); }} placeholder={$t("app.shop.StoreLinks.https", "https://")} autoCapitalize="none" autoCorrect={false} keyboardType="url" maxLength={600} /><View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'read', 'Read the page')} disabled={!!busy || url.trim().length < 8} onPress={look} />
      {ask ? <Btn small kind="ghost" title={$t(K + 'ask', 'Ask LoopVib to allow this store')} onPress={() => run($t(K + 'sending', 'Sending…'), async () => { await ban.askStore(id, url.trim()); setAsk(false); show($t(K + 'asked', 'Asked. A person looks at that store first.')); })} /> : null}</View></Card> : null}
    {d && got ? <><Card style={{ marginBottom: S.md }}><Text style={T.h3}>{got.found ? $t(K + 'right', 'Is this right?') : $t(K + 'type', 'Type it yourself')}</Text><Text style={T.small}>{got.store.name}, {got.store.host}</Text>{got.why ? <Text style={[T.body, { marginTop: S.sm }]}>{got.why}</Text> : null}{got.found?.soldOut ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'sold', 'That page says it is sold out.')}</Text> : null}
        {got.same.map(x => <Text key={x.id} style={[T.small, { marginTop: 4 }]}>{x.mine ? $t(K + 'have', 'You have it already: {n}').replace('{n}', x.name) : $t(K + 'others', '{s} has the same: {n}').replace('{s}', x.store).replace('{n}', x.name)}</Text>)}
        <View style={[wrap, { marginTop: S.sm }]}>{got.mayUsePictures ? <Chip icon="image" label={$t(K + 'theirs', 'Use the {n} pictures of the page').replace('{n}', String(got.pictures))} onPress={theirs} /> : null}<Chip icon="plus" label={$t(K + 'own', 'Add my own pictures')} onPress={own} /></View>{got.pictures && !got.mayUsePictures ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'no_pics', 'That store has not allowed us to use its pictures.')}</Text> : null}</Card>
      <ProductForm d={d} put={x => setD(o => o && { ...o, ...x })} isNew tried={tried} /><View style={[wrap, { marginTop: S.md }]}><Btn title={$t(K + 'send', 'Send it to be checked')} disabled={!!busy} onPress={send} /><Btn kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => { setD(null); setGot(null); }} /></View></> : null}
    {!d ? <><Wait v={l.v} err={l.err} load={l.load} />{care.length ? <Section title={$t(K + 'care', 'Links that need care')}>{care.map(line)}</Section> : null}{fine.length ? <Section title={$t(K + 'fine', 'My links')}>{fine.map(line)}</Section> : null}
      {l.v?.items.length ? <Text style={T.small}>{$t(K + 'every', 'Each page is looked at every {n} hours. One that is gone is hidden until it is back.').replace('{n}', String(l.v.everyH))}</Text> : l.v ? <Text style={T.body}>{$t(K + 'none', 'No links yet.')}</Text> : null}</> : null}
  </Frame>{toast}</View>;
}

const STATE = (s: string) => ({ waiting: $t(K + 'b_waiting', 'Being checked'), yes: $t(K + 'b_yes', 'Checked'), no: $t(K + 'b_no', 'Not accepted') } as Record<string, string>)[s] ?? s;
export function ShopBrands({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shop'), { store } = useStore(id); const l = useLoad(id && on ? () => ban.brands(id) : null, [id, on]); const { toast, show } = useToast(), { busy, run } = useRun(show);
  const [add, setAdd] = useState(!!route?.params?.brand), [brand, setBrand] = useState(String(route?.params?.brand ?? '')), [way, setWay] = useState<'own' | 'seller'>('seller'), [papers, setPapers] = useState<string[]>([]); const title = $t(K + 'brands', 'Brands I sell'); if (!on) return <Off title={title} />;
  const send = () => run($t(K + 'sending', 'Sending…'), async () => { if (brand.trim().length < 2) throw new Error($t(K + 'b_name_need', "Write the brand's name")); if (!papers.length) throw new Error($t(K + 'b_paper_need', 'Add a photo of the paper')); const x = await ban.sendBrand(id, { brand: brand.trim(), as: way, papers }); l.set({ items: [x, ...(l.v?.items ?? []).filter(i => i.brand !== x.brand)] }); setAdd(false); setBrand(''); setPapers([]); show($t(K + 'b_sent', 'Sent. A person looks at it.')); });
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreProducts" store={store} title={title} sub={$t(K + 'b_sub', "A known brand's products go live when its paper is checked.")} right={add ? undefined : <Btn small icon="plus" title={$t(K + 'b_add', 'Add')} onPress={() => setAdd(true)} />}><Wait v={l.v} err={l.err} load={l.load} />
    {busy ? <Text accessibilityLiveRegion="polite" style={T.body}>{busy}</Text> : null}
    {add ? <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'b_name', 'Brand')} value={brand} onChangeText={setBrand} maxLength={60} /><View style={[wrap, { marginVertical: S.md }]}><Chip label={$t(K + 'b_seller', 'I may sell it')} active={way === 'seller'} onPress={() => setWay('seller')} /><Chip label={$t(K + 'b_own', 'It is my brand')} active={way === 'own'} onPress={() => setWay('own')} /></View>
      <Text style={T.small}>{way === 'own' ? $t(K + 'b_own_paper', 'Trade mark paper, or another proof that it is yours.') : $t(K + 'b_seller_paper', 'A bill from the brand, or its letter that you may sell.')} {$t(K + 'b_private', 'Only our staff see it.')}</Text><View style={[wrap, { marginTop: S.sm }]}>{papers.map(p => <Pic key={p} uri={p} size={72} />)}{papers.length < 4 ? <Chip icon="image" label={$t(K + 'b_photo', 'Add a photo')} onPress={() => run($t(K + 'pics', 'Bringing in the pictures…'), async () => { const u = await photosUp('gallery', 4 - papers.length); setPapers(x => [...x, ...u].slice(0, 4)); })} /> : null}</View>
      <View style={[wrap, { marginTop: S.lg }]}><Btn small title={$t(K + 'send', 'Send it to be checked')} disabled={!!busy} onPress={send} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setAdd(false)} /></View></Card> : null}
    {l.v && !l.v.items.length && !add ? <Text style={T.body}>{$t(K + 'b_none', 'No brands yet. Products without a brand need nothing here.')}</Text> : null}
    {l.v?.items.map(b => <Card key={b.brand} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.sm }}><Text style={[T.h3, { flex: 1 }]}>{b.brand}</Text><Tag label={STATE(b.state)} /></View><Text style={T.small}>{b.as === 'own' ? $t(K + 'b_own', 'It is my brand') : $t(K + 'b_seller', 'I may sell it')}</Text>{b.why ? <Text style={T.body}>{b.why}</Text> : null}{b.state === 'no' ? <View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Chip label={$t(K + 'b_again', 'Send another paper')} onPress={() => { setBrand(b.brand); setWay(b.as); setAdd(true); }} /></View> : null}</Card>)}</Frame>{toast}</View>;
}
