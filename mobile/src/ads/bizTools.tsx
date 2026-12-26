// Four tools for a business (owner's yes 16 Dec, drawn in LoopVib before we build): festival planner, offer maker, reach estimate, two versions.
// Each shows only while the admin has it on for this person. They make ordinary posts, stories and ad drafts: no second kind of anything.
import { madeFrom } from '../lib/mineMark';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Platform, ScrollView, Text, View } from 'react-native';
import { mediaUri } from '../components/AudioPlayer';
import { S, T, C } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { CanvasText } from '../components/CanvasText';
import { Media } from '../components/Lens';
import { moduleCall, online, useSession } from '../lib/api';
import { t as $t, useDefaults, useFeature, useLimit, useSwitch } from '../lib/config';
import { IN_STATES, stateName } from '../lib/india';
import { pickMedia } from '../lib/media';
import { postOnce } from '../lib/postOnce';
import { arrived, retryId } from '../lib/retryId';
import { uploadMedia } from '../lib/uploads';
import { rupees } from '../lib/billPreview';
import { awayText, canPlan, dateText, DESIGNS, noReach, offerLine, offerProblem, offerWords, peopleText, postTime, stepSub, stepTitle, stepWords, tapsText, testText, untilChoices, type Festival, type Reach, type Versions } from '../lib/adTools';
import { useAdOptions, useAdOptionsRead } from './shopAd';

const call = moduleCall('ads'); const K = 'app.ads.bizTools.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
type Photo = { uri: string; mime: string; name: string };
const Alert = ({ text }: { text: string | null }) => text ? <Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.body, { color: C.danger, marginTop: S.sm }]}>{text}</Text> : null;
const Off = ({ title }: { title: string }) => <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'This isn’t open right now.')} /></Screen>;

/** While what is allowed is being read, and when it could not be read. */
const Reading = ({ title, err, retry }: { title: string; err: string | null; retry: () => void }) => <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={retry} /></Screen>;

/** The way in, on the Ads Manager page. Nothing while both are off. */
export function BizToolsCard({ navigation }: { navigation: any }) {
  const on = useAdOptions()?.on, pics = useFeature('adPictures'); if (!on?.festival && !on?.offer && !pics) return null;
  return <Card style={{ marginBottom: S.md }}>
    {pics ? <Row icon="spark" title={$t('app.screens.AdPictures.title', 'Ad pictures')} sub={$t('app.screens.AdPictures.door', 'One sentence and a photo become ready ads, also moving ones')} onPress={() => navigation.navigate('AdPictures')} /> : null}
    {on?.offer ? <Row icon="image" title={$t(K + 'offer', 'Make an offer')} sub={$t(K + 'offer_sub', 'A photo and a price become a poster, a post and an ad')} onPress={() => navigation.navigate('OfferMaker')} /> : null}
    {on?.festival ? <Row icon="gift" title={$t(K + 'fest', 'Festival planner')} sub={$t(K + 'fest_sub', 'Ready plans for Indian festivals, by state')} onPress={() => navigation.navigate('FestivalPlanner')} /> : null}
  </Card>;
}

