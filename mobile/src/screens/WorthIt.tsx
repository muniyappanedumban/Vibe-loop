// WorthIt: a product as the poster stated it, its reviews, and a comparison of two or three. It only shows: people buy elsewhere, with their own account.
import React, { useCallback, useRef, useState } from 'react';
import { Linking, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadState, Toggle } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { sendReport, ReportState, reportWords } from '../lib/report';
import { barcode, bestPick, cleanLink, Want } from '../lib/worthitRules';
import { chosenOf, NO_BEST, Product, ratingLine, Reviews, shared, toItem, useCompare } from '../lib/worthitApp';

const words = (e: any) => e?.message || 'That did not work. Please try again.';
/** Loads again when the screen is shown; an older answer never replaces a newer one, and leaving drops it. */
function useFresh<X>(get: () => Promise<X>, key: string) {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const turn = useRef(0); const g = useRef(get); g.current = get;
  const load = useCallback(async () => { const t = ++turn.current; setErr(null); try { const v = await g.current(); if (t === turn.current) setD(v); } catch (e) { if (t === turn.current) setErr(words(e)); } }, [key]);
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
  const [no, setNo] = useState<string | null>(null); const inIt = list.some(x => x.id === id); const link = p.d?.url ? cleanLink(p.d.url) : null;
  return (
    <Screen>
      <Header title="WorthIt" sub="As stated by the person who posted it" />
      {!p.d ? <LoadState loading={!p.err} err={p.err} onRetry={p.load} /> : <>
        <Card style={{ marginBottom: 12 }}>
          <Text style={T.h2}>{p.d.name}</Text>
          {p.d.facts.map(f => <View key={f.key} style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8, marginTop: 8 }}><Text style={T.small}>{f.key}</Text><Text style={T.body}>{f.value}</Text></View>)}
          {p.d.code ? <Text style={[T.small, { marginTop: 8 }]}>{`Barcode ${p.d.code}`}</Text> : null}
          {link ? <Btn small kind="ghost" title={`Open ${link.host}`} style={{ marginTop: 12 }} onPress={() => { setNo(null); Linking.openURL(link.url).catch(() => setNo('The page could not be opened.')); }} /> : null}
          {link ? <Text style={[T.small, { marginTop: 6 }]}>You leave VibeLoop. VibeLoop sells nothing here and doesn’t check that page.</Text> : null}
          <Saying text={no} bad />
        </Card>
        <Btn small kind="ghost" title={inIt ? 'Take out of the comparison' : list.length >= 3 ? 'Three are being compared' : 'Compare'} disabled={!inIt && list.length >= 3} onPress={() => toggle(me, { id, name: p.d!.name })} />
        {list.length >= 2 ? <Btn small title={`Compare ${list.length}`} style={{ marginTop: 8 }} onPress={() => navigation.navigate('WorthItCompare')} /> : null}
        {shopsOn ? <ShopPart id={id} /> : null}
        {reviewsOn ? <ReviewPart id={id} me={me} /> : null}
      </>}
    </Screen>
  );
}

function ShopPart({ id }: { id: string }) {
  const r = useFresh<{ shops: { id: string; name: string; host: string; url: string }[] }>(() => call('GET', `/posts/${id}/worthit/shops`), id); const [no, setNo] = useState<string | null>(null);
  const list = (r.d?.shops ?? []).filter(s => cleanLink(s.url)?.host === s.host); if (!list.length) return r.err ? <Saying text={`Shops could not be loaded. ${r.err}`} bad /> : null;
  return (
    <View style={{ marginTop: 18 }}>
      <Text accessibilityRole="header" style={T.h3}>Find in a shop</Text>
      <Text style={[T.small, { marginBottom: 8 }]}>Opens the shop’s own search. You buy there with your own account; VibeLoop gets nothing for it and doesn’t know the price.</Text>
      {list.map(s => <Btn key={s.id} small kind="ghost" title={`${s.name} (${s.host})`} style={{ marginBottom: 8 }} onPress={() => { setNo(null); Linking.openURL(s.url).catch(() => setNo('The shop could not be opened.')); }} />)}
      <Saying text={no} bad />
    </View>
  );
}

