// Small-shop ads in the app: the four-step easy ad, and the ad's state with Hold / Run again (contract v1; every part OFF until the admin opens it).
// It saves an ordinary campaign draft: review, price, wallet and reports are the ones every campaign has.
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { sameTry } from './sameTry';
import { Text, View } from 'react-native';
import { S, T, C } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, Tag, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { LocationPicker } from '../components/LocationPicker';
import { MediaTray } from '../components/MediaTray';
import { AreaPick } from '../components/AreaPick';
import { RadiusMap, RadiusPick, useCircle } from '../components/RadiusMap';
import { moduleCall, online, useSession } from '../lib/api';
import { LANG_NAMES, t as $t, useConfig } from '../lib/config';
import { useMediaTray } from '../lib/media';
import { rupees } from '../lib/billPreview';
import { reachBody } from '../lib/adTools';
import { ReachCard } from './bizTools';
import { PartsNo, useAdParts, WayChoice } from './adExtras';
import { firstWay, giftOf, paidNote, rulesOf } from './adWords';
import { AD_LANGS, AGES, WEEK, clockText, mayNarrow, whoProblem, type Who, easyBody, easyProblem, firstKm, heldDays, holdDays, kmChoices, mayHold, mayRunAgain, fromRaji, type RajiFill, pins, whenText, type AdOptions, type AdState, type Easy } from '../lib/shopAd';
import { num } from '../lib/locale';

const call = moduleCall('ads'); const K = 'app.ads.shopAd.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
const idOf = encodeURIComponent;