function PhotoBox({ photo, onPick, lens, children, h = 320, quiet }: { /** the photo can be left out */ quiet?: boolean; photo: Photo | null; onPick: (p: Photo) => void; lens?: string; children?: React.ReactNode; h?: number }) {
  const [err, setErr] = useState<string | null>(null);
  const pick = async () => { setErr(null); try { const m = await pickMedia('gallery', 'images'); if (m) onPick({ uri: m.uri, mime: m.mime, name: m.name }); } catch (e: any) { setErr(e.message); } };
  const studioOn = useFeature('studioJobs');
  const fromStudio = async () => { setErr(null);      // Creative Studio (owner 19 Dec): a picture made in Studio, without saving it to the phone first
    try { const js = (await call<{ items: { id: string; status: string; out?: string }[] }>('GET', '/studio/jobs')).items.filter(j => j.status === 'done' && /\.(png|jpe?g|webp)$/i.test(j.out ?? ''));
      if (!js.length) { setErr($t(K + 'studio_none', 'No finished pictures in your Studio yet.')); return; }
      const one = await call<{ view?: string | null; out?: string }>('GET', `/studio/jobs/${encodeURIComponent(js[0].id)}`); const ext = (one.out ?? '').split('.').pop() ?? 'png';
      if (!one.view) { setErr($t(K + 'studio_wait', 'That picture is still being checked. Try again in a minute.')); return; }
      const name = `studio-${js[0].id}.${ext}`; let uri = mediaUri(one.view);
      if (Platform.OS !== 'web') { const F: any = await import('expo-file-system/legacy'); const r = await F.downloadAsync(uri, `${F.cacheDirectory}${name}`); if (r.status !== 200) throw new Error('That picture could not be opened. Try again.'); uri = madeFrom(r.uri, uri); }
      onPick({ uri, mime: ext === 'png' ? 'image/png' : ext === 'webp' ? 'image/webp' : 'image/jpeg', name });
    } catch (e: any) { setErr(e?.message ?? 'Not loaded'); } };
  return <>{photo ? <Card style={{ padding: 0, overflow: 'hidden' }}><Media uri={photo.uri} hue={30} lens={lens === 'none' ? undefined : lens} h={h}>{children}</Media></Card> : null}
    <Btn small={!!photo} kind={photo || quiet ? 'ghost' : 'prism'} icon="image" style={{ marginTop: photo ? 6 : 0, alignSelf: photo ? 'flex-end' : 'stretch' }} title={photo ? $t(K + 'change', 'Change photo') : quiet ? $t(K + 'add_opt', 'Add a photo (optional)') : $t(K + 'add', 'Add your photo')} onPress={pick} />{studioOn ? <Btn small kind="ghost" icon="layers" style={{ marginTop: 6, alignSelf: 'flex-end' }} title={$t(K + 'from_studio', 'Use my latest Studio picture')} onPress={fromStudio} /> : null}<Alert text={err} /></>;
}

