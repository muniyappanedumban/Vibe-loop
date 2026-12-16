// One Tap requests (server: backend/app/onetap_requests.py; features.oneTapFlights / Hotels / Grocery / Gifts / Parcel / Deals, all OFF).
// OneTapAsk: a person picks a kind, finds real LoopVib shops of a town, sends a request, sees the answer, cancels. It stands at the top of the One Tap page.
// OneTapShop: the business chooses what it takes and answers. A request only: no screen here says that something is booked or paid.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import nacl from 'tweetnacl';
import '../lib/installRandom';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { Btn, Chip, Choices, Field, Header, LoadState, Row, Screen } from '../components/UI';
import { BirthDateCard } from '../components/BirthDateCard';
import { useToast } from '../components/UI';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { paiseOf } from '../lib/chatToolRules';
import { usePulled } from '../lib/usePulled';
import { Ev } from '../lib/motionEvent';
import { MomentArt } from '../components/MomentArt';
import { maskBirth } from '../lib/birthDate';
import { showIsoDate } from '../lib/whenField';
import { addAsks, bodyOf, FIELDS, keyFor, kindsOf, SIZES, type Ask, type Field as F, type Kind, type Why } from '../lib/onetapAsk';

const failed = (e: any): string => e?.message ?? $t("app.screens.OneTapAsk.failed", "That didn’t work. Please try again.");
const kindName = (k: string): string => ({
  flights: $t("app.screens.OneTapAsk.k_flights", "Flights"), hotels: $t("app.screens.OneTapAsk.k_hotels", "Hotels"), grocery: $t("app.screens.OneTapAsk.k_grocery", "Grocery"),
  gifts: $t("app.screens.OneTapAsk.k_gifts", "Gifts"), parcel: $t("app.screens.OneTapAsk.k_parcel", "Parcel"), deals: $t("app.screens.OneTapAsk.k_deals", "Deals") } as Record<string, string>)[k] ?? k;
const sizeName = (s: string): string => ({ small: $t("app.screens.OneTapAsk.small", "Small"), medium: $t("app.screens.OneTapAsk.medium", "Medium"), large: $t("app.screens.OneTapAsk.large", "Large") } as Record<string, string>)[s] ?? s;
const stateName = (s: string): string => ({
  new: $t("app.screens.OneTapAsk.s_new", "Sent"), seen: $t("app.screens.OneTapAsk.s_seen", "Seen by the shop"), accepted: $t("app.screens.OneTapAsk.s_accepted", "The shop said yes"),
  declined: $t("app.screens.OneTapAsk.s_declined", "The shop said no"), done: $t("app.screens.OneTapAsk.s_done", "Done"), cancelled: $t("app.screens.OneTapAsk.s_cancelled", "Cancelled") } as Record<string, string>)[s] ?? s;
const fieldName = (kind: Kind, n: string): string => ({
  from: kind === 'hotels' ? $t("app.screens.OneTapAsk.f_first", "First day (DD-MM-YYYY)") : kind === 'parcel' ? $t("app.screens.OneTapAsk.f_from_area", "From which area") : $t("app.screens.OneTapAsk.f_from", "From which town"),
  to: kind === 'hotels' ? $t("app.screens.OneTapAsk.f_last", "Last day (DD-MM-YYYY)") : kind === 'parcel' ? $t("app.screens.OneTapAsk.f_to_area", "To which area") : $t("app.screens.OneTapAsk.f_to", "To which town"),
  date: $t("app.screens.OneTapAsk.f_date", "Day (DD-MM-YYYY)"), people: $t("app.screens.OneTapAsk.f_people", "How many people"), town: $t("app.screens.OneTapAsk.f_town", "Stay in which town"),
  items: $t("app.screens.OneTapAsk.f_items", "Your list, one thing on each line"), occasion: $t("app.screens.OneTapAsk.f_occasion", "What it is for, like a birthday"), what: $t("app.screens.OneTapAsk.f_what", "What you are looking for"),
  by: $t("app.screens.OneTapAsk.f_by", "By which day (DD-MM-YYYY)"), size: $t("app.screens.OneTapAsk.f_size", "Size"), question: $t("app.screens.OneTapAsk.f_question", "Your question") } as Record<string, string>)[n] ?? n;
