// Stars for a store, a visit and a delivery (server: backend/app/shop_store_reviews.py; storeReviews and reviewRules, OFF).
// ShopRatings: { id } = what people say about a store; { about, ref } = this person's own words about one order, visit or delivery.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Choices, Field, LoadState, Row, useToast } from '../components/UI';
import { MediaViewer, type ViewerSource } from '../components/MediaViewer';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { S, T } from '../theme/tokens';
import { bold, failed, ShopPage, useLoad } from '../screens/shop/bits';
import { ShopHeader as Header } from '../screens/shop/bits';
import { Bar, ReviewCard, Write } from '../screens/shop/Product';
import { starsText } from './rules';
import type { Review, Reviews } from './types';

const K = 'app.shop.rate.', e = encodeURIComponent;
type About = 'store' | 'visit' | 'delivery';
type Sum = Pick<Reviews, 'stars' | 'count' | 'by'>;
type Seen = Record<About, Sum> & { team: boolean; items: Review[]; next: string | null };
type One = { store: { id: string; name: string }; canWrite: boolean; own: (Review & { before: { stars: number; text: string; at: number }[] }) | null };
const NAMES = (): { key: About; label: string }[] => [{ key: 'store', label: $t(K + 'store', 'Store') }, { key: 'visit', label: $t(K + 'visit', 'Visits') }, { key: 'delivery', label: $t(K + 'delivery', 'Delivery') }];
const ASK = (a: About): string => a === 'store' ? $t(K + 'ask_store', 'How was this store?') : a === 'visit' ? $t(K + 'ask_visit', 'How was your visit?') : $t(K + 'ask_delivery', 'How was the delivery?');
const read = (id: string, of: About, cursor?: string | null) => call<Seen>('GET', `/shop/stores/${e(id)}/ratings?of=${of}${cursor ? `&cursor=${e(cursor)}` : ''}`);

export function ShopRatings({ route }: any) {
  const p = route?.params ?? {}; const on = useSwitch('storeReviews');
  if (!on) return <ShopPage><Header title={$t('app.shop.reviews', 'Reviews')} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></ShopPage>;
  return p.about && p.ref ? <Mine about={p.about} id={String(p.ref)} /> : <Of id={String(p.id ?? '')} name={p.name} />;
}

function Mine({ about, id }: { about: About; id: string }) {
  const { d, load, state } = useLoad(() => call<One>('GET', `/shop/ratings/${e(about)}/${e(id)}`), [about, id]); const { toast, show } = useToast(); const [n, setN] = useState(0);
  return <ShopPage onRefresh={load} toast={toast}><Header title={ASK(about)} sub={d?.store.name} />{state}
    {d ? <>{d.canWrite ? <Write key={n} id={id} own={d.own} title={d.own ? $t(K + 'yours', 'What you wrote') : ASK(about)} onErr={m => show(m, 'err')} send={b => call('POST', '/shop/ratings', { about, id, ...b })} onDone={() => { show($t('app.shop.review_sent', 'Thank you. Your review is sent.')); setN(n + 1); load(); }} /> : <LoadState empty={$t(K + 'no_write', 'You can’t write a review here.')} />}
      <Text style={T.small}>{about === 'delivery' ? $t(K + 'who_delivery', 'Everybody sees the stars. Only the store and LoopVib staff read your words.') : $t(K + 'who_store', 'Everybody sees your name, your stars and your words.')}</Text>
      {d.own?.before.length ? <Card style={{ marginTop: S.md }}><Text style={bold()}>{$t(K + 'before', 'What you wrote before')}</Text>{[...d.own.before].reverse().map(x => <Row key={x.at} title={x.text || $t(K + 'no_words', 'No words')} sub={`${$t('app.shop.n_stars', '{n} stars').replace('{n}', String(x.stars))}, ${date(x.at)}`} />)}<Text style={T.small}>{$t(K + 'before_who', 'Only you and LoopVib staff see this.')}</Text></Card> : null}<Rules /></> : null}</ShopPage>;
}