// ---------------- offer maker ----------------
export function OfferMaker({ navigation }: any) {
  const { o, err: noOptions, retry } = useAdOptionsRead(), [photo, setPhoto] = useState<Photo | null>(null), [f, setF] = useState({ what: '', price: '', until: '' }), [d, setD] = useState(DESIGNS[0]), [ready, setReady] = useState(false), [tried, setTried] = useState(false);
  const [to, setTo] = useState({ post: true, story: true, ad: false }), [done, setDone] = useState({ post: false, story: false }), [busy, setBusy] = useState(false); const { toast, show } = useToast(); const uid = useSession(s => s.activeId);
  const [up, setUp] = useState<{ from: string; url: string } | null>(null); const hours = useLimit('blinkHours', 24);
  const title = $t(K + 'offer_h', 'New offer'); if (o === undefined || noOptions) return <Reading title={title} err={noOptions} retry={retry} />; if (!o?.on.offer) return <Off title={title} />;
  const no = offerProblem(f, !!photo), words = offerWords(f, d), line = offerLine(f);
  // Each part is remembered once it has gone out, so pressing Share again after a failure never sends the same thing twice.
  const share = async () => {
    if (busy || !photo) return; setBusy(true); let at = done;
    try {
      const url = up?.from === photo.uri ? up.url : (await uploadMedia(photo.uri, photo.mime, photo.name)).url; setUp({ from: photo.uri, url }); const lens = d.lens === 'none' ? null : d.lens;
      if (to.post && !at.post) { await postOnce({ kind: 'photo', text: line, mediaUrl: url, ...(lens ? { lens } : {}) }, `offer ${d.key} ${photo.uri} ${line}`, p => call('PUT', `/posts/${p.id}/canvas`, { stickers: words })); at = { ...at, post: true }; setDone(at); }
      if (to.story && !at.story) { const key = `offerstory:${uid}:${d.key} ${photo.uri} ${line}`; await call('POST', '/sparks', { id: retryId(key), text: line, mediaUrl: url, ...(lens ? { lens } : {}), hours: Math.min(24, hours), layers: words }); arrived(key); at = { ...at, story: true }; setDone(at); }
      if (to.ad) return navigation.replace('BusinessCampaignNew', { easy: { line, photo: url } });
      show($t(K + 'shared', 'Shared')); setTimeout(() => navigation.goBack(), 700);
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const fresh = () => setDone({ post: false, story: false });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={ready ? $t(K + 'offer_r', 'Your offer') : title} sub={ready ? $t(K + 'where', 'Choose where it goes') : $t(K + 's1', 'Step 1 of 2')} onBack={ready ? () => setReady(false) : undefined} />
    <PhotoBox photo={photo} onPick={p => { setPhoto(p); fresh(); }} lens={d.lens}>{no ? null : <CanvasText stickers={words} />}</PhotoBox>
    {!ready ? <>
      <Card style={{ marginTop: S.md }}><Field label={$t(K + 'what', 'What is it?')} value={f.what} onChangeText={what => { setF({ ...f, what }); fresh(); }} maxLength={40} placeholder={$t(K + 'what_eg', 'Ghee dosa')} />
        <Field label={$t(K + 'price', 'Price in rupees')} value={f.price} onChangeText={price => { setF({ ...f, price }); fresh(); }} keyboardType="decimal-pad" maxLength={10} placeholder="60" />
        <Text style={T.small}>{$t(K + 'until', 'Until')}</Text><View style={wrap}><Chip label={$t(K + 'no_end', 'No end')} active={!f.until} onPress={() => { setF({ ...f, until: '' }); fresh(); }} />{untilChoices().map(u => <Chip key={u.label} label={u.label} active={f.until === u.text} onPress={() => { setF({ ...f, until: u.text }); fresh(); }} />)}</View></Card>
      <Alert text={tried ? no : null} />
      <Btn style={{ marginTop: S.lg }} title={$t(K + 'make', 'Make my offer')} onPress={() => { setTried(true); if (!no) setReady(true); }} />
    </> : <>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginTop: S.md }}>{DESIGNS.map(x => <Chip key={x.key} label={x.name} active={x.key === d.key} onPress={() => { setD(x); fresh(); }} />)}</ScrollView>
      <Card style={{ marginTop: S.md }}><ToggleRow label={done.post ? $t(K + 'post_done', 'Post on Glow: done') : $t(K + 'post', 'Post on Glow')} value={to.post} onChange={post => setTo({ ...to, post })} />
        <ToggleRow label={done.story ? $t(K + 'story_done', 'Story: done') : $t(K + 'story', 'Story')} value={to.story} onChange={story => setTo({ ...to, story })} />
        {o.on.easy ? <><ToggleRow label={$t(K + 'ad', 'Paid ad')} value={to.ad} onChange={ad => setTo({ ...to, ad })} /><Text style={T.small}>{$t(K + 'ad_sub', 'You choose the place and the budget next. Our team checks it before it runs.')}</Text></> : null}</Card>
      <Btn style={{ marginTop: S.lg }} title={busy ? '…' : $t(K + 'share', 'Share')} icon="send" disabled={busy || !online() || (!to.post && !to.story && !to.ad)} onPress={share} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'own', 'Use your own photo and a price you will honour. The post stays up after the offer ends until you delete it.')}</Text></>}
  </Screen>{toast}</View>;
}

