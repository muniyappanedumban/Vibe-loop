// WorthIt: a product as the poster stated it, its reviews, and a comparison of two or three. It only shows: people buy elsewhere, with their own account.
import { WarmHeader, useWarm, ScoreRing } from '../components/WarmLook';
import React, { useCallback, useRef, useState } from 'react';
import { usePulled } from '../lib/usePulled';
import { Linking, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadState, Toggle } from '../components/UI';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { MomentArt } from '../components/MomentArt';
import { sendReport, ReportState, reportWords } from '../lib/report';
import { barcode, bestPick, cleanLink, Want } from '../lib/worthitRules';
import { chosenOf, NO_BEST, Product, ratingLine, Reviews, shared, toItem, useCompare } from '../lib/worthitApp';
import { RateRing } from '../components/RateRing';

const SENT = 'Your review is posted', REDONE = 'Your review is changed', GONE = 'Deleted', BAD_LINK = 'Enter a full https link to the product page', BAD_CODE = 'That barcode doesn’t add up. Please check the digits';
const words = (e: any) => e?.message || 'That did not work. Please try again.';
/** Loads again when the screen is shown; an older answer never replaces a newer one, and leaving drops it. */
function useFresh<X>(get: () => Promise<X>, key: string) {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const turn = useRef(0); const g = useRef(get); g.current = get;
  const load = useCallback(async () => { const t = ++turn.current; setErr(null); try { const v = await g.current(); if (t === turn.current) setD(v); } catch (e) { if (t === turn.current) setErr(words(e)); } }, [key]);
  usePulled(load);
  useFocusEffect(useCallback(() => { setD(null); load(); return () => { turn.current++; }; }, [load]));
  return { d, err, load };
}
function Saying({ text, bad }: { text: string | null; bad?: boolean }) {
  return text ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: 6 }, bad ? { color: C.danger } : null]}>{text}</Text> : null;
}

export function WorthIt({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const me = useSession(s => s.activeId); const reviewsOn = useConfig(s => s.cfg.features['glow.worthitReviews'] === true);
  const shopsOn = useConfig(s => s.cfg.features['glow.worthitShops'] === true);
  const p = useFresh<Product>(() => call('GET', `/posts/${id}/worthit`), id); const list = useCompare(s => chosenOf(s, me)); const toggle = useCompare(s => s.toggle);
  const [no, setNo] = useState<string | null>(null); const [went, setWent] = useState(0); const inIt = list.some(x => x.id === id); const link = p.d?.url ? cleanLink(p.d.url) : null;
  const warm = useWarm();
  return (
    <Screen>
      {warm ? <WarmHeader kind="worth" label={$t('app.warm.worth', 'Worth it · honest answers')} title={$t("app.screens.WorthIt.worthit", "WorthIt")} sub={$t("app.screens.WorthIt.as_stated_by_the_person_who_posted_it", "As stated by the person who posted it")} /> : <Header title={$t("app.screens.WorthIt.worthit", "WorthIt")} sub={$t("app.screens.WorthIt.as_stated_by_the_person_who_posted_it", "As stated by the person who posted it")} />}
      {!p.d ? <LoadState loading={!p.err} err={p.err} onRetry={p.load} /> : <>
        <Ev motionKey="both.moment_worthit_03" kind="rise"><Card style={{ marginBottom: 12 }}>
          <Text style={T.h2}>{p.d.name}</Text>
          {p.d.facts.map(f => <Ev key={f.key} motionKey="both.moment_worthit_17" kind="slide"><View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8, marginTop: 8 }}><Text style={T.small}>{f.key}</Text><Text style={T.body}>{f.value}</Text></View></Ev>)}
          {p.d.code ? <Text style={[T.small, { marginTop: 8 }]}>{`Barcode ${p.d.code}`}</Text> : null}
          {link ? <Btn small kind="ghost" title={`Open ${link.host}`} style={{ marginTop: 12 }} onPress={() => { setNo(null); setWent(n => n + 1); Linking.openURL(link.url).catch(() => setNo('The page could not be opened.')); }} /> : null}
          {link && went ? <MomentArt motionKey="both.moment_worthit_48" trigger={went} size={28} /> : null}
          {link ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.WorthIt.you_leave_loopvib_loopvib_sells_nothing_", "You leave LoopVib. LoopVib sells nothing here and doesn’t check that page.")}</Text> : null}
          <Saying text={no} bad />
        </Card></Ev>
        <Ev motionKey="both.moment_worthit_25" kind="pop" when={inIt} trigger={inIt}><Ev motionKey="both.moment_worthit_28" kind="wobble" when={!inIt && list.length >= 3}><Btn small kind="ghost" title={inIt ? 'Take out of the comparison' : list.length >= 3 ? 'Three are being compared' : 'Compare'} disabled={!inIt && list.length >= 3} onPress={() => toggle(me, { id, name: p.d!.name })} /></Ev></Ev>
        <Ev motionKey="both.moment_worthit_26" kind="rise" when={inIt && list.length === 2} trigger={list.length}><Ev motionKey="both.moment_worthit_27" kind="pop" when={inIt && list.length === 3} trigger={list.length}>{list.length >= 2 ? <Btn small title={`Compare ${list.length}`} style={{ marginTop: 8 }} onPress={() => navigation.navigate('WorthItCompare')} /> : null}</Ev></Ev>
        {shopsOn ? <ShopPart id={id} /> : null}
        {reviewsOn ? <ReviewPart id={id} me={me} /> : null}
      </>}
    </Screen>
  );
}

