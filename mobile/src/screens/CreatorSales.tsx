// Earn → Shop links, sessions and shared sales; the same things on the creator's profile and inside a Loop. OFF: features.creatorSales.
import { PrintBand } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import { AffiliateEntry } from './AffiliateLinks';
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Row, Screen, Section, Segmented, useToast } from '../components/UI';
import { RefundRule } from '../components/RefundRule';
import { FeeLine } from '../components/FeeLine';
import { call, useSession } from '../lib/api';
import { linkReady, pct, shareReady, slotReady, slotWhen, whenText, type Part, type ShopLink, type Slot, type Split } from '../lib/creatorMoney';
import { day, paiseOf, rupees } from '../lib/earnTools';
import { confirm } from '../lib/dialog';
import { openLinkSafely } from '../lib/linkSafety';
import { useGet } from './CreatorBooks';
import { checkout, useMoney } from './Money2';

type Show = (m: string, k?: 'ok' | 'err') => void;
type Tab = 'links' | 'sessions' | 'shares';
const useSales = () => useMoney('creatorSales', null);
/** One save at a time, its error said; true when it went through. */
function useSend(show: Show) {
  const [busy, setBusy] = useState(false);
  const send = async (method: string, path: string, body: any, done: string): Promise<any> => {
    if (busy) return null; setBusy(true);
    try { const r = await call<any>(method, path, body); show(done); return r ?? true; } catch (e: any) { show(e.message, 'err'); return null; } finally { setBusy(false); }
  };
  return { busy, send };
}
export function CreatorSales(p: any) { const me = useSession(s => s.activeId); return me ? <Sales key={me} me={me} {...p} /> : null; }
function Sales({ me, navigation, route }: any) {
  const [tab, setTab] = useState<Tab>(route?.params?.tab ?? 'links'); const { toast, show } = useToast();
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.CreatorSales.title", "Shop links and sessions")} sub={$t("app.screens.CreatorSales.sub", "What people can find on your profile")} />
      <Segmented<Tab> value={tab} onChange={setTab} options={[{ key: 'links', label: $t("app.screens.CreatorSales.links", "Links") }, { key: 'sessions', label: $t("app.screens.CreatorSales.sessions", "Sessions") }, { key: 'shares', label: $t("app.screens.CreatorSales.shares", "Shared sales") }]} />
      {tab === 'links' ? <Links me={me} show={show} /> : tab === 'sessions' ? <Sessions me={me} show={show} navigation={navigation} /> : <Shares me={me} navigation={navigation} />}
    </Screen>{toast}</View>
  );
}

function Links({ me, show }: { me: string; show: Show }) {
  const { a, load, wait } = useGet<ShopLink[]>(`/creators/${me}/merch`); const { busy, send } = useSend(show); const [title, setTitle] = useState(''); const [url, setUrl] = useState('');
  if (wait) return wait;
  const put = async (xs: { title: string; url: string }[], done: string) => { if (await send('PUT', '/me/merch-links', xs.map(({ title, url }) => ({ title, url })), done)) { load(); return true; } return false; };
  const add = async () => {
    const r = linkReady(title, url); if (!r.ok) return show(r.say, 'err');
    if (a!.some(x => x.url === r.body.url)) return show($t("app.screens.CreatorSales.already", "That link is already there"), 'err');
    if (await put([...a!, r.body], $t("app.screens.CreatorSales.link_added", "Link added"))) { setTitle(''); setUrl(''); }
  };
  return <>
    <Section title={$t("app.screens.CreatorSales.my_links", "My links")}>
      {a!.length ? a!.map(x => <Card key={x.i} style={{ marginBottom: 8 }}><Text style={T.h3}>{x.title}</Text><Text style={T.small} numberOfLines={2}>{x.url}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: 8 }}><Text style={[T.small, { flex: 1 }]}>{$t("app.screens.CreatorSales.opened", "Opened")}: {x.clicks ?? 0}</Text><Btn small kind="ghost" title={$t("app.screens.CreatorSales.remove", "Remove")} disabled={busy} onPress={() => put(a!.filter(y => y !== x), $t("app.screens.CreatorSales.removed", "Removed"))} /></View></Card>)
        : <Text style={T.small}>{$t("app.screens.CreatorSales.no_links", "No links yet. Add your own shop, book or class.")}</Text>}
    </Section>
    {a!.length < 10 ? <Section title={$t("app.screens.CreatorSales.add_a_link", "Add a link")}>
      <Field label={$t("app.screens.CreatorSales.name", "Name")} value={title} onChangeText={setTitle} maxLength={60} /><Field label={$t("app.screens.CreatorSales.address", "Address")} value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={300} placeholder={$t("app.screens.CreatorSales.https", "https://")} />
      <Btn title={$t("app.screens.CreatorSales.add_link", "Add link")} disabled={busy} onPress={add} />
      <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.CreatorSales.links_note", "What is sold there is between you and the buyer. LoopVib takes no payment for it.")}</Text>
    </Section> : <Text style={T.small}>{$t("app.screens.CreatorSales.ten_links", "You can have 10 links.")}</Text>}
  </>;
}

