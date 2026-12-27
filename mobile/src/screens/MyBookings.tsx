// Everything a person booked on one page (my_bookings.py; myBookings, OFF): food, orders, tables, helpers, rides, parcels, trips and orders in our own apps. It only shows; a line opens the page of the booking itself.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, Segmented, Tag } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { bold, failed, wrap } from './shop/bits';

type Item = { kind: string; id: string; number: string | null; word: string; store: string | null; at: number; begins: number | null; later: boolean; amount: number | null; open: { route: string; params: Record<string, string> } };
type Page = { items: Item[]; next: number | null; kinds: string[]; coming: number };
const ICON: Record<string, IconName> = { food: 'shop', pickup: 'shop', shop: 'archive', table: 'calendar', visit: 'calendar', home: 'home', ride: 'pin', parcel: 'archive', post: 'archive', travel: 'pin', ownapp: 'bolt' };
const kindName = (k: string) => ({ food: $t('app.mybookings.k_food', 'Food'), pickup: $t('app.mybookings.k_pickup', 'Pickup at the store'), shop: $t('app.mybookings.k_shop', 'Shop order'), table: $t('app.mybookings.k_table', 'Table'), visit: $t('app.mybookings.k_visit', 'Visit at a store'),
  home: $t('app.mybookings.k_home', 'Home helper'), ride: $t('app.mybookings.k_ride', 'Ride'), parcel: $t('app.mybookings.k_parcel', 'Parcel with a driver'), post: $t('app.mybookings.k_post', 'Parcel by post'), travel: $t('app.mybookings.k_travel', 'Travel'), ownapp: $t('app.mybookings.k_ownapp', 'Our other apps') } as Record<string, string>)[k] ?? k;
/** The common words of the server (bookings_all.WORDS), said to the person who booked. */
const wordOf = (w: string) => ({ draft: $t('app.mybookings.w_draft', 'Not finished yet'), pending: $t('app.mybookings.w_pending', 'Waiting for an answer'), confirmed: $t('app.mybookings.w_confirmed', 'Confirmed'), accepted: $t('app.mybookings.w_accepted', 'Accepted'), rejected: $t('app.mybookings.w_rejected', 'Not possible'),
  preparing: $t('app.mybookings.w_preparing', 'Being prepared'), ready: $t('app.mybookings.w_ready', 'Ready'), assigned: $t('app.mybookings.w_assigned', 'Driver found'), transit: $t('app.mybookings.w_transit', 'On the way'), completed: $t('app.mybookings.w_completed', 'Completed'), cancelled: $t('app.mybookings.w_cancelled', 'Cancelled'),
  refund_pending: $t('app.mybookings.w_refund_pending', 'Money back is waiting'), refunded: $t('app.mybookings.w_refunded', 'Money went back'), failed: $t('app.mybookings.w_failed', "Didn't work"), expired: $t('app.mybookings.w_expired', 'Time was over') } as Record<string, string>)[w] ?? w;
const tone = (w: string) => (['rejected', 'failed', 'expired', 'cancelled'].includes(w) ? C.inkSoft : ['draft', 'pending', 'refund_pending'].includes(w) ? C.warn : C.violet);

export function MyBookings({ navigation }: any) {
  const on = useSwitch('myBookings'); const [when, setWhen] = useState<'coming' | 'past'>('coming'); const [kind, setKind] = useState(''); const [q, setQ] = useState(''); const [d, setD] = useState<Page | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const n = useRef(0);
  const title = $t('app.mybookings.title', 'All my bookings');
  const load = async (more = false) => {
    if (!on) return;
    const me = ++n.current; setErr(null); setBusy(true);
    try { const r = await call<Page>('GET', `/me/bookings?when=${when}&kind=${kind}&q=${encodeURIComponent(q.trim())}&after=${more ? d?.next ?? 0 : 0}`); if (me === n.current) setD(more && d ? { ...r, items: [...d.items, ...r.items.filter(x => !d.items.some(y => y.kind === x.kind && y.id === x.id))] } : r); }
    catch (e) { if (me === n.current) setErr(failed(e)); } finally { if (me === n.current) setBusy(false); }
  };
  useEffect(() => { const t = setTimeout(() => { void load(); }, q ? 350 : 0); return () => { clearTimeout(t); n.current++; }; }, [on, when, kind, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => navigation.addListener?.('focus', () => { void load(); }), [on, when, kind, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t('app.mybookings.off', "This page isn't open.")} /></Screen>;
  return <Screen onRefresh={() => load()}><Header title={title} sub={$t('app.mybookings.sub', 'Food, tables, rides, parcels and trips in one place')} />
    <Segmented options={[{ key: 'coming', label: $t('app.mybookings.coming', 'Coming'), count: d?.coming || undefined }, { key: 'past', label: $t('app.mybookings.past', 'Earlier') }]} value={when} onChange={k => { setD(null); setWhen(k); }} style={{ marginBottom: S.md }} />
    <Field placeholder={$t('app.mybookings.search', 'Number or store')} value={q} onChangeText={setQ} maxLength={60} />
    {d && (d.kinds.length > 1 || kind) ? <View style={[wrap, { marginBottom: S.md }]}><Chip label={$t('app.mybookings.all', 'All')} active={!kind} onPress={() => setKind('')} />{d.kinds.map(k => <Chip key={k} label={kindName(k)} active={kind === k} onPress={() => setKind(kind === k ? '' : k)} />)}</View> : null}
    {err ? <LoadState err={err} onRetry={() => load()} /> : !d ? <LoadState loading /> : !d.items.length ? <LoadState empty={when === 'coming' ? $t('app.mybookings.none_coming', 'Nothing is coming.') : $t('app.mybookings.none_past', 'Nothing here yet.')} /> : null}
    {!err && d?.items.map(b => <Card key={`${b.kind}${b.id}`} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate(b.open.route, b.open.params)}>
      <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Icon name={ICON[b.kind] ?? 'archive'} size={24} color={C.violet} />
        <View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={1} style={bold()}>{b.store || kindName(b.kind)}</Text><Text style={T.small}>{[b.store ? kindName(b.kind) : '', b.number].filter(Boolean).join(', ')}</Text>
          <Text style={T.small}>{b.later && b.begins ? $t('app.mybookings.for', 'For {t}').replace('{t}', dateTime(b.begins)) : dateTime(b.at)}</Text></View>
        <View style={{ alignItems: 'flex-end', gap: 4 }}><Tag label={wordOf(b.word)} color={tone(b.word)} />{b.amount ? <Text style={bold()}>{inr(b.amount)}</Text> : null}</View></View>
    </Card>)}
    {!err && d?.next ? <Btn kind="ghost" title={$t('app.mybookings.more', 'Show more')} disabled={busy} onPress={() => load(true)} /> : null}
  </Screen>;
}
