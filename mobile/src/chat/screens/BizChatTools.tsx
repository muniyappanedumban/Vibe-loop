// R163 business chat tools (server: backend/app/biz_tools.py). Each part shows only while its switch is on for this account.
import { sayWith } from '../../lib/sayWith';
import { noGreen } from '../../theme/skylineTheme';   // R190: no green under Skyline
import { t as $t } from '../../lib/config';
import React, { useEffect, useState } from 'react';
import { Image, View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, CToggleRow, useCToast, ct } from '../ui';
import { Again } from '../Again';
import { call } from '../../lib/api';
import { mediaUri } from '../../lib/mediaUri';
import { rupeesOf } from '../../lib/bizShopRules';

type Away = { on: boolean; text: string; days: number[]; from: string; to: string };
type Tools = { booking: { on: boolean; text: string }; away: Away; greeting: { on: boolean; text: string }; labels: { id: string; name: string; color: string }[]; replies: { short: string; text: string }[];
  parts: Record<'bizAway' | 'bizGreeting' | 'bizLabels' | 'bizReplies' | 'bizStats' | 'bizBroadcast' | 'bizCatalog' | 'bizBooking', boolean> };
type Stats = { chats: number; received: number; sent: number; answered: number; automatic: number };
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 20);

export function BizChatTools({ navigation }: any) {
  const { toast, show } = useCToast(); const [t, setT] = useState<Tools | null>(null); const [no, setNo] = useState<string | null>(null);
  const [st, setSt] = useState<Stats | null>(null); const [label, setLabel] = useState(''); const [short, setShort] = useState(''); const [reply, setReply] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => { setNo(null); call<Tools>('GET', '/me/biz-tools').then(x => { setT(x); if (x.parts.bizStats) call<Stats>('GET', '/me/biz-tools/stats?days=7').then(setSt).catch(() => {}); }).catch(e => setNo(e?.message ?? $t('app.chat.screens.BizChatTools.not_available', 'Not available'))); };
  useEffect(() => { load(); }, []);
  const save = async (body: Partial<Tools>) => { if (busy) return; setBusy(true); try { setT(await call<Tools>('PUT', '/me/biz-tools', body)); show($t('app.chat.BizChatTools.saved', 'Saved')); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_saved', 'Not saved'), true); } finally { setBusy(false); } };
  if (!t) return <CScreen><CHeader title={$t('app.chat.BizChatTools.title', 'Business chat tools')} />{no ? <Again text={no} onPress={load} /> : <Text style={ct.small}>{$t('app.chat.BizChatTools.loading', 'Loading…')}</Text>}</CScreen>;
  const a = t.away;
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={$t('app.chat.BizChatTools.title', 'Business chat tools')} sub={$t('app.chat.BizChatTools.sub', 'Replies and order for your customers')} />
    {t.parts.bizStats && st ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.last_7', 'Last 7 days')}</Text>
      <Text style={ct.small}>{st.chats} {st.chats === 1 ? $t('app.chat.BizChatTools.chat', 'chat') : $t('app.chat.BizChatTools.chats', 'chats')} · {st.received} {$t('app.chat.BizChatTools.received', 'received')} · {st.sent} {$t('app.chat.BizChatTools.sent', 'sent')} · {st.answered} {$t('app.chat.BizChatTools.answered', 'answered')}</Text></CCard> : null}
    {t.parts.bizBroadcast ? <CBtn small kind="ghost" title={$t('app.chat.BizBroadcasts.title', 'Broadcast lists')} onPress={() => navigation.navigate('BizBroadcasts')} style={{ marginBottom: 12, alignSelf: 'flex-start' }} /> : null}
    {t.parts.bizCatalog ? <CBtn small kind="ghost" title={$t('app.chat.BizCatalogue.title', 'My catalogue')} onPress={() => navigation.navigate('BizCatalogue')} style={{ marginBottom: 12, alignSelf: 'flex-start' }} /> : null}
    {t.parts.bizCatalog || t.parts.bizBooking ? <CBtn small kind="ghost" title={$t('app.chat.BizOrders.title', 'Orders and bookings')} onPress={() => navigation.navigate('BizOrders')} style={{ marginBottom: 12, alignSelf: 'flex-start' }} /> : null}
    {t.parts.bizBooking ? <CCard style={{ marginBottom: 12 }}><CToggleRow label={$t('app.chat.BizChatTools.booking', 'Customers may ask for a time')} value={t.booking.on} onChange={on => save({ booking: { ...t.booking, on } })} />
      <CInput label={$t('app.chat.BizChatTools.booking_hint', 'What they can book, e.g. Haircut, 30 minutes')} value={t.booking.text} maxLength={500} multiline onChangeText={text => setT({ ...t, booking: { ...t.booking, text } })} />
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy} onPress={() => save({ booking: t.booking })} /></CCard> : null}
    {t.parts.bizGreeting ? <CCard style={{ marginBottom: 12 }}><CToggleRow label={$t('app.chat.BizChatTools.greeting', 'Greeting message')} value={t.greeting.on} onChange={on => save({ greeting: { ...t.greeting, on } })} />
      <CInput label={$t('app.chat.BizChatTools.greeting_hint', 'Sent once to somebody who writes for the first time')} value={t.greeting.text} maxLength={500} multiline onChangeText={text => setT({ ...t, greeting: { ...t.greeting, text } })} />
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy} onPress={() => save({ greeting: t.greeting })} /></CCard> : null}
    {t.parts.bizAway ? <CCard style={{ marginBottom: 12 }}><CToggleRow label={$t('app.chat.BizChatTools.away', 'Away message')} value={a.on} onChange={on => save({ away: { ...a, on } })} />
      <CInput label={$t('app.chat.BizChatTools.away_hint', 'Sent outside your hours, once a day per chat')} value={a.text} maxLength={500} multiline onChangeText={text => setT({ ...t, away: { ...a, text } })} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{DAYS.map((d, i) => <CBtn key={d} small kind={a.days.includes(i) ? 'aqua' : 'ghost'} title={d} onPress={() => setT({ ...t, away: { ...a, days: a.days.includes(i) ? a.days.filter(x => x !== i) : [...a.days, i].sort() } })} />)}</View>
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><View style={{ flex: 1 }}><CInput label={$t('app.chat.BizChatTools.opens', 'Opens (HH:MM)')} value={a.from} maxLength={5} onChangeText={from => setT({ ...t, away: { ...a, from } })} /></View>
        <View style={{ flex: 1 }}><CInput label={$t('app.chat.BizChatTools.closes', 'Closes (HH:MM)')} value={a.to} maxLength={5} onChangeText={to => setT({ ...t, away: { ...a, to } })} /></View></View>
      <Text style={ct.small}>{$t('app.chat.BizChatTools.india_time', 'Times are India time.')}</Text>
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy} onPress={() => save({ away: a })} /></CCard> : null}
    {t.parts.bizReplies ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.replies', 'Saved replies')}</Text>
      {t.replies.map(r => <View key={r.short} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><Text style={[ct.small, { flex: 1 }]}>/{r.short} · {r.text}</Text>
        <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.remove', 'Remove')} onPress={() => save({ replies: t.replies.filter(x => x.short !== r.short) })} /></View>)}
      <CInput label={$t('app.chat.BizChatTools.shortcut', 'Shortcut, e.g. thanks')} value={short} maxLength={20} onChangeText={x => setShort(slug(x))} />
      <CInput label={$t('app.chat.BizChatTools.reply', 'Reply')} value={reply} maxLength={1000} multiline onChangeText={setReply} />
      <CBtn small title={$t('app.chat.BizChatTools.add', 'Add')} disabled={busy || !short || !reply.trim()} onPress={() => { save({ replies: [...t.replies.filter(x => x.short !== short), { short, text: reply.trim() }] }); setShort(''); setReply(''); }} /></CCard> : null}
    {t.parts.bizLabels ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.labels', 'Chat labels')}</Text>
      <Text style={ct.small}>{$t('app.chat.BizChatTools.labels_hint', 'Only you see them. Put them on a chat with Label, above the message box.')}</Text>
      {t.labels.map(l => <View key={l.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: l.color === noGreen('#16A34A') ? noGreen(l.color) : l.color }} /><Text style={[ct.small, { flex: 1 }]}>{l.name}</Text>
        <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.remove', 'Remove')} onPress={() => save({ labels: t.labels.filter(x => x.id !== l.id) })} /></View>)}
      <CInput label={$t('app.chat.BizChatTools.new_label', 'New label, e.g. Paid')} value={label} maxLength={30} onChangeText={setLabel} />
      <CBtn small title={$t('app.chat.BizChatTools.add', 'Add')} disabled={busy || !slug(label)} onPress={() => { save({ labels: [...t.labels, { id: slug(label), name: label.trim(), color: noGreen('#16A34A') }] }); setLabel(''); }} /></CCard> : null}
  </CScreen>{toast}</View>;
}

type BList = { id: string; name: string; members: string[] };
/** R163 broadcast lists: only people who said yes to this business's broadcasts can be on a list. */
export function BizBroadcasts() {
  const { toast, show } = useCToast(); const [d, setD] = useState<{ lists: BList[]; optedIn: number; people: { id: string; name: string }[] } | null>(null); const [edit, setEdit] = useState<string | null>(null); const [no, setNo] = useState<string | null>(null);
  const [text, setText] = useState(''); const [name, setName] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => { setNo(null); call<{ lists: BList[]; optedIn: number; people: { id: string; name: string }[] }>('GET', '/me/broadcast-lists').then(setD).catch(e => setNo(e?.message ?? $t('app.chat.screens.BizChatTools.not_available', 'Not available'))); };
  useEffect(() => { load(); }, []);
  const send = async (l: BList) => { if (busy || !text.trim()) return; setBusy(true);
    try { const r = await call<{ sent: number; skipped: number }>('POST', `/me/broadcast-lists/${l.id}/send`, { text: text.trim() }); show(sayWith($t('app.chat.BizBroadcasts.sent_to', 'Sent to {x}'), r.sent)); setText(''); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_sent', 'Not sent'), true); } finally { setBusy(false); } };
  const put = async (l: BList, members: string[]) => { if (busy) return; setBusy(true); try { setD(await call('PUT', `/me/broadcast-lists/${l.id}`, { name: l.name, members })); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_saved', 'Not saved'), true); } finally { setBusy(false); } };
  const add = async () => { const id = slug(name); if (!id) return; try { setD(await call('PUT', `/me/broadcast-lists/${id}`, { name: name.trim(), members: [] })); setName(''); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_saved', 'Not saved'), true); } };
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.BizBroadcasts.title', 'Broadcast lists')} sub={d ? `${d.optedIn} ${d.optedIn === 1 ? $t('app.chat.BizBroadcasts.said_yes_one', 'customer said yes') : $t('app.chat.BizBroadcasts.said_yes', 'customers said yes')}` : undefined} />
    {!d ? no ? <Again text={no} onPress={load} /> : <Text style={ct.small}>{$t('app.chat.BizChatTools.loading', 'Loading…')}</Text> : <>
      <Text style={[ct.small, { marginBottom: 10 }]}>{$t('app.chat.BizBroadcasts.rule', 'Each person gets it in their own chat with you. Only people who said yes; up to 2 broadcasts a day.')}</Text>
      <CInput label={$t('app.chat.BizBroadcasts.message', 'Message')} value={text} maxLength={1000} multiline onChangeText={setText} />
      {d.lists.map(l => <CCard key={l.id} style={{ marginBottom: 8 }}><Text style={ct.h3}>{l.name}</Text><Text style={ct.small}>{l.members.length} {l.members.length === 1 ? $t('app.chat.BizBroadcasts.person', 'person') : $t('app.chat.BizBroadcasts.people', 'people')}</Text>
        <CBtn small title={$t('app.chat.BizBroadcasts.send', 'Send')} disabled={busy || !text.trim() || !l.members.length} onPress={() => send(l)} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
        <CBtn small kind="ghost" title={edit === l.id ? $t('app.chat.BizBroadcasts.close', 'Done') : $t('app.chat.BizBroadcasts.who', 'Who is on it')} onPress={() => setEdit(edit === l.id ? null : l.id)} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
        {edit !== l.id ? null : d.people.length ? d.people.map(p => <CToggleRow key={p.id} label={p.name} value={l.members.includes(p.id)} onChange={v => put(l, v ? [...l.members, p.id] : l.members.filter(x => x !== p.id))} />)
          : <Text style={[ct.small, { marginTop: 8 }]}>{$t('app.chat.BizBroadcasts.nobody', 'Nobody has said yes yet. Once you have a list, your customers see “Get their news” in their chat with you.')}</Text>}</CCard>)}
      <CInput label={$t('app.chat.BizBroadcasts.new_list', 'New list name')} value={name} maxLength={40} onChangeText={setName} />
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.add', 'Add')} disabled={!slug(name)} onPress={add} /></>}
  </CScreen>{toast}</View>;
}

type Item = { id: string; title: string; desc: string; price: number; picture: string | null; inStock: boolean };
type Cart = { items: { productId: string; title: string; qty: number; price: number; inStock: boolean }[]; total: number; note: string };
const rupees = (p: number) => rupeesOf(p) ?? $t('app.chat.BizShop.ask_price', 'Ask for the price');
/** R163 a shop's catalogue: add to the cart, then the order goes to the shop as a chat message. Nothing is paid here. */
export function BizShop({ route, navigation }: any) {
  const biz: string = route?.params?.id ?? ''; const { toast, show } = useCToast();
  const [items, setItems] = useState<Item[] | null>(null); const [cart, setCart] = useState<Cart | null>(null); const [no, setNo] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<{ id: string; text: string } | null>(null);
  const base = `/businesses/${encodeURIComponent(biz)}`;
  const load = () => { setNo(null); call<Item[]>('GET', `${base}/catalogue`).then(setItems).catch(e => setNo(e?.message ?? $t('app.chat.screens.BizChatTools.not_available', 'Not available'))); call<Cart>('GET', `${base}/cart`).then(setCart).catch(() => {}); }; useEffect(load, [biz]);
  const qty = (id: string) => cart?.items.find(x => x.productId === id)?.qty ?? 0;
  // The whole cart is sent each time, so one that was not read yet is read first: nothing that lies in it is lost.
  const add = async (id: string, by: 1 | -1) => { try { const have = cart ?? await call<Cart>('GET', `${base}/cart`); const now = have.items.filter(x => x.productId !== id).map(x => ({ productId: x.productId, qty: x.qty })), n = (have.items.find(x => x.productId === id)?.qty ?? 0) + by;
      setCart(await call<Cart>('PUT', `${base}/cart`, { items: n > 0 ? [...now, { productId: id, qty: n }] : now })); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_changed', 'Not changed'), true); } };
  const order = async () => { if (busy) return; setBusy(true); try { const r = await call<{ convId: string }>('POST', `${base}/cart/order`); show($t('app.chat.BizShop.sent', 'Order sent to the shop')); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_sent', 'Not sent'), true); } finally { setBusy(false); } };
  const question = async () => { if (busy || !ask?.text.trim()) return; setBusy(true); try { const r = await call<{ convId: string }>('POST', `${base}/enquiry`, { productId: ask.id, text: ask.text.trim() }); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.BizChatTools.not_sent', 'Not sent'), true); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><CScreen><CHeader title={$t('app.chat.BizShop.title', 'Shop')} />
    {!items ? no ? <Again text={no} onPress={load} /> : <Text style={ct.small}>{$t('app.chat.BizChatTools.loading', 'Loading…')}</Text> : items.map(x => <CCard key={x.id} style={{ marginBottom: 8 }}>
      {x.picture ? <Image source={{ uri: mediaUri(x.picture) ?? x.picture }} style={{ width: '100%', height: 160, borderRadius: 14, marginBottom: 8 }} accessible={false} /> : null}
      <Text style={ct.h3}>{x.title}</Text>{x.desc ? <Text style={ct.small}>{x.desc}</Text> : null}<Text style={ct.small}>{rupees(x.price)}{x.inStock ? '' : ` · ${$t('app.chat.BizShop.sold_out', 'Sold out')}`}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, alignItems: 'center' }}>{x.price ? <><CBtn small kind="ghost" title="−" disabled={!qty(x.id)} onPress={() => add(x.id, -1)} />
        <Text style={ct.h3} accessibilityLabel={`${qty(x.id)} ${$t('app.chat.BizShop.in_cart', 'in cart')}`}>{qty(x.id)}</Text><CBtn small kind="ghost" title="+" disabled={!x.inStock} onPress={() => add(x.id, 1)} /></> : null}
        <CBtn small kind="ghost" title={$t('app.chat.BizShop.ask', 'Ask a question')} onPress={() => setAsk(ask?.id === x.id ? null : { id: x.id, text: '' })} /></View>
      {ask?.id === x.id ? <><CInput label={$t('app.chat.BizShop.your_question', 'Your question')} value={ask.text} maxLength={500} multiline onChangeText={text => setAsk({ id: x.id, text })} /><CBtn small title={$t('app.chat.BizShop.send_question', 'Send in chat')} disabled={busy || !ask.text.trim()} onPress={question} /></> : null}</CCard>)}
    {cart && cart.items.length ? <CCard style={{ marginTop: 6 }}><Text style={ct.h3}>{$t('app.chat.BizShop.total', 'Total')} {rupees(cart.total)}</Text><Text style={ct.small}>{cart.note}</Text>
      <CBtn title={$t('app.chat.BizShop.send_order', 'Send order in chat')} disabled={busy} onPress={order} style={{ marginTop: 8 }} /></CCard> : null}
  </CScreen>{toast}</View>;
}