function Of({ id, name }: { id: string; name?: string }) {
  const [of, setOf] = useState<About>('store'); const { d, load, put, state } = useLoad(() => read(id, of), [id, of]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [see, setSee] = useState<ViewerSource | null>(null);
  const more = async () => { if (!d?.next || busy) return; setBusy(true); try { const r = await read(id, of, d.next); put({ ...r, items: [...d.items, ...r.items] }); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const sum = d?.[of];
  return <ShopPage onRefresh={load} toast={toast}><Header title={name ?? $t('app.shop.reviews', 'Reviews')} sub={sum ? starsText(sum.stars, sum.count, $t) : undefined} />
    <View style={{ marginBottom: S.md }}><Choices options={NAMES()} value={of} onChange={setOf} /></View>{state}
    {d && sum ? <>{sum.count ? <Card style={{ marginBottom: S.md, gap: 8 }}>{(['5', '4', '3', '2', '1'] as const).map(k => <Bar key={k} n={k} d={sum} />)}</Card> : <LoadState empty={$t('app.shop.no_reviews', 'No reviews here yet.')} />}
      {d.items.map(r => <ReviewCard key={r.id} r={r} onSee={setSee}>{d.team ? <Answer store={id} r={r} onErr={m => show(m, 'err')} onDone={load} /> : null}</ReviewCard>)}
      {of === 'delivery' && !d.team && sum.count ? <Text style={T.small}>{$t(K + 'words_hidden', 'Words about a delivery go to the store and LoopVib staff.')}</Text> : null}
      {d.next ? <Btn small kind="ghost" title={$t('app.screens.shop.Product.more_reviews', 'More reviews')} disabled={busy} onPress={more} /> : null}<Rules /></> : null}
    <MediaViewer source={see} onClose={() => setSee(null)} /></ShopPage>;
}

/** The store answers once; an empty text takes the answer back. */
function Answer({ store, r, onDone, onErr }: { store: string; r: Review; onDone: () => void; onErr: (m: string) => void }) {
  const [open, setOpen] = useState(false); const [text, setText] = useState(r.answer?.text ?? ''); const [busy, setBusy] = useState(false);
  const send = async () => { if (busy) return; setBusy(true); try { await call('PUT', `/shop/stores/${e(store)}/reviews/${e(r.id)}/answer`, { text: text.trim() }); setOpen(false); onDone(); } catch (x) { onErr(failed(x)); } finally { setBusy(false); } };
  if (!open) return <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={r.answer ? $t(K + 'change_answer', 'Change my answer') : $t(K + 'answer', 'Answer')} onPress={() => setOpen(true)} />;
  return <View style={{ marginTop: S.sm }}><Field label={$t(K + 'answer_label', 'Your answer. Everybody who sees the review sees it.')} value={text} onChangeText={setText} maxLength={500} multiline /><Btn small title={$t(K + 'send', 'Send')} disabled={busy || (!text.trim() && !r.answer)} onPress={send} /></View>;
}

/** Why a review can be taken down (reviewRules, OFF). */
function Rules() {
  const on = useSwitch('reviewRules'); const { d } = useLoad(() => (on ? call<{ reasons: string[]; words: string }>('GET', '/shop/review-rules').catch(() => null) : Promise.resolve(null)), [on]); const [open, setOpen] = useState(false);
  if (!on || !d) return null;
  return <Card style={{ marginTop: S.lg }}><Row icon="flag" title={$t(K + 'rules', 'When we take a review down')} sub={open ? undefined : $t(K + 'rules_sub', 'Never because the stars are low')} onPress={() => setOpen(!open)} />
    {open ? <>{d.reasons.map(x => <Text key={x} style={T.body}>{`• ${x}`}</Text>)}{d.words ? <Text style={[T.body, { marginTop: S.sm }]}>{d.words}</Text> : null}<Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'rules_again', 'Never because the stars are low. The writer is told the reason and can ask for a second look.')}</Text></> : null}</Card>;
}

/** The stars on a store's own page: one line, nothing while the switch is off. */
export function StarsDoor({ id, name, navigation }: { id: string; name: string; navigation: any }) {
  const on = useSwitch('storeReviews'); const { d } = useLoad(() => (on && id ? read(id, 'store').catch(() => null) : Promise.resolve(null)), [on, id]);
  if (!on || !d) return null;
  const said = NAMES().filter(x => d[x.key].count).map(x => `${x.label}: ${starsText(d[x.key].stars, d[x.key].count, $t)}`);
  return <Card style={{ marginTop: S.md }}><Row icon="star" title={$t('app.shop.reviews', 'Reviews')} sub={said.join('\n') || $t('app.shop.no_reviews', 'No reviews here yet.')} onPress={() => navigation.navigate('ShopRatings', { id, name })} /></Card>;
}