const whyText = (w: Why): string => ({
  empty: $t("app.screens.OneTapAsk.w_empty", "fill this in"), date: $t("app.screens.OneTapAsk.w_date", "a day from today up to a year ahead"), order: $t("app.screens.OneTapAsk.w_order", "it comes after the first day"),
  people: $t("app.screens.OneTapAsk.w_people", "1 to 20"), same: $t("app.screens.OneTapAsk.w_same", "it can’t be the same place") } as Record<Why, string>)[w];
const say = (t: string, v: Record<string, string>) => Object.entries(v).reduce((s, [k, x]) => s.replace(`{${k}}`, () => x), t);

/** What was asked, in the order of the form. */
function Asked({ a }: { a: Ask }) {
  return <View style={{ marginTop: S.xs }}>
    {a.kind === 'deals' && a.fields.offerText ? <Text style={T.small}>{say($t("app.screens.OneTapAsk.offer_line", "Offer: {text}"), { text: a.fields.offerText })}</Text> : null}
    {FIELDS[a.kind].map(f => { const v = a.fields[f.name]; if (v === undefined) return null;
      const shown = f.type === 'date' ? showIsoDate(String(v)) : f.type === 'size' ? sizeName(String(v)) : String(v);
      return <Text key={f.name} style={T.small}>{f.lines ? shown : `${fieldName(a.kind, f.name).replace(' (DD-MM-YYYY)', '')}: ${shown}`}</Text>; })}
  </View>;
}
function Answer({ a }: { a: Ask }) {
  return <>
    {a.words ? <Text style={[T.body, { marginTop: S.sm }]}>{say($t("app.screens.OneTapAsk.answer_line", "Their answer: {text}"), { text: a.words })}</Text> : null}
    {a.price !== null ? <Text style={[T.body, { marginTop: S.xs }]}>{say($t("app.screens.OneTapAsk.price_line", "Price the shop wrote: {price}"), { price: inr(a.price) })}</Text> : null}
  </>;
}
const Top = ({ a }: { a: Ask }) => <>
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: S.sm }}><Text style={[T.h3, { flexShrink: 1 }]}>{a.with ?? $t("app.screens.OneTapAsk.left", "No longer on LoopVib")}</Text><Text style={T.body}>{stateName(a.state)}</Text></View>
  <Text style={T.small}>{`${kindName(a.kind)} · ${dateTime(a.at)}`}</Text></>;

/** A list of requests with its pages; one thing at a time, and an answer that comes back after a newer load is dropped. */
function useAsks(side: 'mine' | 'shop', on: boolean) {
  const [items, setItems] = useState<Ask[] | null>(null); const [next, setNext] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const turn = useRef(0); const working = useRef(false); const navigation = useNavigation<any>(); const { toast, show } = useToast();
  const load = useCallback(async () => { if (!on) return; const t = ++turn.current; setErr(null);
    try { const r = await call<{ items: Ask[]; next: number | null }>('GET', `/onetap/requests?side=${side}`); if (t === turn.current) { setItems(r.items); setNext(r.next); } } catch (e) { if (t === turn.current) setErr(failed(e)); } }, [side, on]);
  const run = async (f: () => Promise<void>) => { if (working.current) return; working.current = true; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { working.current = false; setBusy(false); } };
  const older = () => run(async () => { const t = turn.current; const r = await call<{ items: Ask[]; next: number | null }>('GET', `/onetap/requests?side=${side}&before=${next}`); if (t === turn.current) { setItems(x => addAsks(x ?? [], r.items)); setNext(r.next); } });
  const put = (a: Ask) => setItems(x => (x ?? []).map(y => (y.id === a.id ? { ...a, chat: y.chat } : y)));
  const chat = (a: Ask) => run(async () => { const r = await call<{ convId: string }>('POST', `/onetap/requests/${encodeURIComponent(a.id)}/chat`); navigation.navigate('ChatRoom', { id: r.convId }); });
  useFocusEffect(useCallback(() => { load(); return () => { turn.current++; }; }, [load]));
  return { items, next, err, busy, load, run, older, put, chat, toast, show };
}

