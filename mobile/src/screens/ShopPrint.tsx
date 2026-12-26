// Printing and Xerox at a store (server: backend/app/shop_print.py; switches shop + shopPrint, OFF). Nothing is paid here: the store is paid at the counter.
// ShopPrint: choose a store, then the file, paper and price. ShopPrints: the customer's jobs, or a store's (storeId). ShopPrintPrices: the store's own price list.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, Platform, Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, ToggleRow, useToast } from '../components/UI';
import { AskCode, ShowCode } from '../components/ShopCode';
import { call, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { paiseOf } from '../lib/chatToolRules';
import { rupeesOf } from '../lib/bizShopRules';
import { uploadMedia } from '../lib/uploads';
import { bindingsOf, coloursOf, jobsOf, onceKey, papersOf, PRICE_KEYS, type JobKind, type Paper, type PriceKey, type Prices } from '../lib/shopPrintRules';
import { dateTime } from '../lib/locale';

const K = 'app.screens.ShopPrint.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const rs = (p: number) => rupeesOf(p) ?? '₹0';
const when = (ms: number) => dateTime(new Date(ms), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const pagesWord = (n: number) => (n === 1 ? $t(K + 'page1', '1 page') : $t(K + 'pages', '{n} pages').replace('{n}', String(n)));
const jobWord = (j: JobKind) => ({ print: $t(K + 'print', 'Print'), copy: $t(K + 'copy', 'Copy'), scan: $t(K + 'scan', 'Scan'), photo: $t(K + 'photo', 'Photo print') })[j];
const stateWord = (s: string) => ({ asked: $t(K + 's_asked', 'Sent'), accepted: $t(K + 's_accepted', 'Accepted'), printed: $t(K + 's_printed', 'Ready to collect'), collected: $t(K + 's_collected', 'Collected'), refused: $t(K + 's_refused', 'Refused'), cancelled: $t(K + 's_cancelled', 'Called off') } as Record<string, string>)[s] ?? s;
const Wrap = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{children}</View>;
const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.sm, marginBottom: S.xs }]} accessibilityRole="header">{children}</Text>;
type Line = { title: string; qty: number; price: number };
const Bill = ({ lines, total }: { lines: Line[]; total: number }) => <>{lines.map((l, i) => <Row key={i} title={l.title} sub={`${l.qty} × ${rs(l.price)}`} right={<Text style={T.body}>{rs(l.qty * l.price)}</Text>} />)}
  <Row title={$t(K + 'total', 'You pay at the store')} right={<Text style={T.h3}>{rs(total)}</Text>} /></>;

