// RAJI platform rows M5, M10 and M14: a creator's rate card, quotations with the whole agreement in plain words, creators like me, and the agency's page.
// Switches rateCard, brandQuotes, creatorPeers, creatorAgency, all OFF. Server: creator_deals.py, creator_peers.py, creator_team.py. No money moves here.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Btn, Card, Chip, Field, Header, LoadError, Screen, ToggleRow, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date, inr, num } from '../lib/locale';
import { usePulled } from '../lib/usePulled';
import { canAnswer, canRewrite, canSend, canWithdraw, linesOf, total, typed, type QState, type Quote, type TypedLine } from '../lib/brandDeals';
import { C, S, T } from '../theme/tokens';

const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8, marginTop: S.sm };
const stateWord = (s: QState) => s === 'draft' ? $t('app.screens.BrandDeals.draft', 'Draft') : s === 'sent' ? $t('app.screens.BrandDeals.sent', 'Waiting for an answer') : s === 'agreed' ? $t('app.screens.BrandDeals.agreed', 'Agreed')
  : s === 'declined' ? $t('app.screens.BrandDeals.declined', 'Declined') : s === 'withdrawn' ? $t('app.screens.BrandDeals.withdrawn', 'Taken back') : $t('app.screens.BrandDeals.ended', 'Ended');
const fail = (e: any) => e?.message ?? $t('app.screens.BrandDeals.failed', 'That did not work. Try again.');
const Off = () => <Card><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Card>;

function Lines({ rows, set, optional }: { rows: TypedLine[]; set: (r: TypedLine[]) => void; optional: boolean }) {
  const put = (i: number, x: Partial<TypedLine>) => set(rows.map((r, n) => n === i ? { ...r, ...x } : r));
  return <>{rows.map((r, i) => <View key={i} style={{ marginBottom: S.sm }}>
    <Field label={$t('app.screens.BrandDeals.what', 'What you make')} value={r.what} onChangeText={what => put(i, { what })} maxLength={80} />
    <Field label={optional ? $t('app.screens.BrandDeals.price_optional', 'Price in ₹ (empty shows “Ask”)') : $t('app.screens.BrandDeals.price', 'Price in ₹')} value={r.price} onChangeText={price => put(i, { price })} keyboardType="decimal-pad" maxLength={14} />
    {rows.length > 1 ? <View style={row}><Chip label={$t('app.screens.BrandDeals.remove_line', 'Remove this line')} onPress={() => set(rows.filter((_, n) => n !== i))} /></View> : null}
  </View>)}{rows.length < 20 ? <View style={row}><Chip label={$t('app.screens.BrandDeals.add_line', 'Add a line')} onPress={() => set([...rows, { what: '', price: '' }])} /></View> : null}</>;
}