// ---------------- festival planner ----------------
export function FestivalPlanner({ navigation, route }: any) {
  const { o, err: noOptions, retry } = useAdOptionsRead(), [state, setState] = useState<string>(route?.params?.state ?? ''), [pick, setPick] = useState(!route?.params?.state), [l, setL] = useState<Festival[] | null>(null), [err, setErr] = useState<string | null>(null), [open, setOpen] = useState<Festival | null>(null), [n, again] = useState(0);
  const on = o?.on.festival === true, title = $t(K + 'fest', 'Festival planner');
  useEffect(() => { if (!on || pick) return; let live = true; setL(null); setErr(null); call<{ items: Festival[] }>('GET', `/business/festivals?state=${encodeURIComponent(state)}`).then(r => { if (live) setL(r.items); }, e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [on, state, pick, n]);
  if (o === undefined || noOptions) return <Reading title={title} err={noOptions} retry={retry} />; if (!on) return <Off title={title} />;
  if (open) return <OnePlan f={open} navigation={navigation} easy={o?.on.easy === true} onBack={() => setOpen(null)} />;
  return <Screen><Header title={title} sub={pick ? $t(K + 'pick_state', 'Choose your state') : stateName(state) ?? $t(K + 'india', 'All of India')} />
    {pick ? <Card><View style={wrap}><Chip label={$t(K + 'india', 'All of India')} active={!state} onPress={() => { setState(''); setPick(false); }} />{IN_STATES.map(s => <Chip key={s.code} label={s.name} active={state === s.code} onPress={() => { setState(s.code); setPick(false); }} />)}</View></Card> : <>
      {!l ? <LoadState loading={!err} err={err} onRetry={() => again(x => x + 1)} /> : !l.length ? <LoadState empty={$t(K + 'none', 'No checked festival dates for this state yet.')} /> : <Card>{l.map(f => <Row key={f.id} icon="gift" title={f.name} sub={`${dateText(f.date)} · ${awayText(f.daysAway)}`} onPress={() => setOpen(f)} />)}</Card>}
      <Btn kind="ghost" style={{ marginTop: S.md }} title={$t(K + 'other', 'Choose another state')} onPress={() => setPick(true)} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'checked', 'Our team checks each date before it appears here. Dates that follow the moon can still move by a day.')}</Text></>}</Screen>;
}