type Found = { id: string; name: string; town: string; from: number | null };
type Offer = { store: { id: string; name: string }; mine: boolean; on: boolean; prices: Prices; keepDays: number };
/** A customer: the store, the file, the paper, the price, and Order. */
export function ShopPrint({ navigation, route }: any) {
  const shop = useSwitch('shop'); const part = useSwitch('shopPrint'); const on = shop && part; const { toast, show } = useToast(); const title = $t(K + 'title', 'Print and Xerox');
  const [sid, setSid] = useState<string | null>(route?.params?.storeId ?? null); const [q, setQ] = useState(''); const [found, setFound] = useState<Found[] | null>(null); const [o, setO] = useState<Offer | null>(null); const [err, setErr] = useState<string | null>(null);
  const [job, setJob] = useState<JobKind>('print'); const [paper, setPaper] = useState<Paper>('a4'); const [colour, setColour] = useState(false); const [both, setBoth] = useState(false); const [copies, setCopies] = useState(1); const [pages, setPages] = useState('1');
  const [binding, setBinding] = useState<'spiral' | 'staple' | null>(null); const [cover, setCover] = useState(false); const [note, setNote] = useState(''); const [file, setFile] = useState<{ url: string; name: string } | null>(null);
  const [price, setPrice] = useState<{ pages: number[]; lines: Line[]; total: number } | null>(null); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const key = useRef(onceKey());
  const load = useCallback(() => { if (!sid || !on) return; setErr(null); call<Offer>('GET', `/shop/stores/${encodeURIComponent(sid)}/print`).then(x => { const j = jobsOf(x.prices)[0] ?? 'print'; const p = papersOf(x.prices)[0] ?? 'a4'; setJob(j); setPaper(p); setColour(coloursOf(x.prices, p)[0] ?? false); setO(x); }).catch(e => setErr(failed(e))); }, [sid, on]);
  useEffect(load, [load]);
  const paperJob = job === 'copy' || job === 'scan'; const flat = job === 'scan' || job === 'photo'; const n = Number(pages) || 0; const ready = !!o && (paperJob ? n >= 1 && n <= 1000 : !!file);
  const body = () => ({ job, paper, binding: job === 'scan' ? null : binding, cover: job === 'scan' ? false : cover, note: note.trim(), files: [{ media: paperJob ? null : file?.url, pages: paperJob ? n : 1, copies, colour: flat ? false : colour, sides: both && !flat ? 'both' : 'one' }] });
  const ask = ready ? JSON.stringify({ ...body(), note: '' }) : '';
  useEffect(() => { setPrice(null); setWhy(''); if (!ask || !sid) return; let live = true; const t = setTimeout(() => call<any>('POST', `/shop/stores/${encodeURIComponent(sid)}/print/quote`, JSON.parse(ask)).then(r => { if (live) setPrice(r); }).catch(e => { if (live) setWhy(failed(e)); }), 350); return () => { live = false; clearTimeout(t); }; }, [ask, sid]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  const pick = () => run(async () => { const r = await DocumentPicker.getDocumentAsync({ type: job === 'photo' ? ['image/jpeg', 'image/png'] : ['application/pdf', 'image/jpeg', 'image/png'], copyToCacheDirectory: true }); const a = r.assets?.[0]; if (r.canceled || !a) return; const up = await uploadMedia(a.uri, a.mimeType ?? 'application/pdf', a.name); setFile({ url: up.url, name: a.name }); });
  const send = () => run(async () => { const r = await call<{ id: string }>('POST', `/shop/stores/${encodeURIComponent(sid!)}/prints`, { ...body(), key: key.current, total: price!.total }); key.current = onceKey(); navigation.replace('ShopPrints', { id: r.id }); });
  const look = () => run(async () => setFound((await call<{ items: Found[] }>('GET', `/shop/print/stores?q=${encodeURIComponent(q.trim())}`)).items));
  if (!on) return <Screen><Header title={title} /><Text style={T.small}>{$t(K + 'off', 'Printing isn’t open here now.')}</Text><Btn small kind="ghost" title={$t(K + 'mine', 'My print jobs')} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => navigation.navigate('ShopPrints')} /></Screen>;
  if (!sid) return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'sub', 'Send a file, collect the pages')} />
    <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'where', 'Your town or PIN code')} value={q} onChangeText={setQ} maxLength={60} onSubmitEditing={look} returnKeyType="search" /><Btn small title={$t(K + 'find', 'Find a store')} disabled={busy || q.trim().length < 2} onPress={look} style={{ alignSelf: 'flex-start' }} /></Card>
    {found && !found.length ? <Text style={T.small}>{$t(K + 'no_store', 'No store prints there yet. Try another town or PIN code.')}</Text> : null}
    {found?.map(f => <Card key={f.id} style={{ marginBottom: S.sm }} onPress={() => setSid(f.id)}><Row icon="shop" title={f.name} sub={[f.town, f.from === null ? '' : $t(K + 'from', 'from {p} a page').replace('{p}', rs(f.from))].filter(Boolean).join(', ')} /></Card>)}
    <Btn small kind="ghost" title={$t(K + 'mine', 'My print jobs')} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => navigation.navigate('ShopPrints')} /></Screen>{toast}</View>;
  if (!o) return <Screen><Header title={title} /><LoadState loading={!err} err={err ?? undefined} onRetry={load} /></Screen>;
  const p = o.prices; const papers = papersOf(p); const colours = coloursOf(p, paper); const binds = bindingsOf(p); const jobs = jobsOf(p);
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={o.store.name} />
    <Wrap>{jobs.map(j => <Chip key={j} label={jobWord(j)} active={j === job} onPress={() => { setJob(j); setFile(null); }} />)}</Wrap>
    <Card style={{ marginBottom: S.md }}>{paperJob ? <><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'bring', 'Bring the paper to the store.')}</Text><Field label={$t(K + 'how_many', 'How many pages?')} value={pages} keyboardType="number-pad" maxLength={4} onChangeText={v => setPages(v.replace(/\D/g, ''))} /></>
      : file ? <Row icon="book" title={file.name} sub={price ? pagesWord(price.pages[0]) : $t(K + 'only_store', 'Only this store can open it')} right={<Btn small kind="ghost" title={$t(K + 'change', 'Change')} disabled={busy} onPress={pick} />} />
      : <><Btn title={busy ? $t(K + 'adding', 'Adding…') : $t(K + 'add', 'Add a file')} disabled={busy} onPress={pick} /><Text style={[T.small, { marginTop: S.sm }]}>{job === 'photo' ? $t(K + 'kinds_photo', 'JPG or PNG') : $t(K + 'kinds', 'PDF, JPG or PNG. Only this store can open it.')}</Text></>}</Card>
    {!flat ? <>{papers.length > 1 ? <><Head>{$t(K + 'paper', 'Paper')}</Head><Wrap>{papers.map(x => <Chip key={x} label={x.toUpperCase()} active={x === paper} onPress={() => { setPaper(x); const c = coloursOf(p, x); if (!c.includes(colour)) setColour(c[0]); }} />)}</Wrap></> : null}
      {colours.length > 1 ? <><Head>{$t(K + 'colour', 'Colour')}</Head><Wrap>{colours.map(c => <Chip key={String(c)} label={c ? $t(K + 'in_colour', 'Colour') : $t(K + 'black', 'Black')} active={c === colour} onPress={() => setColour(c)} />)}</Wrap></> : null}
      <Head>{$t(K + 'sides', 'Sides')}</Head><Wrap><Chip label={$t(K + 'one', 'One')} active={!both} onPress={() => setBoth(false)} /><Chip label={$t(K + 'both', 'Both')} active={both} onPress={() => setBoth(true)} /></Wrap></> : null}
    <Head>{$t(K + 'copies', 'Copies')}</Head><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}><Btn small kind="ghost" title={$t(K + 'less', 'One less')} disabled={copies <= 1} onPress={() => setCopies(copies - 1)} /><Text style={T.h3} accessibilityLiveRegion="polite">{copies}</Text><Btn small kind="ghost" title={$t(K + 'more', 'One more')} disabled={copies >= 200} onPress={() => setCopies(copies + 1)} /></View>
    {job !== 'scan' && binds.length ? <><Head>{$t(K + 'binding', 'Binding')}</Head><Wrap><Chip label={$t(K + 'no_bind', 'None')} active={!binding} onPress={() => setBinding(null)} />{binds.map(x => <Chip key={x} label={x === 'spiral' ? $t(K + 'spiral', 'Spiral') : $t(K + 'staple', 'Stapled')} active={x === binding} onPress={() => setBinding(x)} />)}</Wrap></> : null}
    {job !== 'scan' && p.cover !== null ? <ToggleRow label={$t(K + 'cover', 'Plastic cover')} value={cover} onChange={setCover} /> : null}
    <Field label={$t(K + 'note', 'A note for the store (optional)')} value={note} onChangeText={setNote} maxLength={300} multiline />
    {price ? <Card style={{ marginVertical: S.md }}><Bill lines={price.lines} total={price.total} /></Card> : why ? <Text style={[T.small, { marginVertical: S.md }]}>{why}</Text> : null}
    <Btn title={$t(K + 'order', 'Order')} disabled={busy || !price} onPress={send} />
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'gone', 'Your file is deleted after you collect, or after {n} days.').replace('{n}', String(o.keepDays))}</Text>
  </Screen>{toast}</View>;
}