function ReviewPart({ id, me }: { id: string; me: string | null }) {
  const r = useFresh<Reviews>(() => call('GET', `/posts/${id}/worthit/reviews`), id); const mine = r.d?.items.find(x => x.author?.id === me);
  const [stars, setStars] = useState(0); const [text, setText] = useState(''); const [gifted, setGifted] = useState(false); const [busy, setBusy] = useState(false); const [said, setSaid] = useState<{ t: string; bad?: boolean } | null>(null);
  const [rep, setRep] = useState<Record<string, ReportState>>({}); const lock = useRef(false);
  const run = async (f: () => Promise<string>) => { if (lock.current) return; lock.current = true; setBusy(true); setSaid(null); try { setSaid({ t: await f() }); await r.load(); } catch (e) { setSaid({ t: words(e), bad: true }); } finally { lock.current = false; setBusy(false); } };
  return (
    <View style={{ marginTop: 18 }}>
      <Text accessibilityRole="header" style={T.h3}>Reviews</Text>
      {!r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <>
        <Text style={[T.small, { marginBottom: 8 }]}>{ratingLine(r.d)}</Text>
        {r.err ? <Saying text={`${r.err} What you see may be old.`} bad /> : null}
        {r.d.items.map(x => (
          <Card key={x.id} style={{ marginBottom: 8 }}>
            <Text style={T.body}>{`${x.rating} of 5 · ${x.author?.handle ?? ''}`}</Text>
            {x.gifted ? <Text style={T.small}>Says they got it for free</Text> : null}
            {x.text ? <Text style={[T.body, { marginTop: 4 }]}>{x.text}</Text> : null}
            {x.author?.id === me ? <Btn small kind="ghost" title="Delete my review" disabled={busy} onPress={() => run(async () => { await call('DELETE', `/me/reviews/${x.id}`); return 'Deleted'; })} />
              : <Btn small kind="ghost" title={reportWords(rep[x.id] ?? 'idle', 'Report', 'Reported')} disabled={(rep[x.id] ?? 'idle') !== 'idle'} onPress={() => sendReport(call, `review:${x.id}`, 'Reported from WorthIt', s => setRep(o => ({ ...o, [x.id]: s })), t => setSaid({ t, bad: true }))} />}
          </Card>
        ))}
        <Text style={[T.body, { marginTop: 8 }]}>{mine ? 'Write it again (replaces yours)' : 'Your review'}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={`${n}`} active={stars === n} onPress={() => setStars(n)} />)}</View>
        <Field label="What you found (optional)" value={text} onChangeText={setText} maxLength={1000} multiline />
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 8 }}><Toggle value={gifted} onChange={setGifted} label="I got it for free" /><Text style={[T.body, { flex: 1 }]}>I got it for free</Text></View>
        <Saying text={said?.t ?? null} bad={said?.bad} />
        <Btn title={busy ? 'Working…' : 'Post review'} disabled={busy || !stars} onPress={() => run(async () => { await call('POST', `/posts/${id}/worthit/reviews`, { rating: stars, text: text.trim(), gifted }); setStars(0); setText(''); setGifted(false); return 'Your review is posted'; })} />
      </>}
    </View>
  );
}

export function WorthItCompare({ navigation }: any) {
  const me = useSession(s => s.activeId); const list = useCompare(s => chosenOf(s, me)); const key = list.map(x => x.id).join();
  const r = useFresh<{ id: string; p: Product | null }[]>(() => Promise.all(list.map(x => call<Product>('GET', `/posts/${x.id}/worthit`).then(p => ({ id: x.id, p }), (e: any) => { if (e?.status === 404) return { id: x.id, p: null }; throw e; }))), key);
  const [want, setWant] = useState<Want[]>([]); const there = (r.d ?? []).filter(x => x.p); const items = there.map(x => toItem(x.id, x.p!)); const keys = shared(items);
  const live = want.filter(w => keys.includes(w.key)); const pick = bestPick(items, live);
  const keysAll = [...new Set(there.flatMap(x => x.p!.facts.map(f => f.key)))];
  const turn = (k: string) => setWant(o => { const w = o.find(x => x.key === k); return !w ? [...o, { key: k, better: 'more' }] : w.better === 'more' ? o.map(x => (x.key === k ? { key: k, better: 'less' } : x)) : o.filter(x => x.key !== k); });
  return (
    <Screen>
      <Header title="Compare" sub="By what the posters stated. Nobody checked it." />
      {list.length < 2 ? <Text style={T.body}>{NO_BEST.few}</Text> : !r.d ? <LoadState loading={!r.err} err={r.err} onRetry={r.load} /> : <>
        {there.length < r.d.length ? <Saying text="One of them can’t be seen any more, so it isn’t compared." /> : null}
        {there.map(x => <Card key={x.id} style={{ marginBottom: 10 }}>
          <Pressable accessibilityRole="button" onPress={() => navigation.navigate('WorthIt', { id: x.id })}><Text style={T.h3}>{x.p!.name}</Text></Pressable>
          {keysAll.map(k => { const f = x.p!.facts.find(y => y.key === k); return <View key={k} style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8, marginTop: 6 }}><Text style={T.small}>{k}</Text><Text style={T.body}>{f ? f.value : 'not stated'}</Text></View>; })}
        </Card>)}
        <Text accessibilityRole="header" style={T.h3}>What matters to you</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{keys.map(k => { const w = live.find(x => x.key === k); return <Chip key={k} label={w ? `${k}: ${w.better}` : k} active={!!w} onPress={() => turn(k)} />; })}</View>
        {!keys.length ? <Text style={T.small}>They state no fact as a number in the same unit, so none can be called best.</Text>
          : <Card><Text style={T.h3}>{pick.best ? `Best for what you chose: ${pick.best.name}` : NO_BEST[pick.reason]}</Text>{pick.best ? pick.why.map(w => <Text key={w} style={T.small}>{w}</Text>) : null}</Card>}
      </>}
    </Screen>
  );
}

