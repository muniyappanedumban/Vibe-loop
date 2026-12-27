// One catering or event booking, for the customer and for the provider: its state and history, the price, quotes (accept or ask for a change), the advance and the balance ("I paid" / "Payment received"), papers as PDF, chat, review.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { useFiles } from '../components/useFiles';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { bold, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, Line, Money, StarsPick, useCateringOn, useParts, useRun, when } from './kit';
import { ASKS_FIRST, aspectWord, deadlineWord, DONE_STATES, moveWord, openQuote, roleWord, stateWord, WANTS_NOTE, type View as BView } from './rules';

const paperWord = (k: string) => ({ quotation: $t(K + 'pp_quotation', 'Quotation'), confirmation: $t(K + 'pp_confirmation', 'Confirmation'), proforma: $t(K + 'pp_proforma', 'Pro forma invoice'), invoice: $t(K + 'pp_invoice', 'Tax invoice'), receipt_advance: $t(K + 'pp_receipt_advance', 'Receipt (advance)'), receipt_final: $t(K + 'pp_receipt_final', 'Receipt (final)'),
  settlement: $t(K + 'pp_settlement', 'Settlement'), credit_note: $t(K + 'pp_credit_note', 'Credit note'), refund: $t(K + 'pp_refund', 'Refund') } as Record<string, string>)[k] ?? k;