type Job = { id: string; side: 'mine' | 'store'; store: { id: string; name: string; address: string }; with: string | null; job: JobKind; state: string; why: string | null; at: number; lines: Line[]; total: number; note: string; files: { name?: string; pages: number; copies: number }[]; filesGone: number | null; code: string | null; moves: string[]; canOpen: boolean };
/** The customer's print jobs; with storeId, the jobs of that store. */
export function ShopPrints({ navigation, route }: any) {
  const storeId: string | undefined = route?.params?.storeId; const first: string | undefined = route?.params?.id; const { toast, show } = useToast(); const [d, setD] = useState<{ items: Job[]; more: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(first ?? null); const [saying, setSaying] = useState<{ id: string; step: string } | null>(null); const [why, setWhy] = useState('');
  const path = storeId ? `/shop/prints?side=store&storeId=${encodeURIComponent(storeId)}` : '/shop/prints';
  const load = useCallback(async () => { setErr(null); try { const r = await call<{ items: Job[]; more: boolean }>('GET', path);
    if (first && !r.items.some(x => x.id === first)) r.items = [await call<Job>('GET', `/shop/prints/${encodeURIComponent(first)}`), ...r.items]; setD(r); } catch (e) { setErr(failed(e)); } }, [path, first]);
  useEffect(() => { load(); return navigation?.addListener?.('focus', load); }, [load, navigation]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  const put = (j: Job) => setD(x => x && { ...x, items: x.items.map(y => (y.id === j.id ? j : y)) });
  const go = (id: string, step: string, body: object = {}) => run(async () => { put(await call<Job>('POST', `/shop/prints/${id}/${step}`, body)); setSaying(null); setWhy(''); });
  const openFile = (id: string, n: number) => run(async () => { const tab: any = Platform.OS === 'web' ? (globalThis as any).open?.('', '_blank') : null;      // a browser only lets a page open in the tap itself
    try { const r = await call<{ url: string }>('POST', `/shop/prints/${id}/open?n=${n}`); const u = useSession.getState().apiUrl + r.url; if (tab) tab.location.href = u; else await Linking.openURL(u); } catch (e) { tab?.close?.(); throw e; } });
  const older = () => run(async () => { const r = await call<{ items: Job[]; more: boolean }>('GET', `${path}${storeId ? '&' : '?'}before=${d!.items[d!.items.length - 1].at}`); setD({ items: [...d!.items, ...r.items], more: r.more }); });
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={storeId ? $t(K + 'store_title', 'Print jobs') : $t(K + 'mine', 'My print jobs')} sub={storeId ? d?.items[0]?.store.name : undefined} />
    {storeId ? <Btn small kind="ghost" title={$t(K + 'my_prices', 'My price list')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => navigation.navigate('ShopPrintPrices', { storeId })} /> : null}
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : !d.items.length ? <Text style={T.small}>{$t(K + 'none', 'No print jobs yet.')}</Text> : null}
    {d?.items.map(j => <Card key={j.id} style={{ marginBottom: S.md }}>
      <Row title={j.side === 'store' ? j.with ?? $t(K + 'left', 'Someone who left') : j.store.name} sub={`${jobWord(j.job)}, ${pagesWord(j.files.reduce((a, f) => a + f.pages, 0))}, ${when(j.at)}`} right={<Text style={[T.small, { fontWeight: '700' }]}>{stateWord(j.state)}</Text>} onPress={() => setOpen(open === j.id ? null : j.id)} />
      {j.why ? <Text style={T.body}>{j.why}</Text> : null}
      {j.code ? <><ShowCode code={j.code} /><Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'show_it', 'Show this code at the store. Your file is deleted after you collect.')}</Text></> : null}
      {open === j.id ? <><Bill lines={j.lines} total={j.total} />{j.note ? <Text style={T.body}>{j.note}</Text> : null}{j.side === 'mine' && j.store.address ? <Text style={T.small}>{j.store.address}</Text> : null}
        {j.filesGone && (j.job === 'print' || j.job === 'photo') ? <Text style={T.small}>{$t(K + 'deleted', 'The file is deleted.')}</Text> : null}</> : null}
      {j.canOpen ? <Wrap>{j.files.map((f, n) => <Btn key={n} small title={$t(K + 'open_file', 'Open {f}').replace('{f}', f.name ?? $t(K + 'file', 'File'))} disabled={busy} onPress={() => openFile(j.id, n)} />)}</Wrap> : null}
      {j.moves.includes('collected') ? <AskCode title={$t(K + 'collected', 'Collected')} busy={busy} onCode={code => go(j.id, 'collect', { code })} /> : null}
      {saying?.id === j.id ? <><Field label={$t(K + 'why', 'Why? The customer sees it.')} value={why} onChangeText={setWhy} maxLength={300} multiline /><Wrap><Btn small kind="danger" title={$t(K + 'send', 'Send')} disabled={busy || why.trim().length < 3} onPress={() => go(j.id, saying.step, { why: why.trim() })} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setSaying(null)} /></Wrap></>
        : <Wrap>{j.moves.includes('accepted') ? <Btn small title={$t(K + 'accept', 'Accept')} disabled={busy} onPress={() => go(j.id, 'accept')} /> : null}
          {j.moves.includes('printed') ? <Btn small title={$t(K + 'done', 'Ready to collect')} disabled={busy} onPress={() => go(j.id, 'printed')} /> : null}
          {j.moves.includes('refused') ? <Btn small kind="ghost" title={$t(K + 'refuse', 'Can’t do it')} disabled={busy} onPress={() => setSaying({ id: j.id, step: 'refuse' })} /> : null}
          {j.moves.includes('cancelled') ? <Btn small kind="ghost" title={$t(K + 'cancel', 'Call it off')} disabled={busy} onPress={() => j.side === 'store' ? setSaying({ id: j.id, step: 'cancel' }) : go(j.id, 'cancel')} /> : null}</Wrap>}
    </Card>)}
    {d?.more ? <Btn small kind="ghost" title={$t(K + 'older', 'Older')} disabled={busy} onPress={older} /> : null}
  </Screen>{toast}</View>;
}