/** What the admin opened for shops. undefined: still asking; null: nothing (off, or an older server), so today's screens stay as they are. */
/** What the server allows here; null = nothing of it, or not read. */
export const useAdOptions = (): AdOptions | null | undefined => useAdOptionsRead().o;
/** The same, and why it could not be read: a page that is only one of these parts then says so, and not that the part is closed. 404 and 403 = switched off. */
export function useAdOptionsRead(): { o: AdOptions | null | undefined; err: string | null; retry: () => void } {
  const uid = useSession(s => s.activeId), any = useConfig(s => { const f = s.cfg.features as any; return ['adsEasy', 'adsHold', 'adsSlots', 'adsAge', 'adsGender', 'adsDevice', 'adsReadLang', 'adsSmallZones', 'adsDayReports', 'adsFormatPage', 'adGroups', 'adsFestival', 'adsOffer', 'adsReach', 'adsVersions'].some(k => f?.[k] === true); });
  const [o, setO] = useState<AdOptions | null | undefined>(undefined); const [err, setErr] = useState<string | null>(null), [again, setAgain] = useState(0);
  useEffect(() => { setErr(null); if (!any || !uid || !online()) return setO(null); let live = true; setO(undefined);
    call<AdOptions>('GET', '/business/ads/options').then(r => { if (live) setO(r?.on ? r : null); }, (e: any) => { if (live) { setO(null); setErr(e?.status === 404 || e?.status === 403 ? null : e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.")); } }); return () => { live = false; }; }, [any, uid, again]);
  return { o, err, retry: () => setAgain(n => n + 1) };
}

type Quote = { rate?: { cpm: number } | null; estImpressions?: { min: number; max: number }; lines?: { label: string; amount: number | null }[]; problems?: string[]; slots?: { id: string; name: string; cpm: number | null }[] };
const STEPS = () => [$t(K + 's_what', 'What'), $t(K + 's_where', 'Where'), $t(K + 's_much', 'How much'), $t(K + 's_check', 'Check')];

export function EasyAd({ o, navigation, full, start }: { o: AdOptions; navigation: any; full: () => void; /** from the offer maker or the festival planner: the line and a photo already uploaded */ start?: { line?: string; photo?: string } }) {
  const { toast, show } = useToast(); const tray = useMediaTray(1); const [step, setStep] = useState(0), [busy, setBusy] = useState(false), [pick, setPick] = useState(false), [tried, setTried] = useState(false), [refused, setRefused] = useState('');
  const [biz, setBiz] = useState<'ok' | 'none' | string | null>(null); const [bg, setBg] = useState<any>(null); const [brands, setBrands] = useState<{ id: string; name: string }[] | null>(null);
  const [e, setE] = useState<Easy>({ line: start?.line ?? '', url: '', brandId: null, needsBrand: false, hasPhoto: false, at: null, km: firstKm(o.radius), byPins: !o.radius.enabled, pins: '', budget: String(o.minBudget / 100), days: '5', slots: [] }); const set = (x: Partial<Easy>) => { setE(v => ({ ...v, ...x })); setTried(false); setRefused(''); };
  const circle = useCircle();
  const [saved, setSaved] = useState<{ id: string; key: string; quote: Quote | null } | null>(null); const up = useRef<{ item: string; url: string } | null>(null);
  const loadBiz = () => { setBiz(null); call<any>('GET', '/business/account').then(a => { setBg(a?.policy?.radius?.map ?? null); setBiz('ok');
    if (a?.needsBrand) { set({ needsBrand: true }); call<any[]>('GET', '/business/brands').then(l => setBrands(l.filter(b => b.status === 'active')), () => setBrands([])); } }, x => setBiz(x?.status === 404 ? 'none' : String(x?.message ?? ''))); };
  useEffect(loadBiz, []);
  const ap = useAdParts(), al = ap.allowed, [way, setWay] = useState(''), wayNow = way || firstWay(al), rules = al && wayNow !== 'paid' && ap.ways.find(w => w.id === wayNow)?.ok ? rulesOf(al, giftOf(wayNow)) : null;      // ads 26 Dec G1: a free ad or a gift here too (adsFree, adsGift, OFF)
  const free = rules ? { days: rules.days, giftId: giftOf(wayNow) } : null, paid = free ? null : paidNote(al), gift = !!free?.giftId;
  const pickWay = (id: string) => { setWay(id); const r = id === 'paid' ? null : rulesOf(al, giftOf(id)); set(r && Number(e.days) > r.days ? { days: String(r.days) } : {}); };
  useEffect(() => { if (al && !way) pickWay(firstWay(al)); }, [al]);      // eslint-disable-line react-hooks/exhaustive-deps
  const no = (step === 2 && paid?.stop ? paid.text : null) ?? easyProblem(step, { ...e, hasPhoto: tray.items.length > 0 || !!start?.photo }, o, free), slotsOn = o.on.slots === true && o.slots.length > 0, picked = o.slots.filter(s => e.slots.includes(s.id));
  const when = !slotsOn || !picked.length || picked.length === o.slots.length ? $t(K + 'all_day', 'All day') : picked.map(s => s.name).join(', ');
  /** The draft is saved once; going back and changing something makes a new one and takes the old one away, so one ad is never there twice. */
  const again = useRef(sameTry()).current;
  const check = async () => {
    if (busy || tray.isLocked()) return; setBusy(true); const release = tray.hold();
    try {
      const item = tray.items[0]; if (item && up.current?.item !== item.id) up.current = { item: item.id, url: (await tray.uploadAll())[0] };
      const body = easyBody(e, o, item ? up.current!.url : start?.photo, free), key = JSON.stringify(body);
      if (saved?.key !== key) {
        const r = await call<{ campaign: { id: string }; quote: Quote | null }>('POST', '/business/ads/easy', again(body)); const old = saved; setSaved({ id: r.campaign.id, key, quote: r.quote });
        if (old) call('DELETE', `/business/campaigns/${idOf(old.id)}`).catch(() => {});      // a draft only; if it stays, it is in the list and can be deleted there
      }
      setStep(3);
    } catch (x: any) { show(x.message, 'err'); } finally { release(); setBusy(false); }
  };
  const send = async () => { if (busy || !saved) return; setBusy(true); setRefused(''); try { await call('POST', `/business/campaigns/${idOf(saved.id)}/submit`); show($t(K + 'sent', 'Sent. Our team checks it before it runs.')); setTimeout(() => navigation.replace('BusinessCampaign', { id: saved.id }), 700); } catch (x: any) { setRefused(x.message); } finally { setBusy(false); } };
  const next = () => { if (no) return setTried(true); setTried(false); if (step === 2) check(); else setStep(step + 1); };
  const names = STEPS(), q = saved?.quote, sum = (a: string, b: string) => <View style={{ flexDirection: 'row', gap: S.md, paddingVertical: vsp(4) }}><Text style={[T.small, { width: 80 }]}>{a}</Text><Text style={[T.body, { flex: 1, textAlign: 'right' }]}>{b}</Text></View>;
  if (biz !== 'ok') return <Screen><Header title={$t(K + 'easy', 'Easy ad')} />{biz === null ? <LoadState loading /> : biz === 'none' ? <Card><Text style={T.h3}>{$t(K + 'first', 'First, your business')}</Text><Text style={[T.body, { marginTop: S.xs }]}>{$t(K + 'first_sub', 'Tell us the name of your shop once. Then an ad takes four steps.')}</Text>
    <Btn style={{ marginTop: S.md }} title={$t(K + 'set_up', 'Add my business')} icon="shop" onPress={() => navigation.replace('Business')} /></Card> : <LoadState err={biz} onRetry={loadBiz} />}</Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'easy', 'Easy ad')} sub={$t(K + 'step', 'Step {n} of 4: {name}').replace('{n}', String(step + 1)).replace('{name}', names[step])} onBack={step ? () => { setStep(step - 1); setTried(false); } : undefined} />
    <View accessible={false} style={{ flexDirection: 'row', gap: 4, marginBottom: S.md }}>{names.map((_, i) => <View key={i} style={{ flex: 1, height: 5, borderRadius: 3, backgroundColor: i <= step ? C.violet : C.line }} />)}</View>
    <PartsNo p={ap} />
    {step === 0 ? <>
      {start?.photo && !tray.items.length ? <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'offer_photo', 'The photo of your offer is used. Add another below to change it.')}</Text></Card> : null}
      {o.on.raji ? <AskRaji onFill={f => setE(v => fromRaji(v, f))} /> : null}
      <Card><Text style={T.h3}>{$t(K + 'photo', 'Your photo')}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'photo_sub', 'A clear photo of what you sell. You can leave it out.')}</Text><MediaTray tray={tray} allow="images" magic="ads" onError={m => show(m, 'err')} editable={false} /></Card>
      <Card style={{ marginTop: S.md }}><Field label={$t(K + 'line', 'One line')} value={e.line} onChangeText={line => set({ line })} maxLength={80} placeholder={$t(K + 'line_eg', 'Hot tea and bajji, ₹25')} /><Text style={T.small}>{$t(K + 'line_sub', 'Write it as you would say it.')}</Text>
        <View style={{ height: S.md }} /><Field label={$t(K + 'url', 'Website (optional)')} value={e.url} onChangeText={x => set({ url: x.trim() })} autoCapitalize="none" keyboardType="url" maxLength={300} placeholder={$t("app.ads.shopAd.https", "https://")} /><Text style={T.small}>{$t(K + 'url_sub', 'No website? With a photo, people get a button to message you.')}</Text></Card>
      {e.needsBrand ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'brand', 'Which brand is it for?')}</Text>{brands && !brands.length ? <Text style={T.small}>{$t(K + 'no_brand', 'Your company has no brand yet. Add one on the Ads website first.')}</Text> : <View style={wrap}>{(brands ?? []).map(b => <Chip key={b.id} label={b.name} active={e.brandId === b.id} onPress={() => set({ brandId: b.id })} />)}</View>}</Card> : null}</>
    : step === 1 ? <Card>
      {o.radius.enabled ? <View style={wrap}><Chip label={$t(K + 'around', 'Around my shop')} active={!e.byPins} onPress={() => set({ byPins: false })} /><Chip label={$t(K + 'by_pin', 'PIN codes')} active={e.byPins} onPress={() => set({ byPins: true })} /></View> : null}
      {e.byPins ? <View style={{ marginTop: S.md }}><Field label={$t(K + 'pins', 'PIN codes, with commas')} value={e.pins} onChangeText={x => set({ pins: x })} keyboardType="numbers-and-punctuation" maxLength={900} placeholder="636701, 636705" /></View> : <>
        <Row icon="pin" title={e.at ? e.at.label : $t(K + 'shop_at', 'Where is your shop?')} sub={e.at ? $t(K + 'change', 'Tap to change') : $t(K + 'search', 'Search for the street or town')} onPress={() => setPick(true)} />
        {circle && e.at ? <RadiusPick at={e.at} km={e.km} bg={bg} limits={o.radius} onKm={k => set({ km: k })} targeting={{ countries: ['IN'] }} /> : <><View style={wrap}>{kmChoices(o.radius).map(k => <Chip key={k} label={`${k} km`} active={e.km === k} onPress={() => set({ km: k })} />)}</View>
        {e.at ? <RadiusMap at={e.at} km={e.km} bg={bg} /> : null}</>}
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'near_sub', 'We go by the PIN code people put in their profile, so a small circle is a close guess.')}</Text></>}
      <LocationPicker visible={pick} onClose={() => setPick(false)} onPick={p => { if (p && p.lat != null && p.lng != null) set({ at: { lat: p.lat, lng: p.lng, label: p.place } }); else if (p) show($t(K + 'from_list', 'Choose a place from the list, so we know where it is'), 'err'); else set({ at: null }); }} /></Card>
    : step === 2 ? <>
      {al && ap.ways.length ? <WayChoice a={al} list={ap.ways} way={wayNow} onWay={pickWay} /> : paid?.text ? <Text style={[T.small, { marginBottom: S.sm }, paid.stop ? { color: C.danger } : null]}>{paid.text}</Text> : null}
      <Card>{free ? null : <Field label={$t(K + 'budget', 'Budget in all (₹)')} value={e.budget} onChangeText={x => set({ budget: x.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={6} />}
        <Field label={$t(K + 'days', 'Days')} value={e.days} onChangeText={x => set({ days: x.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={2} />
        <View style={[wrap, { marginTop: 0 }]}>{[3, 5, 7, 14, 30].filter(n => !free || n <= free.days).map(n => <Chip key={n} label={$t(K + 'n_days', '{n} days').replace('{n}', String(n))} active={e.days === String(n)} onPress={() => set({ days: String(n) })} />)}</View></Card>
      {free ? null : <ReachCard body={reachBody(Number(e.budget) * 100, Number(e.days), e.byPins ? { zone: { pins: pins(e.pins, o.maxPins).list } } : e.at ? { radius: { lat: e.at.lat, lng: e.at.lng, km: e.km, label: e.at.label.slice(0, 80) } } : {})} />}
      {slotsOn ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'when', 'When (optional)')}</Text><Text style={T.small}>{$t(K + 'when_sub', 'Nothing chosen: all day.')}</Text>
        <View style={wrap}>{o.slots.map(s => <Chip key={s.id} label={s.name} active={e.slots.includes(s.id)} onPress={() => set({ slots: e.slots.includes(s.id) ? e.slots.filter(x => x !== s.id) : [...e.slots, s.id] })} />)}</View>
        {o.slots.map(s => <Text key={s.id} style={[T.small, { marginTop: 4 }]}>{`${s.name}: ${clockText(s.from)} ${$t(K + 'to', 'to')} ${clockText(s.to)}${s.cpm && !free ? ` · ${$t(K + 'per_1000', '{p} for 1,000 showings').replace('{p}', rupees(s.cpm))}` : ''}`}</Text>)}</Card> : null}</>
    : <Card><Text style={T.h2}>{e.line.trim()}</Text>
      {sum($t(K + 's_where', 'Where'), e.byPins ? pins(e.pins, o.maxPins).list.length === 1 ? pins(e.pins, o.maxPins).list[0] : $t(K + 'n_pins', '{n} PIN codes').replace('{n}', String(pins(e.pins, o.maxPins).list.length)) : $t(K + 'km_around', '{n} km around {place}').replace('{n}', String(e.km)).replace('{place}', e.at?.label ?? ''))}
      {sum($t(K + 'who', 'Who'), $t(K + 'everyone', 'Everyone'))}{sum($t(K + 'when_s', 'When'), `${when}, ${e.days} ${Number(e.days) === 1 ? $t(K + 'day', 'day') : $t(K + 'days_s', 'days')}`)}{free ? sum(gift ? $t('app.ads.plain.gift', 'Gift from LoopVib') : $t('app.ads.plain.free', 'Free ad'), $t('app.ads.plain.no_money', 'No money is taken')) : sum($t(K + 'budget_s', 'Budget'), rupees(Number(e.budget) * 100))}
      {q?.estImpressions ? sum($t(K + 'shown', 'Showings'), $t(K + 'up_to', 'up to about {n}').replace('{n}', num(q.estImpressions.max, 3))) : null}
      {(q?.slots ?? []).filter(s => s.cpm).map(s => <Text key={s.id} style={T.small}>{`${s.name}: ${$t(K + 'per_1000', '{p} for 1,000 showings').replace('{p}', rupees(s.cpm!))}`}</Text>)}
      {(q?.lines ?? []).map((l, i) => <Text key={i} style={T.small}>{l.amount == null ? l.label : `${l.label}: ${rupees(l.amount)}`}</Text>)}
      {(q?.problems ?? []).map(p => <Text key={p} accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{p}</Text>)}
      <Text style={[T.small, { marginTop: S.sm }]}>{free ? $t(K + 'draft_free', 'It is saved as a draft. Our team checks the ad before it runs, and it ends by itself on its last day.') : $t(K + 'draft', 'An estimate, not a promise. It is saved as a draft. Our team checks the ad before it runs, and nothing is charged before that.')}</Text></Card>}
    {tried && no ? <Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.body, { color: C.danger, marginTop: S.sm }]}>{no}</Text> : null}
    {step === 3 && refused ? <View style={{ marginTop: S.md }}><Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.body, { color: C.danger }]}>{refused}</Text>
      {/\bPAN\b/.test(refused) ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'add_pan', 'Add PAN')} onPress={() => navigation.navigate('PayoutDetails')} /> : /wallet/.test(refused) ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'add_money', 'Add money')} onPress={() => navigation.navigate('Business')} /> : null}</View> : null}
    <View style={{ flexDirection: 'row', gap: 8, marginTop: S.lg }}>{step ? <Btn kind="ghost" style={{ flex: 1 }} title={$t(K + 'back', 'Back')} disabled={busy} onPress={() => { setStep(step - 1); setTried(false); }} /> : null}
      <Btn style={{ flex: 1 }} title={busy ? '…' : step < 3 ? $t(K + 'next', 'Next') : $t(K + 'send', 'Send ad')} disabled={busy || (step === 3 && !saved)} onPress={step < 3 ? next : send} /></View>
    {step === 0 ? <Btn kind="ghost" style={{ marginTop: S.md }} title={$t(K + 'full', 'Use the full form')} onPress={full} /> : null}
  </Screen>{toast}</View>;
}