function OnePlan({ f, navigation, easy, onBack }: { f: Festival; navigation: any; easy: boolean; onBack: () => void }) {
  const briefs = useSwitch('partnerships'), [maxDays, setMaxDays] = useState(30), sched = useDefaults()?.glow?.schedulePosts !== false;
  useEffect(() => { let live = true; call<{ maxDays: number }>('GET', '/posts/scheduled').then(r => { if (live && r.maxDays) setMaxDays(r.maxDays); }, () => {}); return () => { live = false; }; }, []);      // the admin's own limit
  const [words, setWords] = useState<Record<string, string>>(() => Object.fromEntries(f.steps.map(s => [s.step, stepWords(s, f.name)]))), [off, setOff] = useState<string[]>([]), [made, setMade] = useState<string[]>([]), [photo, setPhoto] = useState<Photo | null>(null), [busy, setBusy] = useState(false); const { toast, show } = useToast(); const [up, setUp] = useState<{ from: string; url: string } | null>(null);
  const can = (s: Festival['steps'][number]) => sched && canPlan(s, maxDays), go = f.steps.filter(s => can(s) && !off.includes(s.step) && !made.includes(s.step) && words[s.step].trim());
  const make = async () => {
    if (busy || !go.length) return; setBusy(true); let n = 0;
    try { const url = photo ? up?.from === photo.uri ? up.url : (await uploadMedia(photo.uri, photo.mime, photo.name)).url : null; if (photo && url) setUp({ from: photo.uri, url });
      for (const s of go) { await postOnce({ kind: url ? 'photo' : 'thought', text: words[s.step].trim(), ...(url ? { mediaUrl: url } : {}), publishAt: postTime(s.date) }, `fest ${f.id} ${s.step} ${photo?.uri ?? ''} ${words[s.step]}`); n++; setMade(x => [...x, s.step]); }
      show($t(K + 'planned', '{n} posts planned').replace('{n}', String(n)));
    } catch (e: any) { show(n ? `${$t(K + 'some', '{n} planned, then:').replace('{n}', String(n))} ${e.message}` : e.message, 'err'); } finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen><Header title={f.name} sub={`${dateText(f.date)} · ${awayText(f.daysAway)}`} onBack={onBack} />
    {f.steps.map(s => { const ok = can(s), is = made.includes(s.step); return <Card key={s.step} style={{ marginBottom: S.md }}><ToggleRow label={`${stepTitle(s)} · ${dateText(s.date)}`} value={ok && !off.includes(s.step)} onChange={v => { if (ok) setOff(x => v ? x.filter(k => k !== s.step) : [...x, s.step]); }} />
      <Text style={T.small}>{is ? $t(K + 'is_planned', 'Planned. You find it under Scheduled posts.') : s.past ? $t(K + 'late', 'This day has passed.') : !ok ? sched ? $t(K + 'far', 'You can plan this one later: posts are planned at most {n} days ahead.').replace('{n}', String(maxDays)) : $t(K + 'no_sched', 'Planned posts are turned off right now.') : `${stepSub(s)}. ${$t(K + 'ten', 'Goes out at 10 in the morning.')}`}</Text>
      {ok && !is && !off.includes(s.step) ? <View style={{ marginTop: S.sm }}><Field label={$t(K + 'words', 'Words')} value={words[s.step]} onChangeText={v => setWords({ ...words, [s.step]: v })} multiline maxLength={300} /></View> : null}</Card>; })}
    <PhotoBox quiet photo={photo} onPick={setPhoto} h={200} />
    <Btn style={{ marginTop: S.md }} title={busy ? '…' : $t(K + 'make_posts', 'Make these posts')} disabled={busy || !go.length || !online()} onPress={make} />
    {easy && f.daysAway > 0 ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'also_ad', 'Make an ad for it too')} onPress={() => navigation.navigate('BusinessCampaignNew', { easy: { line: `${f.name}: ${words.early}`.slice(0, 80) } })} /> : null}
    {briefs && f.daysAway > 0 ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'ask_creators', 'Ask creators for posts')} onPress={() => navigation.navigate('Marketplace', { tab: 'offers', brief: { title: f.name, body: `${f.name}, ${dateText(f.date)}. ${words[f.steps[0]?.step] ?? ''}`.trim() } })} /> : null}
    {made.length ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'see', 'See planned posts')} onPress={() => navigation.navigate('Scheduled')} /> : null}</Screen>{toast}</View>;
}

// ---------------- reach and budget ----------------
/** Asked a moment after the last change. `body` is what the ad would be saved as; null while it isn't complete. */
export function ReachCard({ body }: { body: Record<string, unknown> | null }) {
  const on = useAdOptions()?.on.reach === true, key = body ? JSON.stringify(body) : ''; const [r, setR] = useState<Reach | null>(null), [err, setErr] = useState(false);
  useEffect(() => { setErr(false); if (!on || !key) return setR(null); let live = true; const h = setTimeout(() => call<Reach>('POST', '/business/campaigns/reach', JSON.parse(key)).then(x => { if (live) setR(x); }, () => { if (live) { setR(null); setErr(true); } }), 600); return () => { live = false; clearTimeout(h); }; }, [on, key]);
  if (!on || !key) return null; const line = (a: string, b: string) => <View style={{ flexDirection: 'row', gap: S.md, paddingVertical: vsp(4) }}><Text style={[T.small, { flex: 1 }]}>{a}</Text><Text style={T.body}>{b}</Text></View>;
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'how_many', 'How many may see it?')}</Text>
    {!r ? <Text style={T.small}>{err ? $t(K + 'reach_err', 'The estimate couldn’t be read. You can go on without it.') : $t(K + 'reach_wait', 'Working it out…')}</Text> : <View accessibilityLiveRegion="polite">
      {peopleText(r) ? line($t(K + 'people', 'People who may see it'), peopleText(r)!) : <Text style={[T.small, { marginTop: 4 }]}>{noReach(r.why)}</Text>}
      {line($t(K + 'days', 'Days'), String(r.days))}{line($t(K + 'most', 'Most you will pay'), rupees(r.most))}<Text style={T.small}>{$t(K + 'promise', 'An estimate, not a promise.')}</Text></View>}</Card>;
}

