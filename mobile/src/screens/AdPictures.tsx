// Ad pictures and short ad videos (owner's yes 16 Dec 2026; server switches adPictures and adPictureVideo, OFF). One sentence and the person's own photos become ads.
// The layouts are drawn on the phone (lib/adPicture); the server reads the sentence, cuts the photo and moves the finished parts. No price, offer or place is ever added.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { usePageWindow } from '../lib/pageWidth';
import { Image, PanResponder, Platform, Pressable, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import * as Clipboard from 'expo-clipboard';
import { S, T, C } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { DesignSheet, type SheetRef } from '../components/DesignSheet';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { useAdOptions } from '../ads/shopAd';
import { madeFrom, noteMine } from '../lib/mineMark';
import { PersonPick } from '../components/PersonPick';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { thin } from '../lib/magicEdit';
import { savePng, saveFile } from '../lib/savePng';
import { askFrom, askLine, canMake, canPay, leftLine, newIdem, type MakerState, type MakerStatus, type PriceAsk } from '../lib/maker';
import { cleanLine } from '../lib/cleanSave';
import { rupeeText } from '../lib/applyFee';
import { useMakerSave } from '../lib/makerSave';
import { usePhotoPair } from '../engines/photoPair';
import { useVoiceRecorder, VoicePlayer } from '../chat/VoiceNote';
import { AD_DESIGNS, AD_SIZES, EFFECTS, LOOKS, PHOTOS_MOST, PHOTO_LOOKS, SECONDS, SIZES, adParts, allOps, asLine, asText, factsOf, liftOf, markOp, type AdMark, marksOf, newDraftId, pixels, problem, type AdDesign, type AdRead, type AdSize, type AdWords, type Stroke } from '../lib/adPicture';

const K = 'app.screens.AdPictures.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
/** One photo: the file that was added, and the picture made from it (cut out, or whole with a look). */
type Pic = { url: string; uri: string; show?: string; look: string; whole: boolean; keep: Stroke[]; drop: Stroke[] };
type Draft = AdWords & { id: string; text: string; design: string; colour: string; look: string; whole: boolean; sizes: AdSize[]; effect: string; sec: number; sound: string | null; photos: { url: string; show: string; /** the own avatar is in it */ avatar?: boolean }[] };
type Found = { designs: { id: string; set: string; name: string }[]; sets: Record<string, any>; ads: { id: string; campaignId: string; title: string }[] };
const EMPTY = { title: '', facts: '', price: '', unit: '', shop: '' }; const clean = (b64: string) => b64.replace(/\s/g, '').replace(/^data:image\/png;base64,/, '');

export function AdPictures({ navigation, route }: any) {
  const [m, setM] = useState<MakerState | null>(null), [err, setErr] = useState<string | null>(null); const { toast, show } = useToast(); const { width } = usePageWindow();
  const easy = useAdOptions()?.on.easy === true, adOpen = useConfig(c => sectionOn('BusinessCampaignNew', c.cfg.features as any)) && easy;      // only the easy ad takes a ready picture
  const [text, setText] = useState(String(route?.params?.text ?? '').slice(0, 300)), [f, setF] = useState(EMPTY), [read, setRead] = useState(false), [busy, setBusy] = useState('');
  const [pics, setPics] = useState<Pic[]>([]), [at, setAt] = useState(0), [touch, setTouch] = useState(false); const [design, setDesign] = useState<AdDesign>('shelf'), [colour, setColour] = useState('sky'), [size, setSize] = useState<AdSize>('post'), [all, setAll] = useState(false);
  const photoPair = usePhotoPair('ads');
  const [effect, setEffect] = useState('drop'), [sec, setSec] = useState(6), [sounds, setSounds] = useState<{ id: string; title: string; source: string }[]>([]), [sound, setSound] = useState<string | null>(null), [voice, setVoice] = useState<{ uri: string; url: string; sec: number } | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]), [q, setQ] = useState(''), [found, setFound] = useState<Found | null>(null); const draft = useRef(newDraftId()); const live = useRef(true); useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const load = () => { setErr(null); call<MakerState>('GET', '/maker').then(setM, e => setErr(e?.message ?? 'Could not load')); call<{ items: Draft[] }>('GET', '/ads/pictures/drafts').then(r => setDrafts(r.items), () => {}); };
  useEffect(load, []); const vid = m?.advid?.on === true;
  useEffect(() => { if (vid) call<{ items: { id: string; title: string; source: string }[] }>('GET', '/sounds').then(r => setSounds(r.items.filter(x => x.source === 'library').slice(0, 12)), () => {}); }, [vid]);

  const words: AdWords = useMemo(() => ({ ...f, facts: factsOf(f.facts) }), [f]); const pic = pics[Math.min(at, pics.length - 1)]; const uriOf = (p?: Pic) => (p ? showUrl(p.show) ?? p.uri : undefined);
  // The LoopVib mark, or the shop's own words if the admin allows them. Taken off for one ad, it stays off for every size and the video of that ad.
  const [wm, setWm] = useState<{ mark: AdMark | null; ownAllowed?: boolean; clean: MakerStatus | null } | null>(null), [own, setOwn] = useState(false), [bare, setBare] = useState(false), [wmAsk, setWmAsk] = useState<PriceAsk | null>(null); const adId = useRef(newIdem()); const mark = bare ? null : wm?.mark ?? null; const ownWords = own ? f.shop.trim() : ''; const markUri = mark ? `data:image/png;base64,${mark.png}` : null;
  useEffect(() => { let on = true; const h = setTimeout(() => call<{ mark: AdMark | null; ownAllowed?: boolean; clean: MakerStatus | null }>('GET', `/ads/pictures/mark?own=${encodeURIComponent(ownWords)}`).then(x => { if (on) setWm(x); }, () => {}), ownWords ? 600 : 0); return () => { on = false; clearTimeout(h); }; }, [ownWords]);
  const parts = useMemo(() => adParts(size, design, colour, words, !!pic, liftOf(size, mark)), [size, design, colour, words, !!pic, mark]); const ops = useMemo(() => [...allOps(parts), ...markOp(size, mark)], [parts, mark]);
  const main = useRef<SheetRef>(null); const more = useRef<Record<string, SheetRef | null>>({});
  const draw = async (r: SheetRef | null | undefined, s: AdSize, scale = 1) => { if (!r) throw new Error($t(K + 'not_ready', 'The picture is still loading. Please try again.')); const p = pixels(s); return clean(await r.png(Math.round(p.width * scale), Math.round(p.height * scale))); };
  const common = { pdfKind: 'adpic', file: () => 'ad-picture', px: pixels(size), sheet: main, navigation, show, from: () => pics.flatMap(p => [p.uri, p.url]) };
  const still = useMakerSave({ ...common, tool: 'adpic', onStatus: s => setM(x => x && { ...x, adpic: s }), own: async as => {
    if (as !== 'png' || !all) return false; let n = 0;
    for (const s of AD_SIZES) if (await savePng(await draw(s === size ? main.current : more.current[s], s), `ad-${s}`)) n++;
    show($t(K + 'saved_n', '{n} pictures saved').replace('{n}', String(n))); return true; } });
  const moving = useMakerSave({ ...common, tool: 'advid', onStatus: s => setM(x => x && { ...x, advid: s }), own: async as => {
    const { w } = SIZES[size], k = w / SIZES[size].px; const body: any = { size, effect, sec, ad: adId.current, own: ownWords, ...(sound ? { sound } : {}), ...(voice ? { voice: voice.url } : {}) };
    if (pics.length > 1) { body.pages = []; for (let i = 0; i < pics.length; i++) body.pages.push(await draw(more.current[`p${i}`], size, k)); }
    else { body.layers = {}; for (const x of ['base', 'photo', 'words', 'price'] as const) if (parts[x].length) body.layers[x] = await draw(more.current[x], size, k); }
    const v = await call<{ mp4: string; seconds: number; sound: boolean; soundCredit?: string | null }>('POST', '/ads/pictures/video', body, 200000);
    if (as === 'post') { let uri = `data:video/mp4;base64,${v.mp4}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const x = new File(Paths.cache, `ad-${Date.now()}.mp4`); await x.write(v.mp4, { encoding: 'base64' }); uri = x.uri; } madeFrom(uri, ...pics.flatMap(p => [p.uri, p.url]));
      navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, mime: 'video/mp4', kind: 'video', name: 'ad.mp4', width: SIZES[size].w, height: SIZES[size].h, durationSec: v.seconds }] } }, { pop: true }); return true; }
    if (await saveFile(v.mp4, `ad-${size}`, 'mp4', 'video/mp4')) show((v.sound ? $t(K + 'saved_sound', 'Video saved: {n} seconds, with sound') : $t(K + 'saved_video', 'Video saved: {n} seconds, no sound')).replace('{n}', String(v.seconds))); return true; } });
  const fresh = () => { still.reset(); moving.reset(); adId.current = newIdem(); setBare(false); setWmAsk(null); };

  const go = async (name: string, fn: () => Promise<void>) => { if (busy) return; setBusy(name); try { await fn(); } catch (e: any) { if (live.current) show(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.'), 'err'); } finally { if (live.current) setBusy(''); } };
  const readIt = () => go('read', async () => { const r = await call<AdRead>('POST', '/ads/pictures/read', { text: text.trim() }); setF({ title: r.title, facts: r.facts.join(', '), price: r.price, unit: r.unit, shop: r.shop || f.shop }); setRead(true); fresh(); });
  /** Asks the server for this photo's picture again; the photo itself stays as it was. */
  const make = async (p: Pic): Promise<Pic> => { if (p.whole && p.look === 'plain') return { ...p, show: undefined }; const r = await call<{ show: string }>('POST', '/ads/pictures/cut', { url: p.url, look: p.look, whole: p.whole, keep: marksOf(p.keep), drop: marksOf(p.drop) }, 60000); return { ...p, show: r.show }; };
  const change = (p: Partial<Pic>) => pic && go('photo', async () => { const i = pics.indexOf(pic), n = await make({ ...pic, ...p }); if (live.current) setPics(l => l.map((x, j) => (j === i ? n : x))); });
  const add = (from: 'gallery' | 'camera') => go('photo', async () => { const x = await pickMedia(from, 'images'); if (!x) return; const url = (await uploadMedia(x.uri, x.mime, x.name)).url.split('?')[0]; let p: Pic = { url, uri: x.uri, look: 'plain', whole: x.clear === true, keep: [], drop: [] };
    try { p = await make(p); } catch (e: any) { if (e?.status !== 422) throw e; p = { ...p, whole: true }; show($t(K + 'whole_used', 'Nothing stood out in this photo, so the whole photo is used.')); }      // nothing stands out: the whole photo, and it says so
    if (live.current) { setPics(l => [...l, p].slice(0, PHOTOS_MOST)); setAt(pics.length); fresh(); } });
  const unmark = (payPaise?: number) => go('mark', async () => { try { const x = await call<{ clean: MakerStatus | null }>('POST', '/ads/pictures/unmark', { idem: adId.current, ...(payPaise ? { payPaise } : {}) }); setBare(true); setWmAsk(null); if (x.clean) setWm(w => w && { ...w, clean: x.clean }); } catch (e: any) { const p = askFrom(e?.status, e?.body); if (!p) throw e; setWmAsk(p); } });
  const keepDraft = () => go('draft', async () => { const d = { text, ...f, facts: words.facts, design, colour, look: pic?.look ?? '', whole: pic?.whole ?? false, sizes: [size], effect, sec, sound, photos: pics.map(p => p.url) }; await call('PUT', `/ads/pictures/drafts/${draft.current}`, d); show($t(K + 'draft_ok', 'Kept. You can go on later, here or on the website.')); });
  const open = (d: Draft) => go('photo', async () => { draft.current = d.id; setText(d.text); setF({ title: d.title, facts: d.facts.join(', '), price: d.price, unit: d.unit, shop: d.shop }); setRead(true); if (AD_DESIGNS.some(x => x.key === d.design)) setDesign(d.design as AdDesign); setColour(d.colour || 'sky'); if (d.sizes[0]) setSize(d.sizes[0]); if (EFFECTS.some(x => x[0] === d.effect)) setEffect(d.effect); setSec(d.sec); setSound(d.sound); fresh(); setDrafts([]);
    const l: Pic[] = []; for (const p of d.photos) { const x: Pic = { url: p.url, uri: showUrl(p.show) ?? '', look: d.look || 'plain', whole: d.whole, keep: [], drop: [] }; if (p.avatar && x.uri) noteMine(x.uri); l.push(await make(x).catch(() => ({ ...x, whole: true, look: 'plain' }))); } if (live.current) { setPics(l); setAt(0); } });
  const drop = (id: string) => go('draft', async () => { await call('DELETE', `/ads/pictures/drafts/${id}`); setDrafts(l => l.filter(d => d.id !== id)); });
  const search = () => go('find', async () => setFound(await call<Found>('GET', `/ads/pictures/find?q=${encodeURIComponent(q.trim())}`)));
  const asAd = () => go('ad', async () => { const png = await draw(main.current, size); let uri = `data:image/png;base64,${png}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const x = new File(Paths.cache, `ad-${Date.now()}.png`); await x.write(png, { encoding: 'base64' }); uri = x.uri; } madeFrom(uri, ...pics.flatMap(p => [p.uri, p.url]));
    const up = await uploadMedia(uri, 'image/png', 'ad.png'); navigation.navigate('BusinessCampaignNew', { easy: { line: asLine(words), photo: up.url } }); });
  const rec = useVoiceRecorder(async v => { await go('voice', async () => { const up = await uploadMedia(v.uri, 'audio/mp4', 'voice.m4a'); if (live.current) setVoice({ uri: v.uri, url: up.url.split('?')[0], sec: v.durationSec }); }); }, e => show(e, 'err'), 30);

  const title = $t(K + 'title', 'Ad pictures'); if (!m) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  if (!m.adpic?.on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'Ad pictures aren’t open right now.')} of={['adPictures']} /></Screen>;
  const no = problem(words), shown = Math.min(width - 48, size === 'wide' ? 520 : size === 'story' ? 260 : 360), working = !!busy || !!still.busy || !!moving.busy;
  const may = !no && !working && !still.ask && (still.counted || (canMake(m.adpic) && online())), mayVid = !no && !working && !moving.ask && online() && (moving.counted || (!!m.advid && canMake(m.advid)));
  const label = (t: string) => <Text style={[T.small, { marginTop: S.md }]}>{t}</Text>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'sub', 'Your words and your photo. We never add a price or an offer.')} />
    {drafts.length && !read ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'drafts', 'Go on with')}</Text>{drafts.slice(0, 5).map(d => <Row key={d.id} icon="image" title={d.title || d.text || title} sub={d.price || undefined} onPress={() => open(d)} right={<Btn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={working} onPress={() => drop(d.id)} />} />)}</Card> : null}
    <Card><Field label={$t(K + 'say', 'Say what you sell, in one sentence')} value={text} onChangeText={setText} multiline maxLength={300} placeholder={$t(K + 'say_eg', 'Idli batter, fresh at 6 am, ₹45 a litre, Selvi Foods')} />
      <Btn title={busy === 'read' ? '…' : $t(K + 'read', 'Make my ad')} icon="spark" disabled={working || text.trim().length < 4 || !online()} onPress={readIt} />
      {read ? null : <Btn kind="ghost" small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'by_hand', 'Write it by hand')} onPress={() => setRead(true)} />}</Card>
    {read ? <>
      <View accessibilityLabel={`${$t(K + 'preview', 'Your ad')}: ${asText(words)}`} style={{ alignSelf: 'center', marginTop: S.md, borderRadius: 14, overflow: 'hidden', borderWidth: 1, borderColor: C.line, opacity: busy === 'photo' ? 0.5 : 1 }}><DesignSheet ref={main} photo2Uri={markUri} ops={ops} w={SIZES[size].w} h={SIZES[size].h} shown={shown} photoUri={uriOf(pic)} /></View>
      <View style={wrap}>{AD_SIZES.map(s => <Chip key={s} label={`${$t(`${K}size_${s}`, SIZES[s].name)} ${SIZES[s].use}`} active={size === s} onPress={() => setSize(s)} />)}</View>
      <View style={wrap}>{AD_DESIGNS.map(d => <Chip key={d.key} label={$t(`${K}design_${d.key}`, d.name)} active={design === d.key} onPress={() => setDesign(d.key)} />)}</View>
      <View style={wrap}>{LOOKS.map(l => <Chip key={l.key} label={$t(`${K}colour_${l.key}`, l.name)} active={colour === l.key} onPress={() => setColour(l.key)} />)}{photoPair || colour.startsWith('photo:') ? <Chip icon="image" label={$t('app.engines.Colours.mine', 'From my photo')} active={colour.startsWith('photo:')} onPress={() => { if (photoPair) setColour(photoPair); }} /> : null}</View>

      <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'photos', 'Photos')}</Text>
        {pics.length ? <View style={wrap}>{pics.map((p, i) => <Pressable key={p.url} onPress={() => { setAt(i); setTouch(false); }} accessibilityRole="button" accessibilityState={{ selected: p === pic }} accessibilityLabel={$t(K + 'photo_n', 'Photo {n}').replace('{n}', String(i + 1))} style={{ borderRadius: 10, borderWidth: 2, borderColor: p === pic ? C.violet : C.line, overflow: 'hidden' }}><Image source={{ uri: uriOf(p) }} style={{ width: 60, height: 60 }} resizeMode="contain" /></Pressable>)}</View> : <Text style={T.small}>{$t(K + 'no_photo', 'No photo? Words are enough.')}</Text>}
        <View style={wrap}>{pics.length < PHOTOS_MOST ? <><Btn small icon="image" title={busy === 'photo' ? '…' : pics.length ? $t(K + 'add_more', 'Add another') : $t(K + 'add', 'Add your photo')} disabled={working || !online()} onPress={() => add('gallery')} />{Platform.OS !== 'web' ? <Btn small kind="ghost" icon="camera" title={$t(K + 'take', 'Take a photo')} disabled={working || !online()} onPress={() => add('camera')} /> : null}</> : null}
          {pic ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={working} onPress={() => { setPics(l => l.filter(p => p !== pic)); setAt(0); setTouch(false); }} /> : null}</View>{pics.length < PHOTOS_MOST ? <PersonPick place="pictures" then={() => add('gallery')} /> : null}
        {pic ? <><ToggleRow label={$t(K + 'cut', 'Cut it out of the background')} value={!pic.whole} onChange={v => { if (working) return; setTouch(false); change({ whole: !v }); }} />
          {!pic.whole ? <Btn small kind="ghost" icon="wand" style={{ alignSelf: 'flex-start' }} title={touch ? $t(K + 'close_touch', 'Close touch-up') : $t(K + 'touch', 'Touch up the edges')} disabled={working} onPress={() => setTouch(!touch)} /> : null}
          {touch && !pic.whole ? <TouchUp key={pic.url} pic={pic} most={Math.min(width - 80, 420)} busy={working} onDone={x => { setTouch(false); change(x); }} /> : null}
          {label($t(K + 'look', 'Look'))}<View style={wrap}>{PHOTO_LOOKS.map(([k, n]) => <Chip key={k} label={$t(`${K}look_${k}`, n)} active={pic.look === k} onPress={() => { if (!working && pic.look !== k) change({ look: k }); }} />)}</View></> : null}
      </Card>

      <Card style={{ marginTop: S.md }}><Field label={$t(K + 'what', 'What you sell')} value={f.title} maxLength={60} onChangeText={x => setF({ ...f, title: x })} /><Field label={$t(K + 'facts', 'Details, with commas between')} value={f.facts} maxLength={200} onChangeText={x => setF({ ...f, facts: x })} />
        <Field label={$t(K + 'price', 'Price, if you want one')} value={f.price} maxLength={24} onChangeText={x => setF({ ...f, price: x })} /><Field label={$t(K + 'unit', 'For how much, like “a litre”')} value={f.unit} maxLength={24} onChangeText={x => setF({ ...f, unit: x })} /><Field label={$t(K + 'shop', 'Your shop')} value={f.shop} maxLength={40} onChangeText={x => setF({ ...f, shop: x })} />
        <Text style={T.small}>{$t(K + 'own_words', 'Write in any language. Change anything before you save.')}</Text></Card>

      <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'picture', 'Picture')}</Text><ToggleRow label={$t(K + 'all_sizes', 'Save all four sizes together')} value={all} onChange={setAll} />
        {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{no}</Text> : null}
        <View style={wrap}><Btn icon="download" title={still.busy === 'png' ? '…' : $t(K + 'save', 'Save picture')} disabled={!may} onPress={() => still.save('png')} /><Btn kind="ink" icon="plus" title={still.busy === 'post' ? '…' : $t(K + 'post', 'Use in a post')} disabled={!may} onPress={() => still.save('post')} /><Btn kind="ghost" title={still.busy === 'pdf' ? '…' : $t(K + 'poster', 'Poster to print')} disabled={!may || !online()} onPress={() => still.save('pdf')} />
          {still.counted && adOpen ? <Btn kind="ghost" icon="chart" title={busy === 'ad' ? '…' : $t(K + 'as_ad', 'Use in a paid ad')} disabled={working || !!no || !online()} onPress={asAd} /> : null}<Btn kind="ghost" title={$t(K + 'copy', 'Copy the words')} disabled={!!no} onPress={async () => { await Clipboard.setStringAsync(asText(words)); show($t(K + 'copied', 'Copied')); }} /></View>
        <Text style={[T.small, { marginTop: S.sm }]}>{still.counted ? $t(K + 'counted', 'This ad is counted. Change it and save again as often as you like.') : leftLine(m.adpic)}</Text>{still.price}</Card>

      {wm?.mark ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'mark', 'Mark on the picture')}</Text>
        {bare ? <Text style={T.small}>{$t(K + 'mark_off', 'No mark on this ad, in any size or in its video.')}</Text> : <>
          {wm.ownAllowed && f.shop.trim() ? <ToggleRow label={$t(K + 'mark_own', 'Show my shop’s name instead of LoopVib')} value={own} onChange={setOwn} /> : null}
          {wm.clean ? <><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={busy === 'mark' ? '…' : $t(K + 'mark_take', 'Take the mark off this ad')} disabled={working || !online()} onPress={() => unmark()} /><Text style={T.small}>{cleanLine(wm.clean)}</Text></> : <Text style={T.small}>{$t(K + 'mark_note', 'A small mark stays at the bottom.')}</Text>}
          {wmAsk ? <View accessibilityLiveRegion="polite"><Text style={T.body}>{askLine(wmAsk)}</Text><View style={wrap}>{canPay(wmAsk) ? <Btn small icon="cash" title={`${$t(K + 'mark_pay', 'Pay and take it off')} · ${rupeeText(wmAsk.paise)}`} disabled={working} onPress={() => unmark(wmAsk.paise)} /> : null}<Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => setWmAsk(null)} /></View></View> : null}</>}</Card> : null}

      {vid ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'moving', 'Moving ad')}</Text>
        {pics.length > 1 ? <Text style={T.small}>{$t(K + 'pages_note', 'Your {n} photos follow one another.').replace('{n}', String(pics.length))}</Text> : null}
        <View style={wrap}>{EFFECTS.filter(e => pics.length < 2 || e[0] === 'page' || e[0] === 'zoom').map(([k, n]) => <Chip key={k} label={pics.length > 1 && k === 'zoom' ? $t(K + 'fade', 'Soft change') : $t(`${K}fx_${k}`, n)} active={effect === k || (pics.length > 1 && k === 'zoom' && effect !== 'page')} onPress={() => setEffect(k)} />)}</View>
        {label($t(K + 'secs', 'Seconds'))}<View style={wrap}>{SECONDS.map(n => <Chip key={n} label={String(n)} active={sec === n} onPress={() => setSec(n)} />)}</View>
        {label($t(K + 'sound', 'Sound'))}<View style={wrap}><Chip label={$t(K + 'no_sound', 'No sound')} active={!sound} onPress={() => setSound(null)} />{sounds.map(x => <Chip key={x.id} label={x.title} active={sound === x.id} onPress={() => setSound(x.id)} />)}</View>
        {Platform.OS !== 'web' || voice ? <>{label($t(K + 'voice', 'Your own voice'))}{voice ? <><VoicePlayer uri={voice.uri} me={false} durationSec={voice.sec} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t(K + 'voice_off', 'Remove my voice')} onPress={() => setVoice(null)} /></> : <Btn small kind="ghost" icon="mic" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={busy === 'voice' ? '…' : rec.on ? $t(K + 'voice_stop', 'Stop and use it') : $t(K + 'voice_start', 'Record, up to 30 seconds')} disabled={!rec.on && working} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />}</> : null}
        <View style={wrap}><Btn icon="download" title={moving.busy === 'video' ? '…' : $t(K + 'save_video', 'Save video')} disabled={!mayVid} onPress={() => moving.save('video')} /><Btn kind="ink" icon="plus" title={moving.busy === 'post' ? '…' : $t(K + 'post', 'Use in a post')} disabled={!mayVid} onPress={() => moving.save('post')} /></View>
        {moving.busy ? <Text accessibilityLiveRegion="polite" style={T.small}>{$t(K + 'making', 'Making your video. This can take a minute.')}</Text> : null}
        <Text style={[T.small, { marginTop: S.sm }]}>{moving.counted ? $t(K + 'counted_v', 'This video is counted. Save it again in another size, or with and without sound.') : m.advid ? leftLine(m.advid) : ''}</Text>{moving.price}
        <Text style={T.small}>{$t(K + 'video_note', 'The photo, the words and the price move. Nothing inside the photo moves by itself. Our server makes the video and keeps no copy.')}</Text></Card> : null}

      <View style={wrap}><Btn kind="ghost" title={busy === 'draft' ? '…' : $t(K + 'later', 'Keep for later')} disabled={working || !online()} onPress={keepDraft} /><Btn kind="ghost" title={$t(K + 'new', 'Start a new ad')} disabled={working} onPress={() => { draft.current = newDraftId(); setText(''); setF(EMPTY); setPics([]); setVoice(null); setRead(false); setTouch(false); fresh(); load(); }} /></View>
      {/* The same drawing again, out of sight: the other sizes, and the parts that move. They stay ready so a photo has time to open. */}
      <View pointerEvents="none" aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: -4000, top: 0, opacity: 0 }}>
        {all ? AD_SIZES.filter(s => s !== size).map(s => <DesignSheet key={s} ref={r => { more.current[s] = r; }} ops={[...allOps(adParts(s, design, colour, words, !!pic, liftOf(s, mark))), ...markOp(s, mark)]} photo2Uri={markUri} w={SIZES[s].w} h={SIZES[s].h} shown={120} photoUri={uriOf(pic)} />) : null}
        {vid && pics.length < 2 ? (['base', 'photo', 'words', 'price'] as const).map(x => <DesignSheet key={x} ref={r => { more.current[x] = r; }} ops={parts[x]} w={SIZES[size].w} h={SIZES[size].h} shown={120} photoUri={uriOf(pic)} />) : null}
        {vid && pics.length > 1 ? pics.map((p, i) => <DesignSheet key={p.url} ref={r => { more.current[`p${i}`] = r; }} ops={allOps(parts)} w={SIZES[size].w} h={SIZES[size].h} shown={120} photoUri={uriOf(p)} />) : null}
      </View>
    </> : null}
    <Card style={{ marginTop: S.md }}><Field label={$t(K + 'find', 'Find a design or an ad you made')} value={q} onChangeText={setQ} maxLength={60} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={busy === 'find' ? '…' : $t(K + 'find_go', 'Find')} disabled={working || !online()} onPress={search} />
      {found ? found.designs.length + found.ads.length ? <>{found.ads.map(a => <Row key={a.id} icon="chart" title={a.title || $t(K + 'ad', 'Ad')} sub={$t(K + 'your_ad', 'Your ad')} onPress={() => navigation.navigate('BusinessCampaign', { id: a.campaignId })} />)}{found.designs.map(d => <Row key={d.id} icon="layers" title={d.name} sub={$t(K + 'ready_design', 'Ready-made design')} onPress={() => navigation.navigate('DesignMaker', { template: { t: d, set: found.sets[d.set] } })} />)}</> : <Text style={T.small}>{$t(K + 'none', 'Nothing found. Try another word.')}</Text> : null}</Card>
  </Screen>{toast}</View>;
}