/** RAJI fills the form from the shop's own words and says why. Nothing is saved or sent: the shop checks each step and goes on itself. */
function AskRaji({ onFill }: { onFill: (f: RajiFill['form']) => void }) {
  const [idea, setIdea] = useState(''), [why, setWhy] = useState<RajiFill['why'] | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  const go = async () => { if (busy) return; setBusy(true); setErr(null); setWhy(null); try { const r = await call<RajiFill>('POST', '/rji/ads/draft', { goal: 'sales', idea: idea.trim(), fill: true }); onFill(r.form); setWhy(r.why); } catch (x: any) { setErr(x.message); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'raji', 'Let RAJI fill this in')}</Text>
    <Field label={$t(K + 'raji_say', 'Say what you sell and how much you want to spend')} value={idea} onChangeText={setIdea} maxLength={600} multiline placeholder={$t(K + 'raji_eg', 'I have a tea shop, 500 rupees for 5 days, only in the evening')} />
    <Btn small style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={busy ? '…' : $t(K + 'raji_go', 'Fill the form')} disabled={busy || idea.trim().length < 3} onPress={go} />
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}
    {why ? <View accessibilityLiveRegion="polite" style={{ marginTop: S.sm, gap: 4 }}>{why.map(x => <Text key={x.field} style={T.small}>{x.text}</Text>)}<Text style={T.small}>{$t(K + 'raji_note', 'Nothing is saved or sent. Check each step and change what you like.')}</Text></View> : null}</Card>;
}