function Sessions({ me, show, navigation }: { me: string; show: Show; navigation: any }) {
  const { a, load, wait } = useGet<Slot[]>(`/creators/${me}/coaching`); const { busy, send } = useSend(show); const [edit, setEdit] = useState<Slot | null>(null);
  const [f, setF] = useState({ title: '', when: '', minutes: '30', price: '' }); const set = (k: keyof typeof f) => (v: string) => setF(x => ({ ...x, [k]: v }));
  if (wait) return wait;
  const paid = edit?.state === 'booked'; const stop = () => { setEdit(null); setF({ title: '', when: '', minutes: '30', price: '' }); };
  const save = async () => {
    const r = slotReady(f.title, f.when, f.minutes, f.price); if (!r.ok) return show(r.say, 'err'); const { startAt, minutes } = r.body;
    const done = !edit ? $t("app.screens.CreatorSales.time_added", "Time added") : paid ? $t("app.screens.CreatorSales.moved_and_told", "Changed. Who booked it was told.") : $t("app.screens.CreatorSales.changed", "Changed");
    if (await send(edit ? 'PATCH' : 'POST', `/me/coaching/slots${edit ? `/${edit.id}` : ''}`, paid ? { startAt, minutes } : r.body, done)) { edit ? stop() : setF(x => ({ ...x, when: '' })); load(); }
  };
  const take = (x: Slot) => { setEdit(x); setF({ title: x.title, when: whenText(x.startAt), minutes: String(x.minutes), price: String(x.price / 100) }); };
  const cancel = async (x: Slot) => {
    if (!await confirm({ title: $t("app.screens.CreatorSales.cancel_session", "Cancel this session?"), message: $t("app.screens.CreatorSales.cancel_session_note", "Who booked it is told, and their money is asked back for them."), ok: $t("app.screens.CreatorSales.cancel_it", "Cancel session"), cancel: $t("app.screens.CreatorSales.keep_it", "Keep it"), destructive: true })) return;
    await send('DELETE', `/me/coaching/slots/${x.id}`, undefined, $t("app.screens.CreatorSales.cancelled_told", "Cancelled. They were told.")); load();
  };
  return <>
    <Section title={$t("app.screens.CreatorSales.my_times", "My times")}>
      {a!.length ? [...a!].sort((x, y) => x.startAt - y.startAt).map(x => <Card key={x.id} style={{ marginBottom: 8 }}>
        <PrintBand who={x.title} /><Text style={T.h3}>{x.title}</Text><Text style={T.small}>{slotWhen(x)} · {rupees(x.price)}</Text>
        {x.state === 'booked' ? <Row icon="user" title={sayWith($t('app.screens.CreatorSales.booked_by', "Booked by {x}"), x.bookedName ?? $t("app.screens.CreatorSales.someone_who_left", "someone who has left"))} sub={$t("app.screens.CreatorSales.paid_write_to_them", "Paid. Write to them to agree how you meet.")} onPress={x.bookedName ? () => navigation.navigate('CreatorProfile', { id: x.bookedBy }) : undefined} /> : null}
        {x.state === 'held' ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.CreatorSales.somebody_is_paying", "Somebody is paying for this time now.")}</Text>
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="ghost" title={$t("app.screens.CreatorSales.change", "Change")} disabled={busy} onPress={() => take(x)} />
            {x.state === 'booked' ? <Btn small kind="ghost" title={$t("app.screens.CreatorSales.cancel_it", "Cancel session")} disabled={busy} onPress={() => cancel(x)} />
              : <Btn small kind="ghost" title={$t("app.screens.CreatorSales.remove", "Remove")} disabled={busy} onPress={async () => { await send('DELETE', `/me/coaching/slots/${x.id}`, undefined, $t("app.screens.CreatorSales.removed", "Removed")); load(); }} />}</View>}
      </Card>) : <Text style={T.small}>{$t("app.screens.CreatorSales.no_times", "No times yet. Add one and it shows on your profile.")}</Text>}
    </Section>
    <Section title={edit ? $t("app.screens.CreatorSales.change_this_time", "Change this time") : $t("app.screens.CreatorSales.add_a_time", "Add a time")}>
      {paid ? null : <Field label={$t("app.screens.CreatorSales.what_the_session_is", "What the session is")} value={f.title} onChangeText={set('title')} maxLength={60} />}
      <Field label={$t("app.screens.CreatorSales.day_and_time", "Day and time")} value={f.when} onChangeText={set('when')} placeholder="25-12-2026 18:00" maxLength={16} />
      <Field label={$t("app.screens.CreatorSales.minutes", "Minutes")} value={f.minutes} onChangeText={set('minutes')} keyboardType="number-pad" maxLength={3} />
      {paid ? null : <Field label={$t("app.screens.CreatorSales.price_in_rupees", "Price in rupees")} value={f.price} onChangeText={set('price')} keyboardType="decimal-pad" maxLength={12} />}
      <Btn title={edit ? $t("app.screens.CreatorSales.save", "Save") : $t("app.screens.CreatorSales.add_time", "Add time")} disabled={busy} onPress={save} />
      {edit ? <Btn kind="ghost" title={$t("app.screens.CreatorSales.dont_change", "Don’t change")} style={{ marginTop: 8 }} onPress={stop} /> : null}
    </Section>
  </>;
}

