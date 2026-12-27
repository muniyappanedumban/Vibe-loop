// LoopVib Business, steps 2 and 3 (server: backend/app/biz_shop.py, biz_tools.py; switches bizCatalog, bizBooking, bizLabels, bizReplies, bizBroadcast, all OFF).
// The shop's own list, the orders and bookings list, a booking form, and the bar in a chat that opens them. Nothing is paid here and no screen says so.
import { usePayShown } from '../../lib/payShown';
import React, { useCallback, useEffect, useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { CBtn, CCard, CChip, CHeader, CInput, CRow, CScreen, CSegmented, CToggleRow, ct, useCToast } from '../ui';
import { Again } from '../Again';
import { CC } from '../theme';
import { pickMedia } from '../media';
import { When } from '../../screens/MyPlans';
import { mediaUri } from '../../lib/mediaUri';
import { S } from '../../theme/tokens';
import { call } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { uploadMedia } from '../../lib/uploads';
import { paiseOf } from '../../lib/chatToolRules';
import { orderWord, repliesFor, rupeesOf } from '../../lib/bizShopRules';
import { SendItem } from '../ChatParts';
import { ShareProducts } from '../ShopCards';
import { CartBar, RajiSheet, StoreMenuSheet, useChatStore, type StoreInChat } from '../ChatOrder';
import { dateTime } from '../../lib/locale';
import { doorOf } from '../../shop/growRules';
import { doorWord } from '../../shop/StoreFrom';

const useOn = (k: string) => useConfig(x => (x.cfg.features as any)[k] === true);
const failed = (e: any) => e?.message ?? $t('app.chat.BizShopKeep.failed', 'That didn’t work. Try again.');
const loading = () => $t('app.chat.BizChatTools.loading', 'Loading…');

type Thing = { id: string; title: string; desc: string; price: number; picture: string | null; stock: number | null; active: boolean };
type Form = { id?: string; title: string; price: string; desc: string; stock: string; picture: string | null };
const EMPTY: Form = { title: '', price: '', desc: '', stock: '', picture: null };
/** The owner's own catalogue: add, change, take off and put back. */
export function BizCatalogue() {
  const { toast, show } = useCToast(); const [list, setList] = useState<Thing[] | null>(null); const [no, setNo] = useState<string | null>(null); const [f, setF] = useState<Form | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { setNo(null); call<Thing[]>('GET', '/me/catalogue').then(setList).catch(e => setNo(failed(e))); }, []);
  useEffect(load, [load]);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), true); } finally { setBusy(false); } };
  const picture = () => run(async () => { const m = await pickMedia('gallery', 'images'); if (m) { const url = (await uploadMedia(m.uri, m.mime, m.name)).url; setF(x => x && { ...x, picture: url }); } });
  const save = () => run(async () => { if (!f) return;
    const body = { title: f.title.trim(), desc: f.desc.trim(), price: f.price.trim() ? paiseOf(f.price) : 0, stock: f.stock ? Number(f.stock) : null, previewUrl: f.picture };
    await (f.id ? call('PATCH', `/store/products/${f.id}`, body) : call('POST', '/store/products', { ...body, kind: 'physical' }));
    setF(null); load(); show($t('app.chat.BizChatTools.saved', 'Saved')); });
  const bad = !!f && (!f.title.trim() || (!!f.price.trim() && !paiseOf(f.price)));
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.BizCatalogue.title', 'My catalogue')} sub={$t('app.chat.BizCatalogue.sub', 'Customers order in the chat and pay you directly')} />
    {f ? <CCard style={{ marginBottom: S.md }}>
      <CInput label={$t('app.chat.BizCatalogue.name', 'Name')} value={f.title} maxLength={120} onChangeText={title => setF({ ...f, title })} />
      <CInput label={$t('app.chat.BizCatalogue.price', 'Price in rupees (empty: ask for the price)')} value={f.price} maxLength={9} keyboardType="decimal-pad" onChangeText={price => setF({ ...f, price })} />
      <CInput label={$t('app.chat.BizCatalogue.desc', 'About it')} value={f.desc} maxLength={2000} multiline onChangeText={desc => setF({ ...f, desc })} />
      <CInput label={$t('app.chat.BizCatalogue.stock', 'How many you have (empty: no limit)')} value={f.stock} maxLength={6} keyboardType="number-pad" onChangeText={v => setF({ ...f, stock: v.replace(/\D/g, '') })} />
      {f.picture ? <Image source={{ uri: mediaUri(f.picture) ?? f.picture }} style={{ width: '100%', height: 160, borderRadius: 14, marginBottom: S.sm }} accessible={false} /> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <CBtn small kind="ghost" title={f.picture ? $t('app.chat.BizCatalogue.change_picture', 'Change picture') : $t('app.chat.BizCatalogue.add_picture', 'Add a picture')} disabled={busy} onPress={picture} />
        <CBtn small title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy || bad} onPress={save} /><CBtn small kind="ghost" title={$t('app.chat.BizCatalogue.cancel', 'Cancel')} onPress={() => setF(null)} /></View></CCard>
      : list ? <CBtn title={$t('app.chat.BizCatalogue.add', 'Add an item')} onPress={() => setF(EMPTY)} style={{ marginBottom: S.md }} /> : null}
    {!list ? <><Text style={ct.small}>{no ?? loading()}</Text>{no ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.retry', 'Try again')} onPress={load} /> : null}</> : null}
    {list && !list.length && !f ? <Text style={ct.small}>{$t('app.chat.BizCatalogue.empty', 'Nothing here yet. Add what you sell or offer.')}</Text> : null}
    {list?.map(x => <CCard key={x.id} dim={!x.active} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md }}>
      {x.picture ? <Image source={{ uri: mediaUri(x.picture) ?? x.picture }} style={{ width: 64, height: 64, borderRadius: 12 }} accessible={false} /> : null}
      <View style={{ flex: 1 }}><Text style={ct.h3}>{x.title}</Text><Text style={ct.small}>{rupeesOf(x.price) ?? $t('app.chat.BizShop.ask_price', 'Ask for the price')}{x.stock === null ? '' : ` · ${$t('app.chat.BizCatalogue.left', '{n} left').replace('{n}', String(x.stock))}`}{x.active ? '' : ` · ${$t('app.chat.BizCatalogue.hidden', 'Not shown')}`}</Text></View></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        <CBtn small kind="ghost" title={$t('app.chat.BizCatalogue.change', 'Change')} onPress={() => setF({ id: x.id, title: x.title, price: x.price ? String(x.price / 100) : '', desc: x.desc, stock: x.stock === null ? '' : String(x.stock), picture: x.picture })} />
        <CBtn small kind="ghost" title={x.active ? $t('app.chat.BizCatalogue.hide', 'Take off') : $t('app.chat.BizCatalogue.show', 'Show again')} disabled={busy} onPress={() => run(async () => { await call('PATCH', `/store/products/${x.id}`, { active: !x.active }); load(); })} /></View></CCard>)}
  </CScreen>{toast}</View>;
}