/** The creator's own prices; one card, on or off. */
export function RateCard() {
  const on = useSwitch('rateCard'); const { toast, show } = useToast(); const [d, setD] = useState<{ on: boolean; rows: TypedLine[]; terms: string } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const take = (c: any) => setD({ on: c.on, rows: c.items.length ? typed(c.items) : [{ what: '', price: '' }], terms: c.terms });
  const load = () => { if (!on) return; setErr(null); call<any>('GET', '/me/rate-card').then(take).catch(e => setErr(fail(e))); };
  useEffect(load, [on]);
  const items = d ? linesOf(d.rows, true) : null;
  const save = (v: boolean) => { if (!d || !items) return; setBusy(true); call<any>('PUT', '/me/rate-card', { on: v, items, terms: d.terms }).then(c => { take(c); show($t('app.screens.BrandDeals.saved', 'Saved')); }).catch(e => show(fail(e), 'err')).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen><Header title={$t('app.screens.BrandDeals.rate_card', 'Rate card')} sub={$t('app.screens.BrandDeals.rate_card_sub', 'Your prices, shown to brands on your Work with me page')} />
    {!on ? <Off /> : err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : <Card>
      <ToggleRow label={$t('app.screens.BrandDeals.show_card', 'Show my rate card to brands')} value={d.on} onChange={v => { if (busy) return; if (v && !items?.length) show($t('app.screens.BrandDeals.first_line', 'Add at least one line first'), 'err'); else save(v); }} />
      <Lines rows={d.rows} set={rows => setD({ ...d, rows })} optional />
      <Field label={$t('app.screens.BrandDeals.card_terms', 'Good to know (optional)')} value={d.terms} onChangeText={terms => setD({ ...d, terms })} multiline maxLength={500} />
      <Btn title={$t('app.screens.BrandDeals.save', 'Save')} disabled={busy || !items || (d.on && !items.length)} onPress={() => save(d.on)} style={{ marginTop: S.sm }} /></Card>}
  </Screen>{toast}</View>;
}

/** The rate card as a brand sees it on the Work with me form. */
export function RatesShown({ rates }: { rates?: { items: { what: string; pricePaise: number | null; note?: string }[]; terms: string } | null }) {
  if (!rates?.items?.length) return null;
  return <Card style={{ marginBottom: 10 }}><Text style={T.h3}>{$t('app.screens.BrandDeals.rate_card', 'Rate card')}</Text>
    {rates.items.map((i, n) => <View key={n} style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}><Text style={[T.body, { flex: 1 }]}>{i.what}</Text><Text style={T.body}>{i.pricePaise == null ? $t('app.screens.BrandDeals.ask', 'Ask') : inr(i.pricePaise)}</Text></View>)}
    {rates.terms ? <Text style={[T.small, { marginTop: 6 }]}>{rates.terms}</Text> : null}</Card>;
}