/** The store's own prices. An empty price is not offered. */
export function ShopPrintPrices({ route }: any) {
  const sid = encodeURIComponent(String(route?.params?.storeId ?? '')); const { toast, show } = useToast(); const [on, setOn] = useState(false); const [v, setV] = useState<Record<PriceKey, string> | null>(null); const [name, setName] = useState(''); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [tab, setTab] = useState<'pages' | 'extra'>('pages');
  const take = useCallback((o: Offer) => { setOn(o.on); setName(o.store.name); setV(Object.fromEntries(PRICE_KEYS.map(k => [k, o.prices[k] === null ? '' : String(o.prices[k]! / 100)])) as Record<PriceKey, string>); }, []);
  const load = useCallback(() => { setErr(null); call<Offer>('GET', `/shop/stores/${sid}/print`).then(take).catch(e => setErr(failed(e))); }, [sid, take]); useEffect(load, [load]);
  const paise = (s: string) => (!s.trim() ? null : /^0+(\.0+)?$/.test(s.trim()) ? 0 : paiseOf(s)); const bad = !!v && PRICE_KEYS.some(k => v[k].trim() && paise(v[k]) === null);
  const LABEL: Record<PriceKey, string> = { a4Black: $t(K + 'p_a4b', 'A4 black, one page'), a4Colour: $t(K + 'p_a4c', 'A4 colour, one page'), a3Black: $t(K + 'p_a3b', 'A3 black, one page'), a3Colour: $t(K + 'p_a3c', 'A3 colour, one page'), photo: $t(K + 'p_photo', 'Photo print, one'), scan: $t(K + 'p_scan', 'Scan, one page'), spiral: $t(K + 'p_spiral', 'Spiral binding, one copy'), staple: $t(K + 'p_staple', 'Stapling, one copy'), cover: $t(K + 'p_cover', 'Plastic cover, one copy') };
  const save = async () => { if (busy || !v) return; setBusy(true); try { take(await call<Offer>('PUT', `/shop/stores/${sid}/print`, { on, prices: Object.fromEntries(PRICE_KEYS.map(k => [k, paise(v[k])])) })); show($t(K + 'saved', 'Saved')); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'my_prices', 'My price list')} sub={name} />
    {!v ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}><ToggleRow label={$t(K + 'take', 'Take print jobs')} value={on} onChange={setOn} /><Text style={T.small}>{$t(K + 'empty_price', 'Prices in rupees. Leave one empty and customers don’t see it.')}</Text></Card>
      <Segmented value={tab} onChange={setTab} style={{ marginBottom: S.md }} options={[{ key: 'pages', label: $t(K + 'tab_pages', 'Pages') }, { key: 'extra', label: $t(K + 'tab_extra', 'Binding and cover') }]} />
      {PRICE_KEYS.filter(k => (['spiral', 'staple', 'cover'].includes(k)) === (tab === 'extra')).map(k => <Field key={k} label={LABEL[k]} value={v[k]} keyboardType="decimal-pad" maxLength={8} onChangeText={x => setV({ ...v, [k]: x })} />)}
      <Btn title={$t(K + 'save', 'Save')} disabled={busy || bad} onPress={save} /></>}
  </Screen>{toast}</View>;
}