export function CateringBooking({ navigation, route }: any) {
  const on = useCateringOn(); const parts = useParts(); const bid = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useRun(); const files = useFiles(m => show(m));
  const q = useLoad<BView>(() => api.booking(bid), [bid, on]); const v = q.d;
  const [note, setNote] = useState(''); const [asking, setAsking] = useState<string | null>(null); const [starsOf, setStars] = useState<Record<string, number>>({}); const [text, setText] = useState('');
  if (!on) return <Screen><Header title={$t(K + 'booking', 'Booking')} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!v) return <Screen><Header title={$t(K + 'booking', 'Booking')} />{q.state}</Screen>;
  const provider = !!v.customer;      // the store side sees the customer's name; the customer sees the store
  const side = provider ? 'provider' : 'customer'; const quote = openQuote(v.quotes ?? []);
  const press = (m: string) => async () => {
    if (WANTS_NOTE.has(m) && asking !== m) { setAsking(m); return; }
    if (ASKS_FIRST.has(m) && !(await confirm({ title: moveWord(m, $t), message: m === 'paid' ? $t(K + 'paid_ask', 'Did you pay the provider? Only say yes when the money has gone.') : m === 'got' ? $t(K + 'got_ask', 'Has the customer’s money reached you?') : $t(K + 'sure', 'Are you sure?') }))) return;
    await run(async () => { const body: Record<string, unknown> = {}; if (note.trim()) body.note = note.trim(); if (m === 'paid' || m === 'got') body.which = v.pay.said.advance && v.pay.confirmed.advance ? 'final' : 'advance';
      q.put(await api.step(bid, m, body)); setAsking(null); setNote(''); show($t(K + 'done_ok', 'Done.')); });
  };
  const review = () => run(async () => { q.put(await api.step(bid, 'review', { stars: starsOf, text: text.trim() })); show($t(K + 'review_ok', 'Thank you for the review.')); });
  const title = provider ? v.customer!.name : v.store.name;
  return <View style={{ flex: 1 }}><Screen onRefresh={q.load}><Header title={title} sub={[v.event, v.day, `${v.from}–${v.until}`].join(' · ')} />
    <Card><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, flexWrap: 'wrap' }}><Tag label={stateWord(v.state, $t)} color={DONE_STATES.has(v.state) ? C.ink : '#fff'} bg={DONE_STATES.has(v.state) ? C.violetSoft : C.violet} />{v.pay.outside ? <Tag label={$t(K + 'paid_outside', 'Paid outside the app')} color={C.ink} bg={C.violetSoft} /> : null}</View>
      <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'guests_line', '{n} guests ({v} veg, {m} non-veg)').replace('{n}', String(v.guests.veg + v.guests.nonveg)).replace('{v}', String(v.guests.veg)).replace('{m}', String(v.guests.nonveg))}{v.menu ? ` · ${v.menu}` : ''}{v.style ? ` · ${v.style}` : ''}</Text>
      {v.services.length ? <Text style={T.small}>{$t(K + 'services', 'Services')}: {v.services.join(', ')}</Text> : null}{v.diet.length ? <Text style={T.small}>{$t(K + 'diet', 'Diet')}: {v.diet.join(', ')}</Text> : null}
      {v.staff?.length ? <Text style={T.small}>{$t(K + 'staff', 'Staff')}: {v.staff.map(s => `${s.count} ${roleWord(s.role, $t)}`).join(', ')}</Text> : null}
      <View style={[wrap, { marginTop: S.md }]}>{v.chatId ? <Btn small kind="ghost" icon="comment" title={$t(K + 'chat', 'Chat')} onPress={() => navigation.navigate('ChatRoom', { id: v.chatId })} /> : null}
        {v.moves.filter(m => m !== 'review').map(m => <Btn key={m} small kind={m === 'cancel' || m === 'no' || m === 'dispute' ? 'ghost' : 'prism'} title={moveWord(m, $t)} disabled={busy} onPress={press(m)} />)}</View>
      {asking ? <View style={{ marginTop: S.sm }}><Field label={asking === 'quote' ? $t(K + 'quote_note', 'A word with the quote (the lines and total are set on your desk)') : $t(K + 'why', 'Tell them why')} value={note} onChangeText={setNote} multiline /><Btn small title={moveWord(asking, $t)} disabled={busy} onPress={press(asking)} /></View> : null}
    </Card>
    {quote && !provider ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'quote_v', 'Quote {v}').replace('{v}', String(quote.v))}</Head>{quote.note ? <Text style={T.body}>{quote.note}</Text> : null}<Money lines={quote.lines} total={quote.total} side="customer" fees={v.price?.fees} />
      <Text style={T.tiny}>{$t(K + 'quote_frozen', 'Once you accept, this quote does not change, whatever the provider’s rates do later.')}</Text></Card> : null}
    {v.price ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'price', 'Price')}</Head><Money p={v.price} side={side} />
      <Line a={$t(K + 'advance', 'Advance')} b={inr(v.pay.advance)} sub={v.pay.confirmed.advance ? $t(K + 'pay_confirmed', 'Received, confirmed by the provider') : v.pay.said.advance ? $t(K + 'pay_said', 'You said it is paid; the provider confirms') : undefined} />
      <Line a={$t(K + 'balance', 'Balance')} b={inr(v.pay.balance)} sub={v.pay.confirmed.final ? $t(K + 'pay_confirmed', 'Received, confirmed by the provider') : v.pay.said.final ? $t(K + 'pay_said', 'You said it is paid; the provider confirms') : undefined} /></Card> : null}
    {v.quotes?.length > (quote ? 1 : 0) ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'quote_history', 'Earlier quotes')}</Head>{v.quotes.filter(x => x !== quote).map(x => <Row key={x.v} icon="archive" title={$t(K + 'quote_v', 'Quote {v}').replace('{v}', String(x.v))} sub={[inr(x.total), x.state, when(x.at)].join(' · ')} />)}</Card> : null}
    {Object.values(v.deadlines ?? {}).some(Boolean) ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'deadlines', 'Dates that matter')}</Head>{Object.entries(v.deadlines).filter(([, x]) => x).map(([k, x]) => <Row key={k} icon="clock" title={deadlineWord(k, $t)} sub={when(x)} />)}</Card> : null}
    {parts.pdfs && v.papers?.length ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'papers', 'Papers')}</Head>{v.papers.map(p => <Row key={p.kind + p.no} icon="download" title={paperWord(p.kind)} sub={`${p.no} · ${when(p.at)}`} onPress={() => files.get(api.paperPath(bid, p.kind), `${paperWord(p.kind)} ${p.no}.pdf`)} />)}{files.note}</Card> : null}
    {v.canReview && !v.review && !provider ? <Card style={{ marginTop: S.md }}><Head>{$t(K + 'review', 'How was it?')}</Head><StarsPick value={starsOf} onChange={setStars} /><Field label={$t(K + 'review_text', 'A few words')} value={text} onChangeText={setText} multiline /><Btn small title={$t(K + 'send_review', 'Send the review')} disabled={busy || !Object.keys(starsOf).length} onPress={review} /></Card> : null}
    {v.review ? <Card style={{ marginTop: S.md }}><Text style={bold()}>{$t(K + 'your_review', 'Your review')}</Text><View style={wrap}>{Object.entries(v.review).map(([a, n]) => <Chip key={a} label={`${aspectWord(a, $t)} ${n}`} icon="star" />)}</View></Card> : null}
    <Card style={{ marginTop: S.md }}><Head>{$t(K + 'history', 'What happened')}</Head>{v.history.map((h, i) => <Row key={i} icon="check" title={stateWord(h.state, $t)} sub={[when(h.at), h.by, h.why].filter(Boolean).join(' · ')} />)}</Card>
  </Screen>{toast}</View>;
}