function WriteQuote({ eid, brand, from, days, done, show }: { eid: string; brand: string; from?: Quote; days?: number; done: () => void; show: (m: string, k?: any) => void }) {
  const [rows, setRows] = useState<TypedLine[]>(from ? typed(from.lines) : [{ what: '', price: '' }]); const [more, setMore] = useState(!!(from?.due || from?.usage || from?.terms)); const [v, setV] = useState({ due: from?.due ?? '', usage: from?.usage ?? '', terms: from?.terms ?? '' }); const [busy, setBusy] = useState(false);
  const lines = linesOf(rows, false);
  const send = () => { setBusy(true); call<Quote>('POST', `/me/enquiries/${eid}/quote`, { lines, ...v }).then(q => { show(q.state === 'draft' ? $t('app.screens.BrandDeals.draft_saved', 'Saved for the creator to check and send') : $t('app.screens.BrandDeals.quote_sent', 'Quotation sent')); done(); }).catch(e => show(fail(e), 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{sayWith($t('app.screens.BrandDeals.quote_for', 'Quotation for {x}'), brand)}</Text>
    <Lines rows={rows} set={setRows} optional={false} />
    {!more ? <View style={row}><Chip label={$t('app.screens.BrandDeals.more', 'More (optional)')} onPress={() => setMore(true)} /></View> : <>
      <Field label={$t('app.screens.BrandDeals.due', 'When it will be ready (optional)')} value={v.due} onChangeText={due => setV({ ...v, due })} maxLength={80} />
      <Field label={$t('app.screens.BrandDeals.usage', 'Where the brand may use it (optional)')} value={v.usage} onChangeText={usage => setV({ ...v, usage })} maxLength={300} />
      <Field label={$t('app.screens.BrandDeals.terms', 'Anything else you agree on (optional)')} value={v.terms} onChangeText={terms => setV({ ...v, terms })} multiline maxLength={1000} /></>}
    {lines?.length ? <Text style={[T.body, { marginTop: S.sm }]}>{$t('app.screens.BrandDeals.total', 'Total')}: {inr(total(lines))}</Text> : null}
    {days ? <Text style={T.small}>{$t('app.screens.BrandDeals.open_days', 'Days it stays open')}: {days}</Text> : null}
    <View style={row}><Btn small title={$t('app.screens.BrandDeals.send', 'Send quotation')} disabled={busy || !lines?.length} onPress={send} /><Btn small kind="ghost" title={$t('app.screens.BrandDeals.cancel', 'Cancel')} disabled={busy} onPress={done} /></View></Card>;
}

/** Quotations given and got. params { enquiryId, brand }: start with a new one. */
export function BrandDeals({ route }: any) {
  const on = useSwitch('brandQuotes'), cardOn = useSwitch('rateCard'); const nav = useNavigation<any>(); const { toast, show } = useToast(); const [d, setD] = useState<{ items: Quote[]; days: number } | null>(null); const [err, setErr] = useState<string | null>(null);
  const [write, setWrite] = useState<{ eid: string; brand: string; from?: Quote } | null>(route?.params?.enquiryId ? { eid: route.params.enquiryId, brand: route.params.brand ?? '' } : null); const [open, setOpen] = useState<string | null>(route?.params?.id ?? null); const [busy, setBusy] = useState(false);
  const load = () => { if (!on) return; setErr(null); call<any>('GET', '/me/quotes').then(setD).catch(e => setErr(fail(e))); };
  usePulled(load); useEffect(load, [on]);
  const act = (path: string, body: object, said: string) => { setBusy(true); call('POST', path, body).then(() => show(said)).catch(e => show(fail(e), 'err')).finally(() => { setBusy(false); load(); }); };
  return <View style={{ flex: 1 }}><Screen><Header title={$t('app.screens.BrandDeals.title', 'Quotations')} sub={$t('app.screens.BrandDeals.sub', 'Work with brands, in plain words. The brand pays the creator directly.')} />
    {!on ? <Off /> : <>
      {cardOn ? <View style={[row, { marginTop: 0, marginBottom: S.md }]}><Chip label={$t('app.screens.BrandDeals.my_card', 'My rate card')} onPress={() => nav.navigate('RateCard')} /></View> : null}
      {write ? <WriteQuote key={write.eid} {...write} days={d?.days} show={show} done={() => { setWrite(null); load(); }} /> : null}
      {err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : !d.items.length && !write ? <Text style={T.small}>{$t('app.screens.BrandDeals.none', 'No quotations yet. A creator writes one from a brand enquiry.')}</Text>
        : d.items.map(q => <Card key={`${q.id}${q.mine}`} style={{ marginBottom: S.sm }}>
          <Text style={T.h3}>{q.mine ? q.brand : q.other.name} · {inr(q.totalPaise)}</Text>
          <Text style={T.small}>{stateWord(q.state)}{q.state === 'sent' ? ` · ${sayWith($t('app.screens.BrandDeals.until', 'open until {x}'), date(q.until))}` : ''}{q.byAgency ? ` · ${$t('app.screens.BrandDeals.by_agency', 'written by your agency')}` : ''}</Text>
          {open === q.id ? <Text selectable style={[T.body, { marginTop: S.sm }]}>{q.text}</Text> : null}
          <View style={row}>
            <Chip label={open === q.id ? $t('app.screens.BrandDeals.close', 'Close') : $t('app.screens.BrandDeals.read', 'Read the agreement')} onPress={() => setOpen(open === q.id ? null : q.id)} />
            {open === q.id && q.state === 'agreed' ? <Chip label={$t('app.screens.BrandDeals.share', 'Save or share')} onPress={() => { Share.share({ message: q.text }).catch(() => {}); }} /> : null}
            {canRewrite(q) ? <Chip label={$t('app.screens.BrandDeals.change', 'Change')} onPress={() => setWrite({ eid: q.id, brand: q.brand, from: q })} /> : null}</View>
          {/* A yes is for the words on the screen: it can only be given while they are open. */}
          {canAnswer(q) && open === q.id ? <View style={row}><Btn small title={$t('app.screens.BrandDeals.agree', 'I agree')} disabled={busy} onPress={() => act(`/me/quotes/${q.id}/answer`, { agree: true, fp: q.fp }, $t('app.screens.BrandDeals.agreed_said', 'Agreed. You both have the same words now.'))} />
            <Btn small kind="ghost" title={$t('app.screens.BrandDeals.no', 'No, thanks')} disabled={busy} onPress={() => act(`/me/quotes/${q.id}/answer`, { agree: false, fp: q.fp }, $t('app.screens.BrandDeals.no_said', 'The creator is told'))} /></View> : null}
          {canSend(q) || canWithdraw(q) ? <View style={row}>{canSend(q) ? <Btn small title={$t('app.screens.BrandDeals.send', 'Send quotation')} disabled={busy} onPress={() => act(`/me/quotes/${q.id}/send`, {}, $t('app.screens.BrandDeals.quote_sent', 'Quotation sent'))} /> : null}
            {canWithdraw(q) ? <Btn small kind="ghost" title={$t('app.screens.BrandDeals.withdraw', 'Take it back')} disabled={busy} onPress={() => act(`/me/quotes/${q.id}/withdraw`, {}, $t('app.screens.BrandDeals.withdrawn', 'Taken back'))} /> : null}</View> : null}
        </Card>)}</>}
  </Screen>{toast}</View>;
}

type Peers = { on: boolean; why?: 'no_drops' | 'small_group'; me?: { drops: number; views: number }; interest?: string; followersFrom?: number; followersTo?: number | null; group?: { atLeast: number; mid: { drops: number; views: number } } };
/** My numbers next to the middle of a group. Never a person, never a list. */
export function SimilarCreators() {
  const on = useSwitch('creatorPeers'); const { toast, show } = useToast(); const [d, setD] = useState<Peers | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!on) return; setErr(null); call<Peers>('GET', '/me/similar-creators').then(setD).catch(e => setErr(fail(e))); };
  usePulled(load); useEffect(load, [on]);
  const choose = (v: boolean) => call('PUT', '/me/similar-creators', { on: v }).then(load).catch(e => show(fail(e), 'err'));
  const two = (label: string, me: number, mid: number) => { const top = Math.max(me, mid, 1); return <View style={{ marginTop: S.md }}><Text style={T.body}>{label}</Text>
    {([[$t('app.screens.BrandDeals.you', 'You'), me, C.violet], [$t('app.screens.BrandDeals.middle', 'Creators like you'), mid, C.inkSoft]] as const).map(([w, n, c]) => <View key={w} style={{ marginTop: 4 }}><Text style={T.small}>{w}: {num(n, 3)}</Text><View style={{ height: 8, borderRadius: 4, backgroundColor: c, width: `${Math.max(2, Math.round(n / top * 100))}%` }} /></View>)}</View>; };
  return <View style={{ flex: 1 }}><Screen><Header title={$t('app.screens.BrandDeals.peers', 'Creators like you')} sub={$t('app.screens.BrandDeals.peers_sub', 'Your last 30 days next to the middle of a group. Nobody is named.')} />
    {!on ? <Off /> : err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : <>
      <Card><ToggleRow label={$t('app.screens.BrandDeals.count_me', 'Count me in, without my name')} value={d.on} onChange={choose} /></Card>
      {!d.on ? null : <Card style={{ marginTop: S.md }}>{d.why === 'no_drops' ? <Text style={T.small}>{$t('app.screens.BrandDeals.no_drops', 'Post something public first. Then there is something to compare.')}</Text>
        : d.why === 'small_group' || !d.group || !d.me ? <Text style={T.small}>{$t('app.screens.BrandDeals.small_group', 'There are not enough creators like you yet to compare without pointing at somebody.')}</Text>
        : <><Text style={T.h3}>{d.interest}</Text><Text style={T.small}>{$t('app.screens.BrandDeals.group_size', 'Creators in this group, at least')}: {d.group.atLeast}</Text>
          {two($t('app.screens.BrandDeals.drops30', 'Drops in 30 days'), d.me.drops, d.group.mid.drops)}{two($t('app.screens.BrandDeals.views_each', 'Views for each Drop'), d.me.views, d.group.mid.views)}</>}</Card>}</>}
  </Screen>{toast}</View>;
}

export const CAN = ['insights.read', 'insights.export', 'posts.edit', 'brands.read', 'brands.quote'] as const;
export const canWord = (c: string) => c === 'insights.read' ? $t('app.screens.BrandDeals.can_see', 'See the numbers') : c === 'insights.export' ? $t('app.screens.BrandDeals.can_export', 'Save the numbers') : c === 'posts.edit' ? $t('app.screens.BrandDeals.can_edit', 'Edit photos of Drops')
  : c === 'brands.read' ? $t('app.screens.BrandDeals.can_enq', 'Read brand enquiries') : $t('app.screens.BrandDeals.can_quote', 'Prepare quotations');

type Creator = { id: string; name: string; handle: string; can: string[]; drops30?: number; views30?: number; followers?: number };
function CreatorCard({ c, show }: { c: Creator; show: (m: string, k?: any) => void }) {
  const nav = useNavigation<any>(); const [e, setE] = useState<{ items: any[]; mayQuote: boolean } | null>(null); const [write, setWrite] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { setBusy(true); call<any>('GET', `/me/agency/${c.id}/enquiries`).then(setE).catch(x => show(fail(x), 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{c.name}</Text><Text style={T.small}>@{c.handle.replace(/^@/, '')}</Text>
    {c.followers != null ? <Text style={[T.body, { marginTop: 6 }]}>{$t('app.screens.BrandDeals.followers', 'Followers')}: {num(c.followers)} · {$t('app.screens.BrandDeals.drops30', 'Drops in 30 days')}: {c.drops30} · {$t('app.screens.BrandDeals.views30', 'Views')}: {num(c.views30 ?? 0, 3)}</Text> : null}
    <Text style={[T.small, { marginTop: 6 }]}>{$t('app.screens.BrandDeals.allowed', 'You may')}: {c.can.length ? c.can.map(canWord).join(', ') : $t('app.screens.BrandDeals.nothing_yet', 'nothing yet')}</Text>
    <View style={row}><Chip label={$t('app.screens.BrandDeals.profile', 'Profile')} onPress={() => nav.navigate('CreatorProfile', { id: c.id })} />
      {c.can.includes('brands.read') ? <Chip label={e ? $t('app.screens.BrandDeals.close', 'Close') : $t('app.screens.BrandDeals.enquiries', 'Brand enquiries')} onPress={() => { if (busy) return; if (e) setE(null); else load(); }} /> : null}</View>
    {e && !e.items.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.BrandDeals.no_enq', 'No open enquiries.')}</Text> : null}
    {e?.items.map(x => <View key={x.id} style={{ marginTop: S.md }}><Text style={T.body}>{x.brand}</Text><Text style={T.small}>{x.message}</Text>{x.quote ? <Text style={T.small}>{$t('app.screens.BrandDeals.quotation', 'Quotation')}: {stateWord(x.quote)}</Text> : null}
      {write === x.id ? <WriteQuote eid={x.id} brand={x.brand} show={show} done={() => { setWrite(null); load(); }} /> : e.mayQuote && x.quote !== 'sent' && x.quote !== 'agreed' ? <View style={row}><Chip label={$t('app.screens.BrandDeals.prepare', 'Prepare a quotation')} onPress={() => setWrite(x.id)} /></View> : null}</View>)}</Card>;
}
/** The creators somebody looks after, with only what each of them allowed. */
export function AgencyDesk() {
  const on = useSwitch('creatorAgency'); const { toast, show } = useToast(); const [d, setD] = useState<{ creators: Creator[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!on) return; setErr(null); call<any>('GET', '/me/agency').then(setD).catch(e => setErr(fail(e))); };
  usePulled(load); useEffect(load, [on]);
  return <View style={{ flex: 1 }}><Screen><Header title={$t('app.screens.BrandDeals.agency', 'Creators I look after')} sub={$t('app.screens.BrandDeals.agency_sub', 'Each creator chooses what you may do, and can end it at any time. Money stays with them.')} />
    {!on ? <Off /> : err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : !d.creators.length ? <Text style={T.small}>{$t('app.screens.BrandDeals.no_creators', 'No creator has asked you yet. They invite you from Creator team.')}</Text> : d.creators.map(c => <CreatorCard key={c.id} c={c} show={show} />)}
  </Screen>{toast}</View>;
}