// ---------------- two versions ----------------
export function VersionsCard({ id }: { id: string }) {
  const on = useAdOptions()?.on.versions === true, url = `/business/campaigns/${encodeURIComponent(id)}/two-versions`; const [v, setV] = useState<Versions | null>(null), [two, setTwo] = useState<string[]>([]), [days, setDays] = useState(5), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (!on) return; let live = true; call<Versions>('GET', url).then(x => { if (live) setV(x); }, e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [on, url]);
  if (!on || (!v && !err)) return null; const t = v?.test;
  const send = async (method: 'POST', path: string, b: object) => { if (busy) return; setBusy(true); setErr(null); try { setV(await call<Versions>(method, path, b)); setTwo([]); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const tap = (x: string) => setTwo(l => l.includes(x) ? l.filter(y => y !== x) : [...l, x].slice(-2)); const live = t && t.status !== 'ended';
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'two', 'Try two versions')}</Text>
    {t ? <View accessibilityLiveRegion="polite"><Text style={T.small}>{t.status === 'running' ? $t(K + 'day_n', 'Day {a} of {b}').replace('{a}', String(t.day)).replace('{b}', String(t.days)) : t.status === 'ended' ? $t(K + 'ended', 'The test has ended') : ''}</Text>
      {t.versions.map(x => <View key={x.id} style={{ marginTop: S.sm }}><Text style={T.body}>{`${x.key}: ${x.title || $t(K + 'no_title', 'Ad without a title')}`}</Text>
        {x.views === null ? null : <><View accessible={false} style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 4 }}><View style={{ height: 8, borderRadius: 4, backgroundColor: C.violet, width: `${Math.round(100 * (x.taps ?? 0) / Math.max(1, ...t.versions.map(y => y.taps ?? 0)))}%` }} /></View><Text style={T.small}>{tapsText(x)}</Text></>}</View>)}
      <Text style={[T.body, { marginTop: S.sm }]}>{testText(t)}</Text></View> : null}
    {live ? <View style={wrap}>{t.status === 'running' ? t.versions.filter(x => x.live).map(x => <Btn key={x.id} small kind={t.ahead === x.key ? 'prism' : 'ghost'} disabled={busy} title={$t(K + 'use', 'Use {v} now').replace('{v}', x.key)} onPress={() => send('POST', `${url}/use`, { use: x.id })} />) : null}
      <Btn small kind="ghost" disabled={busy} title={t.status === 'running' ? $t(K + 'stop', 'Stop the test') : $t(K + 'all_again', 'Show all my ads again')} onPress={() => send('POST', `${url}/end`, {})} /></View>
      : v && v.ads.length >= 2 ? <><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'choose2', 'Choose two of your approved ads. Each person sees only one of them.')}</Text><View style={wrap}>{v.ads.map(x => <Chip key={x.id} label={x.title || x.format} active={two.includes(x.id)} onPress={() => tap(x.id)} />)}</View>
        <View style={wrap}>{[3, 5, 7, 14].filter(n => n <= v.maxDays).map(n => <Chip key={n} label={$t(K + 'n_days', '{n} days').replace('{n}', String(n))} active={days === n} onPress={() => setDays(n)} />)}</View>
        <Btn small style={{ alignSelf: 'flex-start', marginTop: S.sm }} disabled={busy || two.length !== 2} title={$t(K + 'start', 'Start the test')} onPress={() => send('POST', url, { a: two[0], b: two[1], days })} /></>
      : v ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'need2', 'You need two approved ads in this campaign. Add a second one, and you can compare them.')}</Text> : null}
    <Alert text={err} /></Card>;
}
