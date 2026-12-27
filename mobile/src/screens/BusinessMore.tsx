// LoopVib Business step 4 (server business_more.py; switches bizCustomers, bizReviews, bizNumbers, all OFF and under the Business master):
// the customers list, the reviews of the business with the owner's answer, and the numbers. Every figure is a count from the server;
// with a switch off its screen says so and asks the server nothing.
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Field, Row, Segmented, LoadState, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t, useConfig } from '../lib/config';
import { ago, bars, dayLabel, stars, waitingFirst, type Customer, type Numbers, type Review, type Totals } from '../lib/businessMore';
import { RateRing } from '../components/RateRing';

const K = 'app.screens.BusinessMore.';
const useOn = (k: string) => useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any)[k] === true);
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={of} /></Screen>;
function useLoad<X>(on: boolean, path: string) {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const ask = useNewest();
  const load = useCallback(() => { if (!on) return; setErr(null); ask(call<X>('GET', path), setD, e => setErr(e?.message ?? 'Not loaded')); }, [on, path]);
  useEffect(load, [load]); return { d, err, load };
}

export function BusinessCustomers() {
  const on = useOn('bizCustomers'); const navigation = useNavigation<any>(); const [days, setDays] = useState<'7' | '30' | '90'>('30');
  const { d, err, load } = useLoad<{ count: number; waiting: number; items: Customer[]; note: string }>(on, `/org/customers?days=${days}`);
  const title = $t(K + 'customers', 'Customers'); if (!on) return <Off title={title} of={['loopvibBusiness', 'bizCustomers']} />;
  return <Screen>
    <Header title={title} sub={d ? `${d.count} · ${d.waiting} ${$t(K + 'waiting', 'waiting for an answer')}` : undefined} />
    <Segmented options={[{ key: '7', label: $t(K + 'd7', '7 days') }, { key: '30', label: $t(K + 'd30', '30 days') }, { key: '90', label: $t(K + 'd90', '90 days') }]} value={days} onChange={setDays} style={{ marginBottom: S.sm }} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : d.items.length ? <Card>{waitingFirst(d.items).map(c => <Row key={c.convId} icon="chat" title={c.name} tint={c.answered ? C.violet : C.pink}
      sub={`@${c.handle.replace(/^@/, "")} · ${c.messages} · ${ago(c.lastAt, Date.now())} · ${c.answered ? $t(K + 'answered', 'answered') : $t(K + 'not_answered', 'not answered yet')}`} onPress={() => navigation.navigate('ChatRoom', { id: c.convId })} />)}</Card>
      : <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'no_customers', 'Nobody wrote to you in this time.')}</Text>}
    {d ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{d.note}</Text> : null}
  </Screen>;
}

export function BusinessNumbers() {
  const on = useOn('bizNumbers'); const [days, setDays] = useState<'7' | '28'>('7'); const { d, err, load } = useLoad<Numbers>(on, `/org/numbers?days=${days}`);
  const title = $t(K + 'numbers', 'Numbers'); if (!on) return <Off title={title} of={['loopvibBusiness', 'bizNumbers']} />;
  const names: Record<keyof Totals, string> = { visit: $t(K + 'visit', 'Profile visits'), call: $t(K + 'call', 'Call taps'), directions: $t(K + 'directions', 'Directions taps'), message: $t(K + 'message', 'Message taps') };
  return <Screen>
    <Header title={title} sub={d ? `${d.followers} ${$t(K + 'followers', 'followers')}` : undefined} />
    <Segmented options={[{ key: '7', label: $t(K + 'd7', '7 days') }, { key: '28', label: $t(K + 'd28', '28 days') }]} value={days} onChange={setDays} style={{ marginBottom: S.sm }} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : (Object.keys(names) as (keyof Totals)[]).map(k => <Card key={k}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' }}><Text style={T.small}>{names[k]}</Text><Text style={T.h2}>{d.total[k]}</Text></View>
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 2, height: 36, marginTop: S.xs }} accessibilityLabel={`${names[k]}: ${d.perDay.map(x => `${dayLabel(x.day)} ${x[k]}`).join(', ')}`}>
        {bars(d, k).map((h, i) => <View key={i} style={{ flex: 1, height: Math.max(2, h * 36), borderRadius: 2, backgroundColor: h ? C.violet : C.line }} />)}</View>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={[T.small, { color: C.inkSoft }]}>{dayLabel(d.perDay[0].day)}</Text><Text style={[T.small, { color: C.inkSoft }]}>{dayLabel(d.perDay[d.perDay.length - 1].day)}</Text></View>
    </Card>)}
    {d ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{d.note}</Text> : null}
  </Screen>;
}