type Row = { id: string; kind: 'order' | 'booking'; status: string; at: number; when: number | null; note: string | null; total: number; items: { title: string; qty: number }[]; with: string | null; convId: string | null; moves: string[] };
const whenText = (ms: number) => dateTime(new Date(ms), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
/** Orders and bookings: the ones a shop got, and the ones this person made. */
export function BizOrders({ navigation }: any) {
  const photos = useOn('orderProof');
  const { toast, show } = useCToast(); const [side, setSide] = useState<'shop' | 'buyer'>('shop'); const [d, setD] = useState<{ items: Row[]; more: boolean } | null>(null); const [no, setNo] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback((s: 'shop' | 'buyer') => { setNo(null); return call<{ items: Row[]; more: boolean }>('GET', `/me/biz-orders?side=${s}`).then(setD).catch(e => setNo(failed(e))); }, []);
  useEffect(() => { setD(null); load(side); }, [side, load]);
  const move = async (x: Row, status: string) => { if (busy) return; setBusy(true); try { await call('POST', `/biz-orders/${x.id}/status`, { status }); } catch (e) { show(failed(e), true); } await load(side); setBusy(false); };
  const older = async () => { if (!d || busy) return; setBusy(true); try { const r = await call<{ items: Row[]; more: boolean }>('GET', `/me/biz-orders?side=${side}&before=${d.items[d.items.length - 1].at}`); setD({ items: [...d.items, ...r.items], more: r.more }); } catch (e) { show(failed(e), true); } setBusy(false); };
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.BizOrders.title', 'Orders and bookings')} />
    <CSegmented value={side} onChange={setSide} style={{ marginBottom: S.md }} options={[{ key: 'shop', label: $t('app.chat.BizOrders.from_customers', 'From customers') }, { key: 'buyer', label: $t('app.chat.BizOrders.mine', 'Mine') }]} />
    {!d ? no ? <Again text={no} onPress={() => { void load(side); }} /> : <Text style={ct.small}>{loading()}</Text> : !d.items.length ? <Text style={ct.small}>{$t('app.chat.BizOrders.empty', 'Nothing here yet.')}</Text> : null}
    {d?.items.map(x => <CCard key={x.id} style={{ marginBottom: S.sm }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[ct.h3, { flex: 1 }]}>{x.with ?? $t('app.chat.BizOrders.left', 'Someone who left')}</Text><Text style={[ct.small, { fontWeight: '700' }]}>{orderWord(x.status, $t)}</Text></View>
      <Text style={ct.small}>{x.kind === 'booking' && x.when ? `${$t('app.chat.BizOrders.booking', 'Booking')} · ${whenText(x.when)}` : `${x.items.map(i => `${i.qty} × ${i.title}`).join(', ')} · ${rupeesOf(x.total) ?? ''}`}</Text>
      {x.note ? <Text style={[ct.small, { color: CC.ink }]}>{x.note}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {x.moves.map(m => <CChip key={m} label={({ accepted: $t('app.chat.BizOrders.accept', 'Accept'), ready: $t('app.chat.Order.ready', 'Mark ready'), done: $t('app.chat.BizOrders.done', 'Complete'), cancelled: $t('app.chat.BizOrders.cancel', 'Cancel') } as Record<string, string>)[m] ?? m} onPress={() => move(x, m)} />)}
        {photos && x.kind === 'order' && x.status !== 'new' ? <CChip label={$t('app.chat.BizOrders.photos', 'Photos')} onPress={() => navigation.navigate('OrderProof', { id: x.id })} /> : null}
        {x.convId ? <CChip label={$t('app.chat.BizOrders.open_chat', 'Open chat')} onPress={() => navigation.navigate('ChatRoom', { id: x.convId })} /> : null}</View></CCard>)}
    {d?.more ? <CBtn small kind="ghost" title={$t('app.chat.BizOrders.older', 'Older')} disabled={busy} onPress={older} /> : null}
  </CScreen>{toast}</View>;
}

/** A customer asks for a time. The business answers in the chat. */
export function BizBook({ route, navigation }: any) {
  const { id, text } = route?.params ?? {}; const { toast, show } = useCToast(); const [first] = useState(() => Math.ceil((Date.now() + 3_600_000) / 1_800_000) * 1_800_000);
  const [at, setAt] = useState<number | undefined>(first); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const send = async () => { if (busy || !at) return; setBusy(true); try { const r = await call<{ convId: string }>('POST', `/businesses/${encodeURIComponent(id)}/booking`, { when: at, note: note.trim() }); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e) { show(failed(e), true); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.BizBook.title', 'Book a time')} sub={$t('app.chat.BizBook.sub', 'The business accepts it or answers in the chat')} />
    {text ? <Text style={[ct.small, { marginBottom: S.md }]}>{text}</Text> : null}
    <When from={first} onChange={setAt} future />
    <CInput label={$t('app.chat.BizBook.note', 'What it is for (optional)')} value={note} maxLength={300} multiline onChangeText={setNote} />
    <CBtn title={$t('app.chat.BizBook.send', 'Ask for this time')} disabled={busy || !at} onPress={send} />
  </CScreen>{toast}</View>;
}

type InChat = { mine: { labels: { id: string; name: string; color: string }[]; picked: string[]; replies: { short: string; text: string }[]; pay?: boolean; /** shopInHush: the owner's own store, for Send products */ storeCards?: string } | null; shop: { id: string; catalogue: boolean; booking: boolean; bookingText: string; broadcasts: boolean; optedIn: boolean; /** shopInHush: the store's own Shop wins over the simple catalogue */ store?: StoreInChat } | null };
/** A business asks its customer for the amount of an order (bizPay, OFF). The customer pays through LoopVib's payment page; nothing is taken here. */
function BizAskPay({ cid, onClose }: { cid: string; onClose: () => void }) {
  const [amount, setAmount] = useState(''); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const paise = paiseOf(amount);
  const send = () => { if (busy || !paise) return; setBusy(true); setErr(''); call('POST', `/conv/${cid}/pay-request`, { amount: paise, note: note.trim() }).then(onClose).catch(e => setErr(failed(e))).finally(() => setBusy(false)); };
  return <CCard style={{ marginTop: S.sm, gap: S.sm }}>
    <CInput label={$t('app.chat.Upi.amount', 'Amount in rupees')} keyboardType="decimal-pad" value={amount} onChangeText={setAmount} maxLength={10} />
    <CInput label={$t('app.chat.Upi.note', 'What it is for (optional)')} value={note} onChangeText={setNote} maxLength={200} />
    {err ? <Text style={ct.small}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t('app.chat.Upi.send', 'Send request')} disabled={busy || !paise} onPress={send} /><CBtn small kind="ghost" title={$t('app.chat.Upi.close', 'Close')} onPress={onClose} /></View>
  </CCard>;
}
/** features.bizQuotes (OFF): a priced quotation with GST, sent as a card in this chat (server biz_quotes.py). */
function BizQuote({ cid, onClose }: { cid: string; onClose: () => void }) {
  const [lines, setLines] = useState([{ title: '', qty: '1', price: '' }]); const [gst, setGst] = useState(0); const [days, setDays] = useState('7'); const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const ok = lines.filter(l => l.title.trim() && Number(l.qty) >= 1 && paiseOf(l.price) != null);
  const set = (i: number, k: 'title' | 'qty' | 'price', v: string) => setLines(lines.map((l, j) => j === i ? { ...l, [k]: v } : l));
  const send = () => { if (busy || !ok.length) return; setBusy(true); setErr('');
    call('POST', `/conv/${cid}/quotes`, { lines: ok.map(l => ({ title: l.title.trim(), qty: Number(l.qty), paise: paiseOf(l.price) })), gstPct: gst, validDays: Math.max(1, Math.min(60, Number(days) || 7)), note: note.trim() })
      .then(onClose).catch(e => setErr(failed(e))).finally(() => setBusy(false)); };
  return <CCard style={{ marginTop: S.sm, gap: S.sm }}>
    {lines.map((l, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm }}>
      <View style={{ flex: 3 }}><CInput label={$t('app.chat.BizQuote.item', 'Item')} value={l.title} onChangeText={v => set(i, 'title', v)} maxLength={80} /></View>
      <View style={{ flex: 1 }}><CInput label={$t('app.chat.BizQuote.qty', 'Qty')} keyboardType="number-pad" value={l.qty} onChangeText={v => set(i, 'qty', v)} maxLength={6} /></View>
      <View style={{ flex: 2 }}><CInput label={$t('app.chat.BizQuote.price', 'Price ₹ each')} keyboardType="decimal-pad" value={l.price} onChangeText={v => set(i, 'price', v)} maxLength={10} /></View></View>)}
    {lines.length < 30 ? <CChip label={$t('app.chat.BizQuote.add', 'Add a line')} onPress={() => setLines([...lines, { title: '', qty: '1', price: '' }])} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{[0, 5, 12, 18, 28, 40].map(g => <CChip key={g} active={gst === g} label={`GST ${g}%`} onPress={() => setGst(g)} />)}</View>
    <CInput label={$t('app.chat.BizQuote.days', 'Valid for days')} keyboardType="number-pad" value={days} onChangeText={setDays} maxLength={2} />
    <CInput label={$t('app.chat.BizQuote.note', 'Note (optional)')} value={note} onChangeText={setNote} maxLength={300} />
    {err ? <Text style={ct.small}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t('app.chat.BizQuote.send', 'Send quotation')} disabled={busy || !ok.length} onPress={send} /><CBtn small kind="ghost" title={$t('app.chat.Upi.close', 'Close')} onPress={onClose} /></View>
  </CCard>;
}
/** Above the typing box of a 1:1 chat. A customer: the shop, a booking, messages to its customers. A business: its labels, and saved replies after "/". */
export function BizBar({ convId, group, draft, setDraft, navigation }: { convId: string; group?: boolean; draft: string; setDraft: (t: string) => void; navigation: any }) {
  const on = [useOn('bizCatalog'), useOn('bizBooking'), useOn('bizLabels'), useOn('bizReplies'), useOn('bizBroadcast'), useOn('bizPay'), useOn('bizQuotes'), useOn('shopInHush')].some(Boolean) && !group; const [ask, setAsk] = useState(false); const plans = useOn('bizMessagePlan'); const quotes = useOn('bizQuotes'); const [quote, setQuote] = useState(false); const items = useOn('bizCatalog'); const [item, setItem] = useState(false);
  const payNow = usePayShown('shop'); const [d, setD] = useState<InChat | null>(null); const [pick, setPick] = useState(false); const [err, setErr] = useState(''); const [cards, setCards] = useState(false);
  const load = useCallback(() => call<InChat>('GET', `/conv/${convId}/business`).then(x => { setD(x); useChatStore.setState({ [convId]: x.shop?.store ?? undefined }); }).catch(() => setD(null)), [convId]);
  const [raji, setRaji] = useState(false); const [menu, setMenu] = useState(false); const menuOn = useOn('shopChatMenu');
  useEffect(() => { if (on) load(); else setD(null); return navigation?.addListener?.('focus', () => { if (on) load(); }); }, [on, load, navigation]);
  const doors = useOn('leadDoors'); const [door, setDoor] = useState<string | null>(null); const owns = !!d?.mine?.storeCards;      // the store's owner: how this buyer first came to the store (server: shop_doors.py; leadDoors OFF)
  useEffect(() => { if (doors && owns) call<{ door: unknown }>('GET', `/conv/${convId}/door`).then(x => { const w = doorOf(x.door); setDoor(w ? doorWord(w) : null); }).catch(() => setDoor(null)); else setDoor(null); }, [doors, owns, convId]);
  if (!on || !d || (!d.shop && !d.mine)) return null;
  const put = async (path: string, body: object) => { setErr(''); try { await call('PUT', path, body); } catch (e) { setErr(failed(e)); } load(); };
  const { mine, shop } = d; const found = mine ? repliesFor(draft, mine.replies) : []; const tags = mine?.labels.filter(l => mine.picked.includes(l.id)) ?? [];
  if (found.length) return <CCard style={{ marginBottom: S.sm, paddingVertical: S.xs }}>{found.map(r => <CRow key={r.short} title={`/${r.short}`} sub={r.text} onPress={() => setDraft(r.text)} />)}</CCard>;
  if (draft) return null;      // while typing, the box keeps its room
  const order = shop?.store?.chips.find(c => c.id === 'order');
  return <View style={{ marginBottom: S.sm }}>
    {shop?.store?.cart ? <CartBar convId={convId} /> : null}
    <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: S.sm }}>
      {shop?.catalogue ? <CChip label={$t('app.chat.BizBar.shop', 'Shop')} onPress={() => navigation.navigate('BizShop', { id: shop.id })} /> : null}
      {shop?.store?.chips.map(c => <CChip key={c.id} active={c.id === 'order'} label={$t(`app.chat.BizBar.store_${c.id}`, c.label)} onPress={() => { const st = shop.store!; if (c.id === 'shop') navigation.navigate('ShopStorePage', { id: st.id, door: 'chat' }); else if (c.id === 'order' && c.orderId) navigation.navigate('ShopOrder', { id: c.orderId }); else (st.raji ? setRaji(true) : navigation.navigate('ShopHelp')); }} />)}
      {shop?.booking ? <CChip label={$t('app.chat.BizBook.title', 'Book a time')} onPress={() => navigation.navigate('BizBook', { id: shop.id, text: shop.bookingText })} /> : null}
      {shop?.broadcasts ? <CChip active={shop.optedIn} label={shop.optedIn ? $t('app.chat.BizBar.news_on', 'Their news: on') : $t('app.chat.BizBar.news_off', 'Get their news')} onPress={() => put(`/businesses/${shop.id}/broadcasts`, { on: !shop.optedIn })} /> : null}
      {plans && shop?.broadcasts && shop.optedIn ? <CChip label={$t('app.chat.BizBar.quiet', 'Quiet for a month')} onPress={() => navigation.navigate('BusinessMessages')} /> : null}
      {tags.map(l => <CChip key={l.id} active label={l.name} onPress={() => setPick(v => !v)} />)}
      {mine?.labels.length ? <CChip label={$t('app.chat.BizBar.label', 'Label')} onPress={() => setPick(v => !v)} /> : null}
      {mine?.pay && payNow ? <CChip label={$t('app.chat.BizBar.ask_pay', 'Ask for payment')} active={ask} onPress={() => setAsk(v => !v)} /> : null}
      {mine && quotes ? <CChip label={$t('app.chat.BizBar.quote', 'Send a quotation')} active={quote} onPress={() => setQuote(v => !v)} /> : null}
      {mine && items ? <CChip label={$t('app.chat.ChatParts.send_item', 'Send an item')} active={item} onPress={() => setItem(v => !v)} /> : null}
      {mine?.storeCards ? <CChip label={$t('app.chat.BizBar.send_products', 'Send products')} active={cards} onPress={() => setCards(v => !v)} /> : null}
      {mine?.storeCards && menuOn ? <CChip label={$t('app.chat.BizBar.store_menu', 'Menu on hello')} active={menu} onPress={() => setMenu(true)} /> : null}
      {door ? <CChip label={`${$t('app.chat.BizBar.came_from', 'Came from:')} ${door}`} /> : null}
    </ScrollView>
    {quote && mine && quotes ? <BizQuote cid={convId} onClose={() => setQuote(false)} /> : null}
    {item && mine && items ? <SendItem cid={convId} onClose={() => setItem(false)} show={m => setErr(m)} /> : null}
    {cards && mine?.storeCards ? <ShareProducts cid={convId} onClose={() => setCards(false)} show={m => setErr(m)} /> : null}
    {ask && mine?.pay && payNow ? <BizAskPay cid={convId} onClose={() => setAsk(false)} /> : null}
    {pick && mine ? <CCard style={{ marginTop: S.sm }}>{mine.labels.map(l => <CToggleRow key={l.id} label={l.name} value={mine.picked.includes(l.id)} onChange={v => put(`/conv/${convId}/biz-labels`, { labels: v ? [...mine.picked, l.id] : mine.picked.filter(x => x !== l.id) })} />)}</CCard> : null}
    {shop?.store?.raji ? <RajiSheet open={raji} onClose={() => setRaji(false)} store={shop.store} partId={order?.partId ?? null} show={m => setErr(m)} toStore={setDraft} /> : null}
    {mine?.storeCards && menuOn ? <StoreMenuSheet sid={mine.storeCards} open={menu} onClose={() => setMenu(false)} show={m => setErr(m)} /> : null}
    {err ? <Text style={ct.small}>{err}</Text> : null}</View>;
}