export function WorthItEdit({ route, navigation }: any) {
  const id = String(route?.params?.id ?? '');
  const r = useFresh<{ p: Product | null }>(() => call<Product>('GET', `/posts/${id}/worthit`).then(p => ({ p }), (e: any) => { if (e?.status === 404) return { p: null }; throw e; }), id);
  return <Screen><Header title="The product in this Drop" sub="What you state here is shown as yours" />{r.d ? <EditForm key={id} id={id} p={r.d.p} navigation={navigation} /> : <LoadState loading={!r.err} err={r.err} onRetry={r.load} />}</Screen>;
}
function EditForm({ id, p, navigation }: { id: string; p: Product | null; navigation: any }) {
  const [name, setName] = useState(p?.name ?? ''); const [url, setUrl] = useState(p?.url ?? ''); const [code, setCode] = useState(p?.code ?? ''); const [facts, setFacts] = useState(p?.facts ?? []);
  const [busy, setBusy] = useState(false); const [no, setNo] = useState<string | null>(null); const [sure, setSure] = useState(false); const lock = useRef(false);
  const run = async (f: () => Promise<unknown>) => { if (lock.current) return; lock.current = true; setBusy(true); setNo(null); try { await f(); navigation.goBack(); } catch (e) { setNo(words(e)); } finally { lock.current = false; setBusy(false); } };
  const save = () => {
    if (name.trim().length < 2) return setNo('Enter the product’s name'); if (url.trim() && !cleanLink(url)) return setNo('Enter a full https link to the product page'); if (code.trim() && !barcode(code)) return setNo('That barcode doesn’t add up. Please check the digits');
    run(() => call('PUT', `/posts/${id}/worthit`, { name: name.trim(), url: url.trim() || null, code: code.trim() || null, facts: facts.filter(f => f.key.trim() && f.value.trim()) }));
  };
  const put = (i: number, x: Partial<{ key: string; value: string }>) => setFacts(o => o.map((f, j) => (j === i ? { ...f, ...x } : f)));
  return <>
    <Field label="Name" value={name} onChangeText={setName} maxLength={120} />
    <Field label="Link to the product page (optional)" value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={500} />
    <Field label="Barcode (optional)" value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={20} />
    {facts.map((f, i) => <View key={i}><Field label={`Fact ${i + 1}`} value={f.key} onChangeText={v => put(i, { key: v })} maxLength={24} placeholder="Battery" /><Field label="Its value" value={f.value} onChangeText={v => put(i, { value: v })} maxLength={60} placeholder="5000 mAh" /><Btn small kind="ghost" title={`Remove fact ${i + 1}`} onPress={() => setFacts(o => o.filter((_, j) => j !== i))} /></View>)}
    {facts.length < 12 ? <Btn small kind="ghost" title="Add a fact" onPress={() => setFacts(o => [...o, { key: '', value: '' }])} /> : null}
    {p ? <Text style={[T.small, { marginTop: 10 }]}>If you change the name, the link or the barcode, earlier reviews are no longer shown: they were about what it was.</Text> : null}
    <Saying text={no} bad />
    <Btn title={busy ? 'Working…' : 'Save'} disabled={busy} style={{ marginTop: 12 }} onPress={save} />
    {p ? <Btn small kind="ghost" title={sure ? 'Yes, remove the product' : 'Remove the product from this Drop'} disabled={busy} style={{ marginTop: 10 }} onPress={() => (sure ? run(() => call('DELETE', `/posts/${id}/worthit`)) : setSure(true))} /> : null}
  </>;
}