type Rev = { avg: number | null; count: number; items: Review[]; mine?: { id: string; rating: number; text: string } | null };
/** The owner's screen: every review, with a box to answer in public. */
export function BusinessReviews() {
  const on = useOn('bizReviews'); const { toast, show } = useToast(); const [org, setOrg] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null);
  const [d, setD] = useState<Rev | null>(null); const [open, setOpen] = useState<string | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!on) return; setErr(null);
    call<{ orgId: string }>('GET', '/org/page').then(p => { setOrg(p.orgId); return call<Rev>('GET', `/companies/${p.orgId}/reviews`); }).then(setD).catch(e => setErr(e?.message ?? 'Not loaded')); }, [on]);
  useEffect(load, [load]);
  const title = $t(K + 'reviews', 'Reviews'); if (!on) return <Off title={title} of={['loopvibBusiness', 'bizReviews']} />;
  const answer = (rid: string, words: string) => { if (busy) return; setBusy(true);
    call('PUT', `/org/reviews/${rid}/reply`, { text: words }).then(() => { setOpen(null); setText(''); load(); }).catch(e => show(e?.message ?? 'Not saved', 'err')).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={d && d.count ? `${stars(d.avg ?? 0)} ${d.avg} · ${d.count}` : undefined} />
    {!d || !org ? <LoadState loading={!err} err={err} onRetry={load} /> : d.items.length ? d.items.map(r => <Card key={r.id}>
      <Text style={T.h3}>{stars(r.rating)}  {r.author?.name ?? ''}</Text>
      {r.text ? <Text style={[T.body, { marginTop: S.xs }]}>{r.text}</Text> : null}
      {r.reply ? <View style={{ marginTop: S.sm, paddingLeft: S.sm, borderLeftWidth: 2, borderLeftColor: C.violet }}><Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'your_answer', 'Your answer')}</Text><Text style={T.body}>{r.reply.text}</Text></View> : null}
      {open === r.id ? <><Field label={$t(K + 'answer', 'Answer in public')} value={text} onChangeText={setText} multiline maxLength={600} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t(K + 'save', 'Save')} disabled={busy || !text.trim()} onPress={() => answer(r.id, text.trim())} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setOpen(null)} /></View></>
        : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" title={r.reply ? $t(K + 'change', 'Change answer') : $t(K + 'answer_btn', 'Answer')} onPress={() => { setOpen(r.id); setText(r.reply?.text ?? ''); }} />
          {r.reply ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove answer')} disabled={busy} onPress={() => answer(r.id, '')} /> : null}</View>}
    </Card>) : <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'no_reviews', 'No reviews yet.')}</Text>}
  </Screen>{toast}</View>;
}

/** On a business's page, for customers: the stars, the list with the owner's answers, and a box to write or change one's own. */
export function BusinessReviewBlock({ id }: { id: string }) {
  const on = useOn('bizReviews'); const { toast, show } = useToast(); const { d, load } = useLoad<Rev>(on, `/companies/${id}/reviews`);
  const [rating, setRating] = useState(0); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { if (d?.mine) { setRating(d.mine.rating); setText(d.mine.text); } }, [d?.mine?.id]);
  if (!on || !d) return null;
  const send = () => { if (busy || !rating) return; setBusy(true);
    call('POST', `/companies/${id}/reviews`, { rating, text: text.trim() }).then(load).catch(e => show(e?.message ?? 'Not saved', 'err')).finally(() => setBusy(false)); };
  return <Card>
    <Text style={T.h3}>{$t(K + 'reviews', 'Reviews')}{d.count ? `  ${stars(d.avg ?? 0)} ${d.avg} · ${d.count}` : ''}</Text>
    {d.items.slice(0, 5).map(r => <View key={r.id} style={{ marginTop: S.sm }}><Text style={T.small}>{stars(r.rating)}  {r.author?.name ?? ''}</Text>{r.text ? <Text style={T.body}>{r.text}</Text> : null}
      {r.reply ? <Text style={[T.small, { color: C.inkSoft, marginTop: 2 }]}>{$t(K + 'business_says', 'The business answered')}: {r.reply.text}</Text> : null}</View>)}
    <RateRing value={rating} onPick={setRating}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{[1, 2, 3, 4, 5].map(n => <Btn key={n} small kind={n <= rating ? 'prism' : 'ghost'} title={`${n} ★`} onPress={() => setRating(n)} />)}</View></RateRing>
    <Field label={$t(K + 'your_review', 'Your review (optional words)')} value={text} onChangeText={setText} multiline maxLength={1000} />
    <Btn small title={d.mine ? $t(K + 'change_review', 'Change my review') : $t(K + 'send_review', 'Send my review')} disabled={busy || !rating} onPress={send} style={{ alignSelf: 'flex-start' }} />
    {toast}
  </Card>;
}