function Shares({ me, navigation }: { me: string; navigation: any }) {
  const { a, wait } = useGet<{ id: string; title: string; creatorId: string }[]>(`/store?creator=${encodeURIComponent(me)}`);
  if (wait) return wait;
  const mine = a!.filter(p => p.creatorId === me);
  return <Section title={$t("app.screens.CreatorSales.share_what_you_earn", "Share what you earn from an item")}>
    {mine.length ? <Card>{mine.map(p => <Row key={p.id} icon="users" title={p.title} onPress={() => navigation.navigate('SaleSplit', { id: p.id })} />)}</Card> : <Text style={T.small}>{$t("app.screens.CreatorSales.no_items", "You have nothing in the Kiosk yet.")}</Text>}
    <AffiliateEntry navigation={navigation} />
  </Section>;
}

/** One Kiosk item: its maker sets the shares, whoever was asked says yes or no to the share they see. A no works with the switch off too. */
export function SaleSplit(p: any) { const me = useSession(s => s.activeId); return me ? <SplitOf key={me + p.route?.params?.id} me={me} {...p} /> : null; }
function SplitOf({ me, route, navigation }: any) {
  const id = encodeURIComponent(route?.params?.id ?? ''); const on = useSales(); const { a, load, wait } = useGet<Split>(`/store/products/${id}/split`); const { toast, show } = useToast(); const { busy, send } = useSend(show);
  const [who, setWho] = useState(''); const [share, setShare] = useState('');
  const body = () => {
    if (wait) return wait;
    const s = a!;
    if (s.creator !== me) {
      const x = s.parts.find(y => y.userId === me)!;
      const answer = async (yes: boolean) => { if (await send('POST', `/store/products/${id}/split/${yes ? 'accept' : 'decline'}`, yes ? { bps: x.bps } : undefined, yes ? $t("app.screens.CreatorSales.accepted", "Accepted") : $t("app.screens.CreatorSales.declined", "Declined"))) { yes ? load() : navigation.goBack(); } else load(); };
      return <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{pct(x.bps)} {sayWith($t('app.screens.CreatorSales.of_the_sales_of', "of what is earned from {x}"), s.title)}</Text>
        <Text style={[T.body, { marginTop: 6 }]}>{sayWith($t('app.screens.CreatorSales.offered_by', "Offered by {x}"), s.creatorName ?? '')}. {$t("app.screens.CreatorSales.after_fee", "It is counted after LoopVib’s fee, for new sales only.")}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 12, flexWrap: 'wrap' }}>
          {x.accepted ? <Text style={[T.body, { alignSelf: 'center' }]}>{$t("app.screens.CreatorSales.you_accepted", "You accepted this.")}</Text> : on ? <Btn small title={$t("app.screens.CreatorSales.accept", "Accept")} disabled={busy} onPress={() => answer(true)} /> : null}
          <Btn small kind="ghost" title={x.accepted ? $t("app.screens.CreatorSales.stop_sharing", "Stop my share") : $t("app.screens.CreatorSales.decline", "Decline")} disabled={busy} onPress={() => answer(false)} />
        </View></Card>;
    }
    const put = async (parts: Part[], done: string) => { if (await send('PUT', `/me/store/products/${id}/split`, parts.map(({ userId, bps }) => ({ userId, bps })), done)) { load(); return true; } return false; };
    const add = async () => {
      const r = shareReady(share, s.parts); if (!r.ok) return show(r.say, 'err');
      let u: any; try { u = await call<any>('GET', `/users/lookup?handle=${encodeURIComponent(who.trim().replace(/^@/, ''))}`); } catch (e: any) { return show(e.message, 'err'); }
      if (u.id === me) return show($t("app.screens.CreatorSales.that_is_you", "That is you"), 'err');
      if (s.parts.some(x => x.userId === u.id)) return show($t("app.screens.CreatorSales.already_there", "They are already there. Remove them first to change their share."), 'err');
      if (await put([...s.parts, { userId: u.id, bps: r.body, accepted: false }], $t("app.screens.CreatorSales.asked", "Asked. It starts when they accept."))) { setWho(''); setShare(''); }
    };
    return <>
      <Text style={[T.body, { marginTop: S.md }]}>{$t("app.screens.CreatorSales.you_keep", "You keep")} {pct(s.creatorKeepsBps)} {$t("app.screens.CreatorSales.of_what_is_earned", "of what is earned after LoopVib’s fee.")}</Text>
      <Section title={$t("app.screens.CreatorSales.shared_with", "Shared with")}>
        {s.parts.length ? <Card>{s.parts.map(x => <Row key={x.userId} icon="user" title={`@${(x.handle ?? '').replace(/^@/, '')} · ${pct(x.bps)}`} sub={x.accepted ? $t("app.screens.CreatorSales.has_accepted", "Accepted") : $t("app.screens.CreatorSales.waiting", "Waiting for their answer")}
          right={on ? <Btn small kind="ghost" title={$t("app.screens.CreatorSales.remove", "Remove")} disabled={busy} onPress={() => put(s.parts.filter(y => y !== x), $t("app.screens.CreatorSales.removed", "Removed"))} /> : undefined} />)}</Card> : <Text style={T.small}>{$t("app.screens.CreatorSales.with_nobody", "Nobody. All of it is yours.")}</Text>}
      </Section>
      {on && s.parts.length < 5 ? <Section title={$t("app.screens.CreatorSales.share_with_somebody", "Share with somebody")}>
        <Field label={$t("app.screens.CreatorSales.their_id", "Their @ID")} value={who} onChangeText={setWho} autoCapitalize="none" maxLength={31} /><Field label={$t("app.screens.CreatorSales.share_in_percent", "Share in percent")} value={share} onChangeText={setShare} keyboardType="decimal-pad" maxLength={6} />
        <Btn title={$t("app.screens.CreatorSales.ask_them", "Ask them")} disabled={busy || !who.trim()} onPress={add} />
      </Section> : null}
    </>;
  };
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorSales.shared_sale", "Shared sale")} sub={a?.title} />{body()}</Screen>{toast}</View>;
}