type Offer = { id: string; text: string; validUntil: number | null };
type Shop = { shop: string; name: string; category: string; town: string; offers?: Offer[] };
type Kinds = { kinds: string[]; town: string; shop: string | null; adult: boolean };

/** The person's side. Nothing at all while no kind is on. `shown` tells the page whether there is something here. */
export function OneTapAsk({ shown }: { shown?: (on: boolean) => void }) {
  const [k, setK] = useState<Kinds | null>(null); const [kErr, setKErr] = useState<string | null>(null); const navigation = useNavigation<any>(); const tell = useRef(shown); tell.current = shown;
  const load = useCallback(() => { setKErr(null); return call<Kinds>('GET', '/onetap/kinds').then(r => { setK(r); tell.current?.(r.kinds.length > 0); }).catch(e => setKErr(failed(e))); }, []);
  const kinds = kindsOf(k?.kinds); const list = useAsks('mine', kinds.length > 0);
  useFocusEffect(useCallback(() => { load(); }, [load])); usePulled(() => { load(); list.load(); });
  const [kind, setKind] = useState<Kind | null>(null); const [town, setTown] = useState<string | null>(null); const [found, setFound] = useState<{ kind: Kind; town: string; items: Shop[]; next: string | null } | null>(null);
  const [to, setTo] = useState<{ shop: Shop; offer: Offer | null } | null>(null); const [typed, setTyped] = useState<Record<string, string>>({}); const [sure, setSure] = useState<string | null>(null);
  const [bad, setBad] = useState<{ field: string; why: Why } | null>(null); const key = useRef<{ of: string; key: string } | null>(null);
  if (kErr && !k) return <LoadState err={kErr} onRetry={load} />;
  if (k && !k.adult) return <><Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.OneTapAsk.adults", "One Tap is for people who are 18 or older.")}</Text><BirthDateCard show={list.show} saved={load} />{list.toast}</>;
  if (!kinds.length) return null;
  const at = town ?? k?.town ?? '';
  const pick = (x: Kind) => { setKind(x); setFound(null); setTo(null); setTyped({}); setBad(null); };
  const find = (more?: string) => list.run(async () => { if (!kind) return;
    const r = await call<{ items: Shop[]; next: string | null }>('GET', `/onetap/shops?kind=${kind}&town=${encodeURIComponent(at.trim())}${more ? `&after=${encodeURIComponent(more)}` : ''}`);
    setFound(f => ({ kind, town: at.trim(), items: more && f ? [...f.items, ...r.items] : r.items, next: r.next })); });
  const send = () => { if (!kind || !to) return; const b = bodyOf(kind, typed, to.offer?.id ?? null, Date.now()); if ('why' in b) return setBad(b); setBad(null);
    return list.run(async () => {
      key.current = keyFor(key.current, JSON.stringify([kind, to.shop.shop, b.body]), nacl.randomBytes);
      await call('POST', '/onetap/requests', { key: key.current.key, kind, shop: to.shop.shop, fields: b.body });
      key.current = null; setTo(null); setTyped({}); list.show($t("app.screens.OneTapAsk.sent", "Sent to the shop")); await list.load(); }); };
  const cancel = (a: Ask) => { if (sure !== a.id) return setSure(a.id); setSure(null); return list.run(async () => { list.put(await call<Ask>('POST', `/onetap/requests/${encodeURIComponent(a.id)}/cancel`)); }); };
  const box = (f: F) => { const v = typed[f.name] ?? ''; const set = (x: string) => setTyped(y => ({ ...y, [f.name]: x }));
    return <View key={f.name}>
      {f.type === 'size' ? <View style={{ marginBottom: S.md }}><Text style={[T.small, { marginBottom: S.xs }]}>{fieldName(kind!, f.name)}</Text><Choices value={v} onChange={set} options={SIZES.map(s => ({ key: s as string, label: sizeName(s) }))} /></View>
        : <Field label={fieldName(kind!, f.name)} value={v} maxLength={f.max} multiline={f.lines} onChangeText={x => set(f.type === 'date' ? maskBirth(x) : f.type === 'people' ? x.replace(/\D/g, '') : x)} keyboardType={f.type === 'date' ? 'numbers-and-punctuation' : f.type === 'people' ? 'number-pad' : 'default'} />}
      {bad?.field === f.name ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{`${fieldName(kind!, f.name).replace(' (DD-MM-YYYY)', '')}: ${whyText(bad.why)}`}</Text> : null}</View>; };
  return <View style={{ marginBottom: S.lg }}>
    {k?.shop ? <Card><Row icon="shop" title={$t("app.screens.OneTapAsk.shop_row", "Requests to your shop")} sub={k.shop} onPress={() => navigation.navigate('OneTapShop')} /></Card> : null}
    <Ev motionKey="both.moment_onetap_08" kind="rise"><Text accessibilityRole="header" style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.title", "Ask a shop")}</Text></Ev>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.only_ask", "You send a request. Nothing is booked or paid here; the shop answers you.")}</Text>
    <Choices value={(kind ?? '') as string} onChange={x => pick(x as Kind)} options={kinds.map(x => ({ key: x as string, label: kindName(x) }))} />
    {kind === 'parcel' ? <MomentArt motionKey="both.moment_onetap_13" size={28} /> : null}
    {kind && !to ? <View style={{ marginTop: S.md }}>
      <Field label={$t("app.screens.OneTapAsk.shop_town", "Shops in which town")} value={at} maxLength={60} onChangeText={x => { setTown(x); setFound(null); }} />
      <Btn small title={$t("app.screens.OneTapAsk.find", "Find shops")} icon="search" disabled={list.busy || at.trim().length < 2} onPress={() => find()} />
      {list.busy && !found ? <MomentArt motionKey="both.moment_onetap_23" size={40} /> : null}
      {found && found.kind === kind ? <View style={{ marginTop: S.md }}>
        {!found.items.length && !found.next ? <MomentArt motionKey="both.moment_onetap_09" size={40} /> : null}
        {!found.items.length && !found.next ? <Text accessibilityLiveRegion="polite" style={T.small}>{say($t("app.screens.OneTapAsk.none", "No shop on LoopVib offers this in {town} yet."), { town: found.town })}</Text> : null}
        {found.items.map(s => <Ev key={s.shop} motionKey="both.moment_onetap_24" kind="rise"><Card style={{ marginBottom: S.sm }}>
          <Text style={T.h3}>{s.name}</Text><Text style={T.small}>{s.town}</Text>
          {kind === 'deals' ? s.offers?.map(o => <View key={o.id} style={{ marginTop: S.sm }}><Text style={T.body}>{o.text}</Text>
              {o.validUntil ? <Text style={T.small}>{say($t("app.screens.OneTapAsk.until", "Until {when}"), { when: dateTime(o.validUntil) })}</Text> : null}
              <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.ask_offer", "Ask about this")} onPress={() => { setTo({ shop: s, offer: o }); setBad(null); }} style={{ alignSelf: 'flex-start', marginTop: S.xs }} /></View>)
            : <Btn small title={$t("app.screens.OneTapAsk.ask", "Ask this shop")} onPress={() => { setTo({ shop: s, offer: null }); setBad(null); }} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />}
        </Card></Ev>)}
        {found.next ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.more_shops", "More shops")} disabled={list.busy} onPress={() => find(found.next!)} /> : null}
      </View> : null}</View> : null}
    {kind && to ? <Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{to.shop.name}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{to.offer ? to.offer.text : kindName(kind)}</Text>
      {FIELDS[kind].map(box)}
      {list.busy ? <MomentArt motionKey="both.moment_onetap_39" size={28} /> : null}
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.no_address", "Please don’t write a phone number or a home address. You can agree on the details in the chat.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={list.busy ? $t("app.screens.OneTapAsk.sending", "Sending…") : $t("app.screens.OneTapAsk.send", "Send request")} disabled={list.busy} onPress={send} /><Btn small kind="ghost" title={$t("app.screens.OneTapAsk.back", "Back to shops")} disabled={list.busy} onPress={() => { setTo(null); setBad(null); }} /></View>
    </Card> : null}
    <Text accessibilityRole="header" style={[T.h3, { marginTop: S.lg, marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.mine", "My requests")}</Text>
    {!list.items || list.err ? <LoadState loading={!list.err} err={list.err} onRetry={list.load} /> : !list.items.length ? <Text style={T.small}>{$t("app.screens.OneTapAsk.mine_empty", "You haven’t sent a request yet.")}</Text> : null}
    {list.items?.map(a => <Card key={a.id} style={{ marginBottom: S.sm }}><Top a={a} /><Asked a={a} /><Answer a={a} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {a.chat ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.chat", "Open chat")} disabled={list.busy} onPress={() => list.chat(a)} /> : null}
        {a.moves.includes('cancelled') ? <Btn small kind="ghost" title={sure === a.id ? $t("app.screens.OneTapAsk.cancel_sure", "Yes, cancel it") : $t("app.screens.OneTapAsk.cancel", "Cancel request")} disabled={list.busy} onPress={() => cancel(a)} /> : null}</View></Card>)}
    {list.next ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.older", "Show older")} disabled={list.busy} onPress={list.older} /> : null}
    {list.toast}
  </View>;
}

type Mine = { name: string; available: string[]; kinds: string[]; hidden: string[]; town: string; saved: boolean; mayChange: boolean };
/** The business's side. */
export function OneTapShop() {
  const [m, setM] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [picked, setPicked] = useState<string[]>([]); const [town, setTown] = useState('');
  const [to, setTo] = useState<string | null>(null); const [words, setWords] = useState(''); const [price, setPrice] = useState('');
  const take = (r: Mine) => { setM(r); setPicked(r.kinds); setTown(r.town); };
  const load = useCallback(() => { setErr(null); call<Mine>('GET', '/me/onetap-shop').then(take).catch(e => setErr(failed(e))); }, []);
  useEffect(load, [load]); const list = useAsks('shop', !!m); usePulled(() => { list.load(); });
  const save = () => list.run(async () => { take(await call<Mine>('PUT', '/me/onetap-shop', { kinds: picked, town: town.trim() })); list.show($t("app.screens.OneTapAsk.saved", "Saved")); });
  const paise = price.trim() ? paiseOf(price) : null; const badPrice = !!price.trim() && (!paise || paise < 100);
  const answer = (a: Ask, state: string) => list.run(async () => { const mine = to === a.id && state !== 'seen' && state !== 'done';
    list.put(await call<Ask>('POST', `/onetap/requests/${encodeURIComponent(a.id)}/answer`, { state, ...(mine ? { words: words.trim() } : {}), ...(mine && state === 'accepted' && paise ? { price: paise } : {}) }));
    if (state !== 'seen') { setTo(null); setWords(''); setPrice(''); } });
  const open = (a: Ask) => { setTo(to === a.id ? null : a.id); setWords(''); setPrice(''); };
  const kinds = kindsOf(m?.available); const hidden = kindsOf(m?.hidden);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.OneTapAsk.shop_title", "One Tap requests")} sub={m?.name} />
    {!m ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}>
        <Text style={T.h3}>{$t("app.screens.OneTapAsk.takes", "What your shop takes")}</Text>
        {m.mayChange ? <><Text style={[T.small, { marginVertical: S.sm }]}>{$t("app.screens.OneTapAsk.takes_how", "People of your town find your shop under what you choose. Choose nothing to stop.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{kinds.map(x => <Chip key={x} label={kindName(x)} active={picked.includes(x)} onPress={() => setPicked(p => (p.includes(x) ? p.filter(y => y !== x) : [...p, x]))} />)}</View>
          <Field label={$t("app.screens.OneTapAsk.serve_town", "The town you serve")} value={town} maxLength={60} onChangeText={setTown} />
          {picked.includes('deals') ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.deals_how", "Deals shows the offers you published as business updates, until their last day.")}</Text> : null}
          <Btn small title={$t("app.screens.OneTapAsk.save", "Save")} disabled={list.busy || (picked.length > 0 && town.trim().length < 2)} onPress={save} style={{ alignSelf: 'flex-start' }} /></>
          : <Text style={[T.small, { marginTop: S.sm }]}>{m.kinds.length ? `${kindsOf(m.kinds).map(kindName).join(', ')} · ${m.town}` : $t("app.screens.OneTapAsk.takes_none", "Nothing yet. The owner or an admin of the business chooses it.")}</Text>}
        {hidden.length ? <Text style={[T.small, { marginTop: S.sm }]}>{say($t("app.screens.OneTapAsk.hidden", "LoopVib has stopped this for your shop: {kinds}"), { kinds: hidden.map(kindName).join(', ') })}</Text> : null}
      </Card>
      {!list.items || list.err ? <LoadState loading={!list.err} err={list.err} onRetry={list.load} /> : !list.items.length ? <Text style={T.small}>{$t("app.screens.OneTapAsk.shop_empty", "No requests yet.")}</Text> : null}
      {list.items?.map(a => <Card key={a.id} style={{ marginBottom: S.sm }}><Top a={a} /><Asked a={a} /><Answer a={a} />
        {to === a.id ? <View style={{ marginTop: S.sm }}>
          <Field label={$t("app.screens.OneTapAsk.your_words", "Your answer, in your own words")} value={words} maxLength={500} multiline onChangeText={setWords} />
          {a.moves.includes('accepted') ? <Field label={$t("app.screens.OneTapAsk.your_price", "Price in rupees (only if you want to give one)")} value={price} maxLength={10} keyboardType="decimal-pad" onChangeText={setPrice} /> : null}
          {badPrice ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{$t("app.screens.OneTapAsk.bad_price", "Write a price of 1 rupee or more, or leave it empty.")}</Text> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
            {a.moves.includes('accepted') ? <Btn small title={$t("app.screens.OneTapAsk.accept", "Say yes")} disabled={list.busy || !words.trim() || badPrice} onPress={() => answer(a, 'accepted')} /> : null}
            <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.decline", "Say no")} disabled={list.busy} onPress={() => answer(a, 'declined')} />
            <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.close", "Close")} disabled={list.busy} onPress={() => open(a)} /></View></View>
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
            {a.moves.includes('declined') ? <Btn small title={a.moves.includes('accepted') ? $t("app.screens.OneTapAsk.answer", "Answer") : $t("app.screens.OneTapAsk.change", "I can’t do it after all")} disabled={list.busy} kind={a.moves.includes('accepted') ? 'prism' : 'ghost'} onPress={() => open(a)} /> : null}
            {a.moves.includes('seen') ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.seen", "Tell them I saw it")} disabled={list.busy} onPress={() => answer(a, 'seen')} /> : null}
            {a.moves.includes('done') ? <Btn small title={$t("app.screens.OneTapAsk.done", "Mark as done")} disabled={list.busy} onPress={() => answer(a, 'done')} /> : null}
            {a.chat ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.chat", "Open chat")} disabled={list.busy} onPress={() => list.chat(a)} /> : null}</View>}
      </Card>)}
      {list.next ? <Btn small kind="ghost" title={$t("app.screens.OneTapAsk.older", "Show older")} disabled={list.busy} onPress={list.older} /> : null}
    </>}
  </Screen>{list.toast}</View>;
}