/** The state in the server's words, with the time it changes by itself. */
export function stateLine(s: AdState): string {
  if (s.key === 'waiting' && s.nextAt) return $t(K + 'l_waiting', 'It shows again {t}. Until then nobody sees it and nothing is spent.').replace('{t}', whenText(s.nextAt));
  if (s.key === 'held_until' && s.until) return $t(K + 'l_until', 'It starts again by itself {t}. Until then nobody sees it and nothing is spent.').replace('{t}', whenText(s.until));
  if (s.key === 'held') return $t(K + 'l_held', 'Nobody sees it and nothing is spent.');
  if (s.key === 'stopped') return s.reason ? $t(K + 'l_reason', 'Reason: {r}').replace('{r}', s.reason) : $t(K + 'l_stopped', 'Write to us if you have a question.');
  return s.key === 'running' ? $t(K + 'l_running', 'People can see it now.') : '';
}
const ABOUT = (): [string, string][] => [['retail', $t(K + 'a_retail', 'Shop or products')], ['food', $t(K + 'a_food', 'Food')], ['education', $t(K + 'a_education', 'Education')], ['entertainment', $t(K + 'a_entertainment', 'Entertainment')], ['tech', $t(K + 'a_tech', 'Phones and computers')], ['services', $t(K + 'a_services', 'Services')], ['travel', $t(K + 'a_travel', 'Travel')], ['beauty', $t(K + 'a_beauty', 'Beauty or clothes')], ['fitness', $t(K + 'a_fitness', 'Fitness')], ['local', $t(K + 'a_local', 'Local event or news')],
  ['jobs', $t(K + 'jobs', 'A job')], ['property', $t(K + 'property', 'A house, land or rent')], ['loans', $t(K + 'loans', 'A loan or credit')], ['other', $t(K + 'a_other', 'Something else')]];