/** A supporter was invited to a Loop (the notice leads here): yes or no. */
export function SupporterInvite({ route, navigation }: any) {
  const id = encodeURIComponent(route?.params?.id ?? ''); const { a, wait } = useGet<{ title: string; by: string; expiresAt: number; full: boolean }>(`/loops/${id}/supporter-invite`); const { toast, show } = useToast(); const { busy, send } = useSend(show);
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorSales.loop_invite", "Loop invite")} />
    {wait ?? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{a!.title}</Text>
      <Text style={[T.body, { marginTop: 6 }]}>{a!.by} {$t("app.screens.CreatorSales.invites_you", "invites you to a Loop for supporters. You see drafts early and say how they land.")}</Text>
      <Text style={[T.small, { marginTop: 6 }]}>{a!.full ? $t("app.screens.CreatorSales.full", "This Loop is full right now.") : sayWith($t('app.screens.CreatorSales.open_until', "Open until {x}"), day(a!.expiresAt))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>
        <Btn small title={$t("app.screens.CreatorSales.join", "Join")} disabled={busy || a!.full} onPress={async () => { if (await send('POST', `/loops/${id}/accept-supporter-invite`, undefined, $t("app.screens.CreatorSales.joined", "You are in"))) navigation.replace('FanReact', { id: route.params.id }); }} />
        <Btn small kind="ghost" title={$t("app.screens.CreatorSales.no_thanks", "No, thanks")} disabled={busy} onPress={async () => { if (await send('DELETE', `/loops/${id}/supporter-invite`, undefined, $t("app.screens.CreatorSales.declined", "Declined"))) navigation.goBack(); }} />
      </View></Card>}
  </Screen>{toast}</View>;
}

/** On my own Loop: ask the people who paid me most. Nobody is added without a yes. */
export function InviteSupporters({ loopId, show }: { loopId: string; show: Show }) {
  const on = useSales(); const { busy, send } = useSend(show); const [n, setN] = useState('5');
  if (!on) return null;
  const go = async () => {
    const top = Number(n); if (!/^\d{1,2}$/.test(n.trim()) || top < 1 || top > 50) return show($t("app.screens.CreatorSales.one_to_fifty", "Type a number from 1 to 50"), 'err');
    const r = await send('POST', `/me/loops/${encodeURIComponent(loopId)}/invite-top-supporters`, { top }, $t("app.screens.CreatorSales.done", "Done"));
    if (r) show(r.invited ? `${$t("app.screens.CreatorSales.invited", "Invited")}: ${r.invited}` : $t("app.screens.CreatorSales.nobody_new", "Nobody new to invite"));
  };
  return <Section title={$t("app.screens.CreatorSales.invite_supporters", "Invite your top supporters")}><Card>
    <Field label={$t("app.screens.CreatorSales.how_many", "How many people")} value={n} onChangeText={setN} keyboardType="number-pad" maxLength={2} />
    <Btn small title={$t("app.screens.CreatorSales.send_invites", "Send invites")} disabled={busy} onPress={go} style={{ alignSelf: 'flex-start' }} />
    <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.CreatorSales.invite_note", "They join only if they say yes. An invite lasts 7 days.")}</Text></Card></Section>;
}

/** Inside somebody's Loop: support its creator. The refund rule stands before the payment. */
export function LoopSupport({ loopId, creatorId, show }: { loopId: string; creatorId?: string; show: Show }) {
  const on = useSales(); const tips = useMoney('tips', 'tip'); const [open, setOpen] = useState(false); const [amount, setAmount] = useState(''); const [busy, setBusy] = useState(false);
  if (!on || !tips || !creatorId) return null;
  if (!open) return <Btn small kind="ghost" icon="gift" title={$t("app.screens.CreatorSales.support_creator", "Support the creator")} style={{ marginBottom: 14 }} onPress={() => setOpen(true)} />;
  const p = paiseOf(amount); const ok = p !== null && p >= 100 && p <= 10_000_000;
  const pay = async () => { if (busy || !ok) return; setBusy(true); try { await checkout(`/loops/${encodeURIComponent(loopId)}/support`, { amount: p }, show); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: 14 }}>
    <Field label={$t("app.screens.CreatorSales.rupees", "Rupees")} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" maxLength={10} /><RefundRule creatorId={creatorId} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={ok ? `${$t("app.screens.CreatorSales.pay", "Pay")} ${rupees(p!)}` : $t("app.screens.CreatorSales.pay", "Pay")} disabled={!ok || busy} onPress={pay} /><Btn small kind="ghost" title={$t("app.screens.CreatorSales.back", "Back")} disabled={busy} onPress={() => setOpen(false)} /></View>
  </Card>;
}

/** On a creator's profile: shop links, sessions to book, and who is thanked. Nothing when there is nothing. */
export function CreatorShelf(p: { creatorId: string; show: Show; navigation: any }) { return useSales() ? <Shelf key={p.creatorId} {...p} /> : null; }
function Shelf({ creatorId, show, navigation }: { creatorId: string; show: Show; navigation: any }) {
  const base = `/creators/${encodeURIComponent(creatorId)}`; const me = useSession(s => s.activeId); const tips = useMoney('tips', 'coaching'); const { busy, send } = useSend(show); const [pick, setPick] = useState<string | null>(null); const [paying, setPaying] = useState(false); const [name, setName] = useState('');
  const links = useGet<ShopLink[]>(`${base}/merch`).a ?? []; const slots = useGet<Slot[]>(`${base}/coaching`); const thanks = useGet<{ names: string[]; mine: string | null; canBeNamed: boolean }>(`${base}/credits`);
  const own = me === creatorId; const times = [...(slots.a ?? [])].filter(x => x.mine || own || (tips && x.state === 'open')).sort((x, y) => x.startAt - y.startAt); const c = thanks.a;
  const open = (l: ShopLink) => { call('POST', `${base}/merch/${l.i}/click`).catch(() => {}); openLinkSafely(l.url); };
  const book = async (x: Slot) => { if (paying) return; setPaying(true); try { await checkout(`${base}/coaching/${x.id}/book`, {}, show); setPick(null); slots.load(); } finally { setPaying(false); } };
  const credit = async (yes: boolean) => { if (await send('PUT', `${base}/credits/me`, yes ? { name: name.trim() } : { show: false }, yes ? $t("app.screens.CreatorSales.named", "Your name is shown") : $t("app.screens.CreatorSales.not_named", "Your name is taken away"))) thanks.load(); };
  return <>
    {links.length ? <Section title={$t("app.screens.CreatorSales.shop", "Shop")}><Card>{links.map(l => <Row key={l.i} icon="link" title={l.title} sub={l.url.replace(/^https:\/\//, '').split('/')[0]} onPress={() => open(l)} />)}</Card></Section> : null}
    {times.length ? <Section title={$t("app.screens.CreatorSales.book_a_session", "Book a session")}>{times.map(x => <Card key={x.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{x.title}</Text><Text style={T.small}>{slotWhen(x)}</Text>
      {x.state === 'booked' ? <><Text style={[T.body, { marginTop: 8, color: C.money }]}>{$t("app.screens.CreatorSales.you_booked", "You booked this. Write to them to agree how you meet.")}</Text><Btn small kind="ghost" title={$t("app.screens.CreatorSales.my_sessions", "My sessions")} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={() => navigation.navigate('Coaching')} /></>
        : own || !tips ? <Text style={[T.small, { marginTop: 8 }]}>{rupees(x.price)}</Text>
        : pick === x.id ? <><FeeLine kind="coaching" amount={x.price} creatorId={creatorId} /><RefundRule creatorId={creatorId} /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={`${$t("app.screens.CreatorSales.pay", "Pay")} ${rupees(x.price)}`} disabled={paying} onPress={() => book(x)} /><Btn small kind="ghost" title={$t("app.screens.CreatorSales.back", "Back")} disabled={paying} onPress={() => setPick(null)} /></View></>
        : x.state === 'held' ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.CreatorSales.finish_paying", "Held for you until the payment is finished. Open it again under Payments.")}</Text>
        : <Btn small kind="ghost" title={sayWith($t('app.screens.CreatorSales.book_for', "Book for {x}"), rupees(x.price))} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={() => setPick(x.id)} />}</Card>)}</Section> : null}
    {c && (c.names.length || c.canBeNamed) ? <Section title={$t("app.screens.CreatorSales.thanks_to", "Thanks to")}><Card>
      {c.names.length ? <Text style={T.body}>{c.names.join(', ')}</Text> : null}
      {c.mine ? <Btn small kind="ghost" title={$t("app.screens.CreatorSales.take_my_name_away", "Take my name away")} disabled={busy} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={() => credit(false)} />
        : c.canBeNamed ? <View style={{ marginTop: 8 }}><Field label={$t("app.screens.CreatorSales.name_to_show", "You support them. Name to show here")} value={name} onChangeText={setName} maxLength={40} /><Btn small kind="ghost" title={$t("app.screens.CreatorSales.show_my_name", "Show my name")} disabled={busy || !name.trim()} style={{ alignSelf: 'flex-start' }} onPress={() => credit(true)} /></View> : null}
    </Card></Section> : null}
  </>;
}