function ShopPart({ id }: { id: string }) {
  const r = useFresh<{ shops: { id: string; name: string; host: string; url: string }[] }>(() => call('GET', `/posts/${id}/worthit/shops`), id); const [no, setNo] = useState<string | null>(null); const [went, setWent] = useState<string | null>(null);
  const list = (r.d?.shops ?? []).filter(s => cleanLink(s.url)?.host === s.host); if (!list.length) return r.err ? <Saying text={`Shops could not be loaded. ${r.err}`} bad /> : null;
  return (
    <Ev motionKey="both.moment_worthit_45" kind="rise" style={{ marginTop: 18 }}>
      <Text accessibilityRole="header" style={T.h3}>{$t("app.screens.WorthIt.find_in_a_shop", "Find in a shop")}</Text>
      <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.WorthIt.opens_the_shop_s_own_search_you_buy_ther", "Opens the shop’s own search. You buy there with your own account; LoopVib gets nothing for it and doesn’t know the price.")}</Text>
      {list.map(s => <React.Fragment key={s.id}>{went === s.id ? <MomentArt motionKey="both.moment_worthit_46" size={28} /> : null}<Btn small kind="ghost" title={`${s.name} (${s.host})`} style={{ marginBottom: 8 }} onPress={() => { setNo(null); setWent(s.id); Linking.openURL(s.url).catch(() => setNo('The shop could not be opened.')); }} /></React.Fragment>)}
      <Saying text={no} bad />
    </Ev>
  );
}