/** Paint over the photo: bring a part back, or take a part away. Only the marks are sent, the photo is not changed. */
function TouchUp({ pic, most, busy, onDone }: { pic: Pic; most: number; busy: boolean; onDone: (x: { keep: Stroke[]; drop: Stroke[] }) => void }) {
  const [ar, setAr] = useState(1), [mode, setMode] = useState<'keep' | 'drop'>('drop'), [size, setSize] = useState(0.04), [l, setL] = useState<(Stroke & { to: 'keep' | 'drop' })[]>(() => [...pic.keep.map(s => ({ ...s, to: 'keep' as const })), ...pic.drop.map(s => ({ ...s, to: 'drop' as const }))]), [, tick] = useState(0);
  useEffect(() => { Image.getSize(pic.uri, (a, b) => { if (a && b) setAr(a / b); }, () => {}); }, [pic.uri]); const h = Math.min(most / ar, 420), w = h * ar, long = Math.max(w, h); const cur = useRef<number[] | null>(null);
  const pt = (e: any) => [Math.max(0, Math.min(1, e.nativeEvent.locationX / w)), Math.max(0, Math.min(1, e.nativeEvent.locationY / h))];
  const pan = useMemo(() => PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onPanResponderGrant: e => { cur.current = pt(e); tick(n => n + 1); }, onPanResponderMove: e => { cur.current?.push(...pt(e)); tick(n => n + 1); },
    onPanResponderRelease: () => { const p = cur.current; cur.current = null; if (p) setL(x => [...x, { points: thin(p), size, to: mode }]); }, onPanResponderTerminate: () => { cur.current = null; tick(n => n + 1); } }), [w, h, size, mode]);
  const path = (p: number[]) => { let d = ''; for (let i = 0; i + 1 < p.length; i += 2) d += `${i ? 'L' : 'M'}${(p[i] * w).toFixed(1)} ${(p[i + 1] * h).toFixed(1)}`; return p.length === 2 ? `${d}l0.1 0` : d; };
  const line = (s: Stroke & { to: string }, i: number) => <Path key={i} d={path(s.points)} stroke={s.to === 'keep' ? '#2563EB' : '#E11D48'} strokeOpacity={0.5} strokeWidth={s.size * 2 * long} strokeLinecap="round" strokeLinejoin="round" fill="none" />;
  return <View style={{ marginTop: S.sm }}><Text style={T.small}>{$t(K + 'touch_how', 'Paint over a part. Blue brings it back, red takes it away.')}</Text>
    <View style={wrap}><Chip label={$t(K + 'take_away', 'Take away')} active={mode === 'drop'} onPress={() => setMode('drop')} /><Chip label={$t(K + 'bring_back', 'Bring back')} active={mode === 'keep'} onPress={() => setMode('keep')} />{([[$t(K + 'small', 'Small'), 0.02], [$t(K + 'medium', 'Medium'), 0.04], [$t(K + 'large', 'Large'), 0.08]] as [string, number][]).map(([n, v]) => <Chip key={v} label={n} active={size === v} onPress={() => setSize(v)} />)}</View>
    <View {...pan.panHandlers} accessibilityLabel={$t(K + 'paint_here', 'Your photo, paint here')} style={{ width: w, height: h, alignSelf: 'center', marginTop: S.sm, borderRadius: 8, overflow: 'hidden' }}><Image source={{ uri: pic.uri }} style={{ width: w, height: h }} /><View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0 }}><Svg width={w} height={h}>{l.map(line)}{cur.current ? line({ points: cur.current, size, to: mode }, 999) : null}</Svg></View></View>
    <View style={wrap}><Btn small title={$t(K + 'done', 'Done')} disabled={busy} onPress={() => { const only = (k: string) => l.filter(s => s.to === k).map(({ points, size: z }) => ({ points, size: z })); onDone({ keep: only('keep'), drop: only('drop') }); }} /><Btn small kind="ghost" title={$t(K + 'undo', 'Undo')} disabled={!l.length} onPress={() => setL(x => x.slice(0, -1))} /></View></View>;
}