const DEVICE_WORDS = (): Record<string, string> => ({ mobile: $t(K + 'd_mobile', 'Phone'), tablet: $t(K + 'd_tablet', 'Tablet'), computer: $t(K + 'd_computer', 'Computer'), android: 'Android', iphone: 'iPhone', web: $t(K + 'd_web', 'Website') });
/** Who sees a full-form ad, and when: every part draws only while its own switch is on. */
export function AdWho({ o, w, onChange, targeting, circle, bg, asks }: { /** the ad's button opens a chat or a form */ asks: boolean; /** a circle is chosen already: it can't go together with drawn areas */ circle: boolean; bg?: { url: string; credit?: string } | null; o: AdOptions; w: Who; onChange: (w: Who) => void; /** the whole choice so far, for the count */ targeting: Record<string, unknown> }) {
  const set = (x: Partial<Who>) => onChange({ ...w, ...x }), flip = (l: string[], v: string) => l.includes(v) ? l.filter(x => x !== v) : [...l, v];
  const [n, setN] = useState<{ key: string; text: string } | null>(null), [busy, setBusy] = useState(false); const no = whoProblem(w, o, asks), key = JSON.stringify(targeting), people = o.on.age || o.on.gender || o.about?.ask, open = mayNarrow(w, o);
  const count = async () => { if (busy || no) return; setBusy(true); try { const b = (await call<any>('POST', '/business/campaigns/estimate', { targeting }))?.audience?.bucket; if (b) setN({ key, text: $t(K + 'match', '{n} people match today. It is a guess, not a promise.').replace('{n}', b[0].toUpperCase() + b.slice(1)) }); } catch (x: any) { setN({ key, text: x.message }); } finally { setBusy(false); } };
  const pick = (title: string, sub: string | null, all: [string, string][], on: (k: string) => boolean, press: (k: string) => void) => <View style={{ marginTop: S.md }}><Text style={T.h3}>{title}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}<View style={wrap}>{all.map(([k, l]) => <Chip key={k} label={l} active={on(k)} onPress={() => press(k)} />)}</View></View>;
  const D = DEVICE_WORDS();
  return <Card style={{ marginTop: S.md }}><Text style={T.h2}>{$t(K + 'more', 'More choices')}</Text><Text style={T.small}>{$t(K + 'more_sub', 'You can leave all of these. Then everyone sees it.')}</Text>
    {people ? pick($t(K + 'about', 'What is this ad about?'), open ? (o.about?.ask ? $t(K + 'about_all', 'Every ad needs this.') : $t(K + 'about_sub', 'Needed when you choose an age, or women or men.')) : $t(K + 'kind_no', 'These ads must go to everyone, so age and women or men can’t be chosen.'), ABOUT().filter(([k]) => !o.about?.closed.includes(k)), k => w.kind === k, k => set({ kind: w.kind === k ? '' : k })) : null}
    {o.on.age && open ? <>{pick($t(K + 'age', 'Age'), null, [['', $t(K + 'any_age', 'Any age')], ...Object.keys(AGES).map(k => [k, k] as [string, string]), ['own', $t(K + 'own', 'Choose ages')]], k => w.ages === k, k => set({ ages: k }))}
      {w.ages === 'own' ? <View style={{ flexDirection: 'row', gap: S.md, marginTop: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 1 }}><Field label={$t(K + 'from', 'From')} value={w.from} onChangeText={x => set({ from: x.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={2} placeholder="18" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'till', 'To')} value={w.to} onChangeText={x => set({ to: x.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={2} placeholder="65" /></View></View> : null}</> : null}
    {o.on.gender && open ? pick($t(K + 'gender', 'Women or men'), w.gender ? $t(K + 'gender_sub', 'Only people who chose to tell us are reached.') : null, [['', $t(K + 'everyone', 'Everyone')], ['women', $t(K + 'women', 'Women')], ['men', $t(K + 'men', 'Men')]], k => w.gender === k, k => set({ gender: k as Who['gender'] })) : null}
    {o.on.readLang ? pick($t(K + 'langs', 'Languages people read'), null, AD_LANGS.map(k => [k, (LANG_NAMES as Record<string, string>)[k] ?? k]), k => w.langs.includes(k), k => set({ langs: flip(w.langs, k) })) : null}
    {o.on.device ? pick($t(K + 'devices', 'Device'), null, Object.entries(D), k => w.devices.includes(k), k => set({ devices: flip(w.devices, k) })) : null}
    {o.on.slots ? <>{pick($t(K + 'when', 'When (optional)'), $t(K + 'when_sub', 'Nothing chosen: all day.'), o.slots.map(x => [x.id, `${x.name}, ${clockText(x.from)} ${$t(K + 'to', 'to')} ${clockText(x.to)}`]), k => w.slots.includes(k), k => set({ slots: flip(w.slots, k) }))}
      <View style={{ flexDirection: 'row', gap: S.md, marginTop: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 1 }}><Field label={$t(K + 'own_from', 'Own hours, from')} value={w.ownFrom} onChangeText={x => set({ ownFrom: x })} keyboardType="numbers-and-punctuation" maxLength={5} placeholder="17:00" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'own_to', 'until')} value={w.ownTo} onChangeText={x => set({ ownTo: x })} keyboardType="numbers-and-punctuation" maxLength={5} placeholder="20:30" /></View></View>
      {pick($t(K + 'on_days', 'On which days?'), $t(K + 'on_days_sub', 'Nothing chosen: every day.'), WEEK.map(d => [d, $t(K + 'wd_' + d, d[0].toUpperCase() + d.slice(1))]), k => w.days.includes(k), k => set({ days: flip(w.days, k) }))}</> : null}
    {!o.on.smallZones || !o.radius.enabled ? null : circle ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'circle_first', 'To draw small areas, remove the place under “Where it runs” first.')}</Text> : <AreaPick areas={w.areas} onChange={areas => set({ areas })} max={o.maxZones} minKm={o.radius.minKm} bg={bg} />}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{no}</Text> : null}
    <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'count', 'How many people?')} disabled={busy || !!no} onPress={count} />{n && n.key === key ? <Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: S.sm }]}>{n.text}</Text> : null}
  </Card>;
}
/** The same choices in one line for the last page. */
export const whoLine = (w: Who, o: AdOptions) => [o.on.smallZones ? w.areas.map(a => a.name).join(', ') : '', mayNarrow(w, o) && o.on.age && w.ages ? (w.ages === 'own' ? `${w.from} ${$t(K + 'to', 'to')} ${w.to}` : w.ages) : '', mayNarrow(w, o) && o.on.gender && w.gender ? (w.gender === 'women' ? $t(K + 'women', 'Women') : $t(K + 'men', 'Men')) : '', o.on.readLang ? w.langs.map(k => (LANG_NAMES as Record<string, string>)[k] ?? k).join(', ') : '',
  o.on.device ? w.devices.map(k => DEVICE_WORDS()[k]).join(', ') : '', o.on.slots ? [o.slots.filter(x => w.slots.includes(x.id)).map(x => x.name).join(', '), w.ownFrom ? `${w.ownFrom} ${$t(K + 'to', 'to')} ${w.ownTo}` : '', w.days.map(d => $t(K + 'wd_' + d, d[0].toUpperCase() + d.slice(1))).join(', ')].filter(Boolean).join(', ') : ''].filter(Boolean).join(' · ');