function ReviewPart({ id, me }: { id: string; me: string | null }) {
  const r = useFresh<Reviews>(() => call('GET', `/posts/${id}/worthit/reviews`), id); const mine = r.d?.items.find(x => x.author?.id === me);
  const [stars, setStars] = useState(0); const [low, setLow] = useState(false); const [text, setText] = useState(''); const [gifted, setGifted] = useState(false); const [busy, setBusy] = useState(false); const [said, setSaid] = useState<{ t: string; bad?: boolean } | null>(null);
  const [rep, setRep] = useState<Record<string, ReportState>>({}); const lock = useRef(false);
  const run = async (f: () => Promise<string>) => { if (lock.current) return; lock.current = true; setBusy(true); setSaid(null); try { setSaid({ t: await f() }); await r.load(); } catch (e) { setSaid({ t: words(e), bad: true }); } finally { lock.current = false; setBusy(false); } };
  return (
    <Ev motionKey="both.moment_worthit_54" kind="rise" style={{ marginTop: 18 }}>
      <Text accessibilityRole="header" style={T.h3}>{$t("app.screens.WorthIt.reviews", "Reviews")}</Text>
      {!r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <>
        <Ev motionKey="both.moment_worthit_55" kind="pop" when={r.d.avg !== null}><Ev motionKey="both.moment_worthit_56" kind="rise" when={r.d.avg === null && r.d.count > 0}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 8 }}>{r.d.avg !== null ? <ScoreRing value={r.d.avg} label={ratingLine(r.d)} /> : null}<Text style={[T.small, { flex: 1 }]}>{ratingLine(r.d)}</Text></View></Ev></Ev>
        {r.err ? <Saying text={`${r.err} What you see may be old.`} bad /> : null}
        {r.d.items.map(x => (
          <Ev key={x.id} motionKey="both.moment_worthit_62" kind="rise"><Card style={{ marginBottom: 8 }}>
            <Text style={T.body}>{`${x.rating} of 5 · ${x.author?.handle ?? ''}`}</Text>
            {x.gifted ? <Ev motionKey="both.moment_worthit_65" kind="stamp"><Text style={T.small}>{$t("app.screens.WorthIt.says_they_got_it_for_free", "Says they got it for free")}</Text></Ev> : null}
            {x.text ? <Text style={[T.body, { marginTop: 4 }]}>{x.text}</Text> : null}
            {rep[x.id] === 'sent' ? <MomentArt motionKey="both.moment_worthit_67" /> : null}
            {x.author?.id === me ? <Btn small kind="ghost" title={$t("app.screens.WorthIt.delete_my_review", "Delete my review")} disabled={busy} onPress={() => run(async () => { await call('DELETE', `/me/reviews/${x.id}`); return GONE; })} />
              : <Btn small kind="ghost" title={reportWords(rep[x.id] ?? 'idle', 'Report', 'Reported')} disabled={(rep[x.id] ?? 'idle') !== 'idle'} onPress={() => sendReport(call, `review:${x.id}`, 'Reported from WorthIt', s => setRep(o => ({ ...o, [x.id]: s })), t => setSaid({ t, bad: true }))} />}
          </Card></Ev>
        ))}
        <Text style={[T.body, { marginTop: 8 }]}>{mine ? 'Write it again (replaces yours)' : 'Your review'}</Text>
        <RateRing value={stars} onPick={n => { setLow(n < stars); setStars(n); }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n => <Ev key={n} motionKey="both.moment_worthit_57" kind="pop" when={stars === n} trigger={stars}><Chip label={`${n}`} active={stars === n} onPress={() => { setLow(n < stars); setStars(n); }} /></Ev>)}{low && stars ? <MomentArt motionKey="both.moment_worthit_58" trigger={stars} size={28} /> : null}</View></RateRing>
        {text.trim() ? <MomentArt motionKey="both.moment_worthit_59" size={28} /> : null}
        <Field label={$t("app.screens.WorthIt.what_you_found_optional", "What you found (optional)")} value={text} onChangeText={setText} maxLength={1000} multiline />
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 8 }}><Toggle value={gifted} onChange={setGifted} label={$t("app.screens.WorthIt.i_got_it_for_free", "I got it for free")} /><Text style={[T.body, { flex: 1 }]}>{$t("app.screens.WorthIt.i_got_it_for_free", "I got it for free")}</Text></View>
        {said?.t === SENT ? <MomentArt motionKey="both.moment_worthit_60" trigger={said} /> : said?.t === REDONE ? <MomentArt motionKey="both.moment_worthit_63" trigger={said} /> : null}<Ev motionKey="both.moment_worthit_60" kind="rise" when={said?.t === SENT} trigger={said}><Ev motionKey="both.moment_worthit_64" kind="slide" when={said?.t === GONE} trigger={said}><Saying text={said?.t ?? null} bad={said?.bad} /></Ev></Ev>
        <Btn title={busy ? 'Working…' : 'Post review'} disabled={busy || !stars} onPress={() => run(async () => { await call('POST', `/posts/${id}/worthit/reviews`, { rating: stars, text: text.trim(), gifted }); setStars(0); setText(''); setGifted(false); return mine ? REDONE : SENT; })} />
      </>}
    </Ev>
  );
}

