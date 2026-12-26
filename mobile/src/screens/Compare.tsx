// R143 price compare + partner reviews (shapes from vibeloop8). Partner prices only, as-of time shown, sponsored/earning links labelled.
// Strict OFF: features.oneTap === true && priceCompare === true; reviews also need reviews === true and partnerReviews === true.
import { SkyStars } from '../components/SkyGlyph';
import React, { useEffect, useRef, useState } from 'react';
import { usePulled } from '../lib/usePulled';
import { Linking, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Btn, Chip, Field, LoadState, Tag, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { useConfig } from '../lib/config';
import { ago, avgWords, byPrice, cheapestIndex, isOffer, money, offerTags, reviewProblem, type Product, type Review } from '../lib/compare';
import { count } from '../lib/plural';
import { RateRing } from '../components/RateRing';
import { t as $t } from '../lib/config';

const OFF = 'This isn’t available yet.';
const useOn = () => useConfig(x => (x.cfg.features as any).oneTap === true && (x.cfg.features as any).priceCompare === true);

export function Compare({ navigation }: any) {
  const on = useOn();
  const [q, setQ] = useState(''); const [items, setItems] = useState<any[] | null>(null); const [next, setNext] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const asked = useRef(0);
  const load = (more = false) => { if (!on) return; if (!online()) { setErr('Connect to the internet to compare prices.'); return; } const n = ++asked.current; setErr(null);
    call<any>('GET', `/compare/products?q=${encodeURIComponent(q.trim())}&limit=30${more && next ? `&cursor=${encodeURIComponent(next)}` : ''}`)
      .then(r => { if (n !== asked.current) return; setItems(x => [...(more ? x ?? [] : []), ...(Array.isArray(r?.items) ? r.items : [])]); setNext(r?.next ?? null); })
      .catch(e => { if (n === asked.current) setErr(e.message); }); };
  useEffect(() => { setNext(null); const t = setTimeout(() => load(), 300); return () => clearTimeout(t); }, [q, on]);   // an old cursor never goes with new words
  if (!on) return <Screen><Header title={$t("app.screens.Compare.compare_prices", "Compare prices")} /><Text style={T.small}>{OFF}</Text></Screen>;
  return <Screen><Header title={$t("app.screens.Compare.compare_prices", "Compare prices")} sub={$t("app.screens.Compare.prices_from_our_partner_shops", "Prices from our partner shops")} />
    <Field placeholder={$t("app.screens.Compare.search_a_product", "Search a product")} value={q} onChangeText={setQ} />
    {!items ? <LoadState loading={!err} err={err} onRetry={() => load()} /> : !items.length ? <Text style={T.body}>{$t("app.screens.Compare.nothing_found", "Nothing found.")}</Text>
      : <Card>{items.map(p => <Row key={p.id} icon="shop" title={p.title} sub={`${p.brand ? p.brand + ' · ' : ''}${count(p.offers, $t("app.screens.Compare.offer_one", "offer"), $t("app.screens.Compare.offer_other", "offers"))}${p.lowest ? ` · from ${money(p.lowest.priceMinor, p.lowest.currency)} at ${p.lowest.partner}` : ''}`} onPress={() => navigation.navigate('CompareProduct', { id: p.id })} />)}</Card>}
    {items && err ? <View style={{ marginTop: S.sm }}><Text style={[T.small, { color: C.danger }]} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Compare.try_again", "Try again")} onPress={() => load()} /></View> : null}
    {next ? <Btn kind="ghost" title={$t("app.screens.Compare.more", "More")} onPress={() => load(true)} style={{ marginTop: S.sm }} /> : null}
  </Screen>;
}

export function CompareProduct({ route, navigation }: any) {
  const on = useOn(); const reviewsOn = useConfig(x => (x.cfg.features as any).reviews === true && (x.cfg.features as any).partnerReviews === true);
  const id = String(route?.params?.id ?? ''); const [p, setP] = useState<Product | null>(null); const [err, setErr] = useState<string | null>(null); const [going, setGoing] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { if (!on) return; setErr(null); call<Product>('GET', `/compare/products/${encodeURIComponent(id)}`).then(r => setP({ ...r, offers: (r.offers ?? []).filter(isOffer) })).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, [id, on]);
  const out = async (partner: string) => { if (going) return; setGoing(partner);
    try { const r = await call<{ url: string }>('POST', `/compare/products/${encodeURIComponent(id)}/out`, { partner }); if (!/^https:\/\//.test(r?.url ?? '')) throw new Error('That shop link isn’t available right now.'); await Linking.openURL(r.url); }
    catch (e: any) { show(e.message, 'err'); } finally { setGoing(null); } };
  if (!on) return <Screen><Header title={$t("app.screens.Compare.product", "Product")} /><Text style={T.small}>{OFF}</Text></Screen>;
  if (!p) return <Screen><Header title={$t("app.screens.Compare.product", "Product")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const offers = byPrice(p.offers); const best = cheapestIndex(offers);
  return <Screen><Header title={p.title} sub={[p.brand, p.category].filter(Boolean).join(' · ')} />
    <Text style={[T.small, { marginBottom: S.sm }]}>{p.note || 'Prices come from the partners; check before you buy.'}</Text>
    {!offers.length ? <LoadState empty={"No current prices for this product."} /> : <Card>{offers.map((o, i) => <Row key={o.partner.id} icon="cash"
      title={`${money(o.priceMinor, o.currency)} · ${o.partner.name}`} sub={[i === best ? 'Lowest price' : '', ...offerTags(o), `Updated ${ago(o.asOf)}`].filter(Boolean).join(' · ')}
      right={o.inStock ? <Btn small kind={i === best ? 'prism' : 'ghost'} title={going === o.partner.id ? 'Opening…' : 'Go to shop'} disabled={!!going} onPress={() => out(o.partner.id)} /> : undefined} />)}</Card>}
    {p.specs && Object.keys(p.specs).length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.screens.Compare.details", "Details")}</Text>{Object.entries(p.specs).map(([k, v]) => <Text key={k} style={T.small}>{k}: {v}</Text>)}</Card> : null}
    {reviewsOn ? <Reviews id={id} show={show} /> : null}
    {toast}
  </Screen>;
}

function Reviews({ id, show }: { id: string; show: (m: string, k?: any) => void }) {
  const [d, setD] = useState<{ avg: number | null; count: number; items: Review[]; next?: string | null } | null>(null); const [rating, setRating] = useState(0); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [sure, setSure] = useState<string | null>(null);
  const load = (cursor?: string) => call<any>('GET', `/compare/products/${encodeURIComponent(id)}/reviews${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`).then(r => setD(x => (cursor && x ? { ...r, items: [...x.items, ...(r.items ?? [])] } : r))).catch(e => show(e.message, 'err'));
  usePulled(() => load());
  useEffect(() => { load(); }, [id]);
  const post = async () => { const p = reviewProblem(rating, text); if (p) return show(p, 'err'); if (busy) return; setBusy(true);
    try { await call('POST', `/compare/products/${encodeURIComponent(id)}/reviews`, { rating, text: text.trim() }); setText(''); show('Review saved'); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const report = async (rid: string) => { if (sure !== rid) return setSure(rid); setSure(null);
    try { await call('POST', `/compare/reviews/${encodeURIComponent(rid)}/report`, { reason: 'Not a real review' }); show('Reported. A person on our team will look.'); } catch (e: any) { show(e.message, 'err'); } };
  return <Card style={{ marginTop: S.sm }}>
    <Text style={T.h3}>{$t("app.screens.Compare.reviews", "Reviews")}</Text><Text style={T.small}>{d ? avgWords(d.avg, d.count) : 'Loading…'}</Text>
    {(d?.items ?? []).map(r => <View key={r.id} style={{ marginTop: S.sm }}>
      <Text style={{ fontWeight: '700', color: C.ink }}><SkyStars n={r.rating} /> · {r.author.name}</Text>
      {r.text ? <Text style={T.body}>{r.text}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}><Text style={T.small}>{ago(r.at)}{r.verifiedPurchase ? ' · bought it' : ''}</Text><Chip label={sure === r.id ? 'Tap again to report' : 'Report'} icon="flag" onPress={() => report(r.id)} /></View>
    </View>)}
    {d?.next ? <Btn small kind="ghost" title={$t("app.screens.Compare.more_reviews", "More reviews")} onPress={() => load(d.next!)} /> : null}
    <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.Compare.your_review", "Your review")}</Text>
    <RateRing value={rating} onPick={setRating}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginVertical: S.xs }}>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={`${n}`} icon="star" active={rating === n} onPress={() => setRating(n)} />)}</View></RateRing>
    <Field placeholder={$t("app.screens.Compare.what_was_it_like_optional", "What was it like? (optional)")} value={text} onChangeText={setText} maxLength={1000} multiline />
    <Btn title={busy ? 'Saving…' : 'Save review'} disabled={busy} onPress={post} />
    <Tag label={$t("app.screens.Compare.one_review_per_person", "One review per person")} />
  </Card>;
}