type Camp = { id: string; endAt: number; state?: AdState | null };
/** Hold / Run again. Draws nothing while the part is off or the server sends no state: the screen keeps its Pause and Resume then. */
export function AdRun({ c, can, onChanged }: { c: Camp; can: boolean; onChanged: (c: any) => void }) {
  const [ask, setAsk] = useState<'hold' | 'run' | null>(null); const [until, setUntil] = useState<number | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const s = c.state; useEffect(() => { setAsk(null); setUntil(null); setErr(null); }, [c.id, s?.key]); if (!s) return null; const line = stateLine(s), days = heldDays(s);
  const go = async (path: 'hold' | 'run-again', body: object) => { if (busy) return; setBusy(true); setErr(null); try { const r = await call<any>('POST', `/business/campaigns/${idOf(c.id)}/${path}`, body); setAsk(null); setUntil(null); onChanged(r); } catch (x: any) { setErr(x.message); } finally { setBusy(false); } };
  const dates = (send: (endDate: 'keep' | 'add') => void, n: number) => <><Text style={[T.body, { marginTop: S.md }]}>{$t(K + 'end_q', 'And the last day of the ad?')}</Text><View style={wrap}>
    <Btn small title={$t(K + 'keep', 'Keep the last day')} disabled={busy} onPress={() => send('keep')} /><Btn small kind="ghost" title={n > 0 ? $t(K + 'add_n', 'Add the held days ({n})').replace('{n}', String(n)) : $t(K + 'add', 'Add the held days')} disabled={busy} onPress={() => send('add')} /></View></>;
  return <Card style={{ marginTop: S.md }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text accessibilityLiveRegion="polite" style={[T.h3, { flex: 1 }]}>{s.label}</Text></View>{line ? <Text style={[T.small, { marginTop: 4 }]}>{line}</Text> : null}
    {!can ? null : ask === 'hold' ? <><Text style={[T.body, { marginTop: S.md }]}>{$t(K + 'how_long', 'Hold it until when?')}</Text>
      <View style={wrap}><Chip label={$t(K + 'until_i', 'Until I start it again')} active={until === null} onPress={() => setUntil(null)} />{holdDays(c.endAt).map(d => <Chip key={d.at} label={d.label} active={until === d.at} onPress={() => setUntil(d.at)} />)}</View>
      {until === null ? <View style={wrap}><Btn small title={$t(K + 'hold_now', 'Hold now')} disabled={busy} onPress={() => go('hold', {})} /></View> : dates(endDate => go('hold', { until, endDate }), 0)}
      <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'leave', 'Leave it as it is')} disabled={busy} onPress={() => setAsk(null)} /></>
    : ask === 'run' ? <>{dates(endDate => go('run-again', { endDate }), days)}<Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'stay', 'Stay on hold')} disabled={busy} onPress={() => setAsk(null)} /></>
    : mayHold(s) ? <Btn small kind="ghost" icon="pause" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'hold', 'Hold')} onPress={() => setAsk('hold')} />
    : mayRunAgain(s) ? <Btn small icon="play" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'run', 'Run again')} onPress={() => setAsk('run')} /> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}
  </Card>;
}
/** The state as a small label in a list of campaigns. */
export const AdStateTag = ({ s }: { s: AdState }) => <Tag label={s.label} color={s.key === 'stopped' ? C.danger : s.key === 'running' ? C.money : C.inkSoft} bg={s.key === 'stopped' ? C.dangerSoft : s.key === 'running' ? C.moneySoft : C.track} />;