export function WorthItCompare({ navigation }: any) {
  const me = useSession(s => s.activeId); const list = useCompare(s => chosenOf(s, me)); const key = list.map(x => x.id).join();
  const r = useFresh<{ id: string; p: Product | null }[]>(() => Promise.all(list.map(x => call<Product>('GET', `/posts/${x.id}/worthit`).then(p => ({ id: x.id, p }), (e: any) => { if (e?.status === 404) return { id: x.id, p: null }; throw e; }))), key);
  const best = useConfig(s => s.cfg.features['glow.worthitBest'] === true);      // worthitBest (OFF): choose what matters and see which one fits best
  const [want, setWant] = useState<Want[]>([]); const there = (r.d ?? []).filter(x => x.p); const items = there.map(x => toItem(x.id, x.p!)); const keys = shared(items);
  const live = want.filter(w => keys.includes(w.key)); const pick = bestPick(items, live);
  const keysAll = [...new Set(there.flatMap(x => x.p!.facts.map(f => f.key)))];
  const turn = (k: string) => setWant(o => { const w = o.find(x => x.key === k); return !w ? [...o, { key: k, better: 'more' }] : w.better === 'more' ? o.map(x => (x.key === k ? { key: k, better: 'less' } : x)) : o.filter(x => x.key !== k); });
  return (
    <Screen>
      <Header title={$t("app.screens.WorthIt.compare", "Compare")} sub={$t("app.screens.WorthIt.by_what_the_posters_stated_nobody_checke", "By what the posters stated. Nobody checked it.")} />
      {list.length < 2 ? <Text style={T.body}>{NO_BEST.few}</Text> : !r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <>
        {there.length < r.d.length ? <Saying text="One of them can’t be seen any more, so it isn’t compared." /> : null}
        {there.map(x => <Ev key={x.id} motionKey="both.moment_worthit_29" kind="rise"><Card style={{ marginBottom: 10 }}>
          <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} accessibilityRole="button" onPress={() => navigation.navigate('WorthIt', { id: x.id })}><Text style={T.h3}>{x.p!.name}</Text></Pressable>
          {keysAll.map(k => { const f = x.p!.facts.find(y => y.key === k); return <View key={k} style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8, marginTop: 6 }}><Text style={T.small}>{k}</Text>{f ? <Ev motionKey={there.length > 1 && there.every(y => y.p!.facts.find(z => z.key === k)?.value === f.value) ? 'both.moment_worthit_32' : 'both.moment_worthit_31'} kind="slide"><Text style={T.body}>{f.value}</Text></Ev> : <Ev motionKey="both.moment_worthit_33" kind="shimmer"><Text style={T.body}>{$t("app.screens.WorthIt.not_stated", "not stated")}</Text></Ev>}</View>; })}
        </Card></Ev>)}
        {best ? <>
        <Text accessibilityRole="header" style={T.h3}>{$t("app.screens.WorthIt.what_matters_to_you", "What matters to you")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{keys.map(k => { const w = live.find(x => x.key === k); return <Ev key={k} motionKey="both.moment_worthit_38" kind="pop" when={!!w} trigger={w?.better}><Ev motionKey="both.moment_worthit_39" kind="slide" when={!w} trigger={!!w}><Chip label={w ? `${k}: ${w.better}` : k} active={!!w} onPress={() => turn(k)} /></Ev></Ev>; })}</View>
        {!keys.length ? <Text style={T.small}>{$t("app.screens.WorthIt.they_state_no_fact_as_a_number_in_the_sa", "They state no fact as a number in the same unit, so none can be called best.")}</Text>
          : <Ev motionKey="both.moment_worthit_41" kind="stamp" when={!!pick.best} trigger={pick.best?.id}><Ev motionKey="both.moment_worthit_43" kind="wobble" when={!pick.best && live.length > 0} trigger={pick.best ? null : pick.reason}><Card>{pick.best ? <MomentArt motionKey="both.moment_worthit_41" trigger={pick.best.id} /> : null}<Text style={T.h3}>{pick.best ? `Best for what you chose: ${pick.best.name}` : NO_BEST[pick.reason]}</Text>{pick.best ? pick.why.map(w => <Ev key={w} motionKey="both.moment_worthit_42" kind="rise"><Text style={T.small}>{w}</Text></Ev>) : null}</Card></Ev></Ev>}
        </> : null}
      </>}
    </Screen>
  );
}

export function WorthItEdit({ route, navigation }: any) {
  const id = String(route?.params?.id ?? '');
  const r = useFresh<{ p: Product | null }>(() => call<Product>('GET', `/posts/${id}/worthit`).then(p => ({ p }), (e: any) => { if (e?.status === 404) return { p: null }; throw e; }), id);
  return <Screen><Header title={$t("app.screens.WorthIt.the_product_in_this_post", "The product in this post")} sub={$t("app.screens.WorthIt.what_you_state_here_is_shown_as_yours", "What you state here is shown as yours")} />{r.d ? <EditForm key={id} id={id} p={r.d.p} navigation={navigation} /> : <LoadState loading={!r.err} err={r.err} onRetry={r.load} />}</Screen>;
}
function EditForm({ id, p, navigation }: { id: string; p: Product | null; navigation: any }) {
  const [name, setName] = useState(p?.name ?? ''); const [url, setUrl] = useState(p?.url ?? ''); const [code, setCode] = useState(p?.code ?? ''); const [facts, setFacts] = useState(p?.facts ?? []);
  const [busy, setBusy] = useState(false); const [no, setNo] = useState<string | null>(null); const [sure, setSure] = useState(false); const lock = useRef(false);
  const run = async (f: () => Promise<unknown>) => { if (lock.current) return; lock.current = true; setBusy(true); setNo(null); try { await f(); navigation.goBack(); } catch (e) { setNo(words(e)); } finally { lock.current = false; setBusy(false); } };
  const save = () => {
    if (name.trim().length < 2) return setNo('Enter the product’s name'); if (url.trim() && !cleanLink(url)) return setNo(BAD_LINK); if (code.trim() && !barcode(code)) return setNo(BAD_CODE);
    run(() => call('PUT', `/posts/${id}/worthit`, { name: name.trim(), url: url.trim() || null, code: code.trim() || null, facts: facts.filter(f => f.key.trim() && f.value.trim()) }));
  };
  const put = (i: number, x: Partial<{ key: string; value: string }>) => setFacts(o => o.map((f, j) => (j === i ? { ...f, ...x } : f)));
  return <>
    <Field label={$t("app.screens.WorthIt.name", "Name")} value={name} onChangeText={setName} maxLength={120} />
    {name.trim().length > 1 ? <MomentArt motionKey="both.moment_worthit_06" size={28} /> : null}
    <Field label={$t("app.screens.WorthIt.link_to_the_product_page_optional", "Link to the product page (optional)")} value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={500} />
    {cleanLink(url) ? <MomentArt motionKey="both.moment_worthit_04" size={28} /> : null}
    <Field label={$t("app.screens.WorthIt.barcode_optional", "Barcode (optional)")} value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={20} />
    {barcode(code) ? <MomentArt motionKey="both.moment_worthit_08" size={28} /> : null}
    {facts.map((f, i) => <View key={i}><Field label={`Fact ${i + 1}`} value={f.key} onChangeText={v => put(i, { key: v })} maxLength={24} placeholder={$t("app.screens.WorthIt.battery", "Battery")} /><Field label={$t("app.screens.WorthIt.its_value", "Its value")} value={f.value} onChangeText={v => put(i, { value: v })} maxLength={60} placeholder="5000 mAh" /><Btn small kind="ghost" title={`Remove fact ${i + 1}`} onPress={() => setFacts(o => o.filter((_, j) => j !== i))} /></View>)}
    {facts.length < 12 ? <Btn small kind="ghost" title={$t("app.screens.WorthIt.add_a_fact", "Add a fact")} onPress={() => setFacts(o => [...o, { key: '', value: '' }])} /> : null}
    {p && (name.trim() !== p.name || url.trim() !== (p.url ?? '') || code.trim() !== (p.code ?? '')) ? <MomentArt motionKey="both.moment_worthit_69" size={28} /> : null}
    {p ? <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.WorthIt.if_you_change_the_name_the_link_or_the_b", "If you change the name, the link or the barcode, earlier reviews are no longer shown: they were about what it was.")}</Text> : null}
    <Ev motionKey="both.moment_worthit_05" kind="wobble" when={no === BAD_LINK} trigger={no}><Ev motionKey="both.moment_worthit_09" kind="wobble" when={no === BAD_CODE} trigger={no}><Saying text={no} bad /></Ev></Ev>
    <Btn title={busy ? 'Working…' : 'Save'} disabled={busy} style={{ marginTop: 12 }} onPress={save} />
    {p ? <Btn small kind="ghost" title={sure ? 'Yes, remove the product' : 'Remove the product from this post'} disabled={busy} style={{ marginTop: 10 }} onPress={() => (sure ? run(() => call('DELETE', `/posts/${id}/worthit`)) : setSure(true))} /> : null}
  </>;
}
