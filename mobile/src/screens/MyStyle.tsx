// My Style (owner yes 14 Dec 2026; server switch myStyle, OFF; adults only): colours, a week's dress plan, hair ideas and sizes from one's own photo.
// The photo is read and coloured on this phone (lib/styleCore, lib/glBake) and is never sent or kept; height and weight are typed and not kept. No mark for looks.
import { vfs } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, Platform, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from '../components/UI';
import { StateDropdown } from '../components/StateDropdown';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { call, online } from '../lib/api';
import { pickMedia } from '../lib/media';
import { Pixels, bakeFrag, readPhoto } from '../lib/glBake';
import { facesIn } from '../lib/faceCount';
import { canMake, leftLine } from '../lib/maker';
import { useMakerSave } from '../lib/makerSave';
import { setWeekly, syncWeekly, weeklyOn } from '../lib/styleWeekly';
import { StyleInfo, StylePick, dropStyle, loadStyle, saveStyle } from '../lib/styleSaved';
import { AREA, Area, BOTTOMS, FACES, Fit, HAIR_COLOURS, HAIR_TYPES, OCCASIONS, PAGE, PAGE_PX, Part, RGB, Seeds, TINT, TONES, Tone, Wear, Who, colourAt, colourName, faceOf, hairLines, hairStyles, maskOf, matchOf, outfit, pageOps, pairsFor, profileCode, rgb, seasonOf, sizes, spots, stateCode, tintOf, toneOf, wearLines, weekNo, weekOf, hex } from '../lib/styleCore';

const K = 'app.screens.MyStyle.'; const slug = (s: string) => s.toLowerCase().replace(/[^a-z]+/g, '_').replace(/^_|_$/g, ''); const say = (s: string) => $t(`${K}w_${slug(s)}`, s);
const PARTS: [Part, string][] = [['skin', 'Skin'], ['hair', 'Hair'], ['top', 'Top'], ['bottom', 'Bottom']]; const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, alignItems: 'center' as const, gap: 8 };
type Pic = { uri: string; w: number; h: number };
const Head = ({ s }: { s: string }) => <Text accessibilityRole="header" style={[T.h2, { marginTop: S.lg, marginBottom: S.sm }]}>{s}</Text>;
const Lines = ({ rows }: { rows: [string, string][] }) => <View style={{ gap: 10 }}>{rows.map(([a, b]) => <View key={a}><Text style={[T.small, { color: C.inkSoft }]}>{say(a)}</Text><Text style={T.body}>{b}</Text></View>)}</View>;
function Dots({ list, on, onPick, name }: { list: string[]; on?: string; onPick?: (c: string) => void; name: (c: string) => string }) {
  return <View style={row}>{list.map(c => { const dot = <View style={{ width: 34, height: 34, borderRadius: 17, backgroundColor: c, borderWidth: on === c ? 3 : 1, borderColor: on === c ? C.ink : C.inkSoft }} />;
    return <Pressable key={c} disabled={!onPick} onPress={() => onPick?.(c)} accessibilityRole={onPick ? 'button' : 'text'} accessibilityLabel={name(c)} accessibilityState={{ selected: on === c }} style={{ minWidth: 58, minHeight: 44, alignItems: 'center' }}>{dot}<Text style={[T.small, { fontSize: vfs(11) }]}>{name(c)}</Text></Pressable>; })}</View>;
}
export function MyStyle({ navigation, route }: any) {
  const from: string = stateCode(route?.params?.state); const [weekly, setWeeklyOn] = useState(false); useEffect(() => { weeklyOn().then(setWeeklyOn); }, []);
  const [d, setD] = useState<StyleInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [off, setOff] = useState(''); const [ready, setReady] = useState(false);
  const [pick, setPick] = useState<StylePick>({ tone: 'Neutral', face: 'Oval', hair: 'Straight', who: 'Men', state: '', place: 'daily' }); const { tone, face, hair, who, state, place } = pick; const set = (p: Partial<StylePick>) => setPick(x => ({ ...x, ...p }));
  const [season, setSeason] = useState(''); const [shift, setShift] = useState(0); const [occ, setOcc] = useState('Work'); const [ht, setHt] = useState(''); const [wt, setWt] = useState(''); const [fit, setFit] = useState<Fit>('Regular'); const [withPic, setWithPic] = useState(true);
  const [pic, setPic] = useState<Pic | null>(null); const [px, setPx] = useState<Pixels | null>(null); const [seeds, setSeeds] = useState<Seeds>({}); const [part, setPart] = useState<Part>('skin'); const [area, setArea] = useState<Area>('normal'); const [wear, setWear] = useState<Wear>({}); const [paint, setPaint] = useState<'top' | 'bottom' | 'hair'>('top');
  const [made, setMade] = useState<string | null>(null); const [orig, setOrig] = useState(false); const [note, setNote] = useState(''); const job = useRef(0); const sheet = useRef<SheetRef>(null); const { toast, show } = useToast(); const { width } = useWindowDimensions();
  const load = async () => { setErr(null); const had = await loadStyle(); setPick(x => ({ ...x, ...had.pick, ...(from ? { state: from } : {}) })); setReady(true);
    try { const i = await call<StyleInfo>('GET', '/style'); setD(i); setPick(x => (x.state ? x : { ...x, state: stateCode(i.state) })); } catch (e: any) { if (e?.status === 403) { dropStyle(); setOff(e.message || ' '); } else if (had.info) setD(had.info); else setErr(e?.message ?? 'Could not load'); } };
  useEffect(() => { load(); }, []); useEffect(() => { if (ready && d) saveStyle({ info: d, pick }).then(() => syncWeekly()); }, [pick, d, ready]);
  const { busy, ask, counted, save, reset, price } = useMakerSave({ tool: 'style', pdfKind: 'style', file: () => 'my-style', from: () => [pic?.uri], px: PAGE_PX, sheet, navigation, show, onStatus: s => setD(x => (x ? { ...x, status: s } : x)) });
  const seen = useMemo(() => { const o: Partial<Record<Part, RGB>> = {}; if (px) for (const [k] of PARTS) { const s = seeds[k]?.[0]; if (s) o[k] = colourAt(px, s); } return o; }, [px, seeds]);
  const mask = useMemo(() => (px ? maskOf(px, seeds, area) : null), [px, seeds, area]);
  useEffect(() => { const n = ++job.current; if (!pic || !mask || !Object.values(wear).some(Boolean)) { setMade(null); return; }
    bakeFrag(pic.uri, pic.w, pic.h, TINT, tintOf(wear, seen), 1100, mask).then(r => { if (n === job.current) setMade(r.uri); }).catch(e => { if (n === job.current) show(e?.message ?? 'Not made. Please try another photo.', 'err'); }); }, [pic, mask, wear]);
  const choose = async (from: 'gallery' | 'camera') => { try { const m = await pickMedia(from, 'images'); if (!m) return; const p = { uri: m.uri, w: m.width || 0, h: m.height || 0 };
    const f = facesIn(p.uri); if (f && f.length > 1) { show($t(K + 'one_person', 'More than one person is in this photo. Choose one with only you.'), 'err'); return; }
    const c = await readPhoto(p.uri, p.w, p.h, 320); setPic(p); setPx(c); setWear({}); setMade(null); setOrig(false); reset(); const one = f?.[0];
    if (!one || !p.w) { setSeeds({}); setPart('skin'); setNote($t(K + 'tap_all', 'Tap your cheek on the photo, then choose Hair, Top and Bottom and tap each one.')); return; }
    const at = spots({ x: one.x / p.w, y: one.y / p.h, w: one.w / p.w, h: one.h / p.h }); setSeeds(Object.fromEntries(Object.entries(at).map(([k, v]) => [k, [v]]))); const sk = at.skin ? colourAt(c, at.skin) : null, fs = faceOf(one.outline); set({ ...(sk ? { tone: toneOf(sk) } : {}), ...(fs ? { face: fs } : {}) }); setPart('top');
    setNote($t(K + 'first_guess', 'These are first guesses. Light changes colours in a photo. Tap the photo to correct a part.'));
  } catch (e: any) { show(e?.message ?? 'This photo could not be opened', 'err'); } };
  const tap = (x: number, y: number) => { if (!px) return; const at = { x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)) }; setSeeds(s => ({ ...s, [part]: part === 'skin' ? [at] : [...(s[part] ?? []), at].slice(-5) })); if (part === 'skin') set({ tone: toneOf(colourAt(px, at)) }); };
  const title = $t(K + 'title', 'My Style'); if (off) return <Screen><Header title={title} /><Text style={T.body}>{off.trim() || $t(K + 'off', "My Style isn't available right now.")}</Text></Screen>;
  const parts = d?.parts ?? {}, on = (k: string) => parts[k] !== false; const month = new Date(Date.now() + 19_800_000).getUTCMonth() + 1; const sea = d ? season || seasonOf(d, state, month) : ''; const n = weekNo(Date.now()) + shift; const week = weekOf(tone, who, n); const size = sizes(ht, wt, fit, who); const W = Math.min(width - 48, 420), half = Math.floor((W - 8) / 2);
  const topNow = wear.top ?? (seen.top ? hex(seen.top) : ''); const tips = d && on('season') ? wearLines(d, sea, place, state, who, tone) : []; const hairs = on('hair') ? hairLines(face, who, hair).map(say) : []; const skinHex = seen.skin ? hex(seen.skin) : '#b98a66', hairHex = wear.hair ?? (seen.hair ? hex(seen.hair) : '#241c18');
  const H = pic && px ? W * px.h / px.w : 0; const put = (k: 'top' | 'bottom' | 'hair', c: string) => { setWear(w => ({ ...w, [k]: w[k] === c ? undefined : c })); setOrig(false); };
  const photoOnPage = withPic && !!pic; const ops = pageOps({ photo: photoOnPage, tone, week: on('week') ? week : null, lines: tips.map(([a, b]) => [say(a), b]), hair: hairs, when: d ? `${who === 'Men' ? say('Men') : say('Women')}, ${d.seasons[sea]?.name ?? ''}, ${d.places[place]?.name ?? ''}` : '', words: { title, good: $t(K + 'good', 'Good near your face'), less: $t(K + 'less', 'Use less near the face'), week: $t(K + 'week', 'Dress plan for the week'), hair: $t(K + 'hair', 'Hair and glasses') } });
  const go = !!d && !busy && !ask && (counted || (canMake(d.status) && online())) && (!photoOnPage || !Object.values(wear).some(Boolean) || !!made);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'sub', 'Your photo stays on this phone. Only you see this page.')} />
    <LoadState loading={!d && !err} err={d ? null : err} onRetry={load} />
    {d ? <>
      <View style={[row, { marginBottom: S.md }]}>{(['Men', 'Women'] as Who[]).map(w => <Chip key={w} label={w === 'Men' ? $t(K + 'mens', "Men's clothes") : $t(K + 'womens', "Women's clothes")} active={who === w} onPress={() => set({ who: w })} />)}</View>
      {on('photo') ? <>
        <View style={[row, { marginBottom: S.md }]}><Btn small kind={pic ? 'ghost' : undefined} icon="image" title={pic ? $t(K + 'change', 'Change photo') : $t(K + 'choose', 'Choose your photo')} onPress={() => choose('gallery')} />{Platform.OS !== 'web' ? <Btn small kind="ghost" icon="camera" title={$t(K + 'take', 'Take a photo')} onPress={() => choose('camera')} /> : null}</View>
        {pic && px ? <>
          <Pressable accessibilityRole="image" accessibilityLabel={$t(K + 'photo_label', 'Your photo. Tap a part to choose it.')} onPress={e => { const ne: any = e.nativeEvent; tap((ne.locationX ?? ne.offsetX) / W, (ne.locationY ?? ne.offsetY) / H); }} style={{ width: W, height: H, alignSelf: 'center', borderRadius: 14, overflow: 'hidden' }}>
            <Image source={{ uri: !orig && made ? made : pic.uri }} style={{ width: W, height: H, pointerEvents: 'none' } as any} />
            {PARTS.flatMap(([k]) => (seeds[k] ?? []).map((s, i) => <View key={k + i} style={{ position: 'absolute', pointerEvents: 'none', left: s.x * W - 6, top: s.y * H - 6, width: 12, height: 12, borderRadius: 6, borderWidth: 2, borderColor: part === k ? '#FFD23F' : '#FFFFFF', backgroundColor: '#1F5CFF' } as any} />))}
          </Pressable>
          <Text style={[T.small, { marginVertical: S.sm }]}>{note}</Text>
          <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'tap_part', 'Choose a part, then tap it on the photo. Tap again where a bit was missed.')}</Text>
          <View style={row}>{PARTS.map(([k, l]) => <Chip key={k} label={seen[k] ? `${say(l)}: ${say(colourName(seen[k]!)).toLowerCase()}` : say(l)} active={part === k} onPress={() => { setPart(k); if (k !== 'skin') setPaint(k); }} />)}{seeds[part]?.length ? <Btn small kind="ghost" title={$t(K + 'clear_part', 'Clear this part')} onPress={() => { setSeeds(s => ({ ...s, [part]: undefined })); if (part !== 'skin') setWear(w => ({ ...w, [part]: undefined })); }} /> : null}</View>
        </> : <Card><Text style={T.body}>{$t(K + 'start', 'Use a photo of only you, standing straight, in daylight. You can also skip the photo and choose by hand.')}</Text></Card>}
      </> : null}
      <Head s={$t(K + 'tone_head', 'Your skin tone group')} /><View style={row}>{(Object.keys(TONES) as Tone[]).map(t => <Chip key={t} label={say(t)} active={tone === t} onPress={() => set({ tone: t })} />)}</View>
      <Head s={on('recolour') && on('photo') && pic ? $t(K + 'try_head', 'Try new colours on your photo') : $t(K + 'colours_head', 'Your colours')} />
      {on('recolour') && on('photo') && pic ? <>
        <View style={[row, { marginBottom: S.sm }]}>{([['top', 'Top'], ['bottom', 'Bottom'], ['hair', 'Hair']] as const).map(([k, l]) => <Chip key={k} label={say(l)} active={paint === k} onPress={() => setPaint(k)} />)}</View>
        {seeds[paint]?.length ? <Dots list={paint === 'hair' ? Object.keys(HAIR_COLOURS) : paint === 'bottom' ? BOTTOMS.map(b => b[0]) : TONES[tone].good} on={wear[paint]} onPick={c => put(paint, c)} name={c => say(HAIR_COLOURS[c] ?? (paint === 'bottom' ? BOTTOMS.find(b => b[0] === c)?.[1] : undefined) ?? colourName(rgb(c)))} /> : <Text style={T.small}>{$t(K + 'tap_first', 'First tap this part on the photo.')}</Text>}
        {Object.values(wear).some(Boolean) ? <><View style={[row, { marginTop: S.sm }]}><Chip label={$t(K + 'new', 'New colours')} active={!orig} onPress={() => setOrig(false)} /><Chip label={$t(K + 'original', 'Original')} active={orig} onPress={() => setOrig(true)} /><Btn small kind="ghost" title={$t(K + 'undo', 'Original colours again')} onPress={() => setWear({})} /></View>
          <Text style={[T.small, { marginTop: S.sm, marginBottom: 6 }]}>{$t(K + 'area', 'If too much or too little changes colour')}</Text><View style={row}>{(Object.keys(AREA) as Area[]).map(a => <Chip key={a} label={a === 'small' ? $t(K + 'a_small', 'Less area') : a === 'large' ? $t(K + 'a_large', 'More area') : $t(K + 'a_normal', 'Normal')} active={area === a} onPress={() => setArea(a)} />)}</View></> : null}
      </> : <Dots list={TONES[tone].good} name={c => say(colourName(rgb(c)))} />}
      <Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'less', 'Use less near the face')}</Text><Dots list={TONES[tone].less} name={c => say(colourName(rgb(c)))} />
      {topNow ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t(K + 'match', 'Top colour match')}: {say(matchOf(rgb(topNow), tone))}</Text><Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'goes', 'Goes with')}: {pairsFor(topNow).map(b => say(b[1])).join(', ')}</Text></Card> : null}
      {on('week') ? <><Head s={$t(K + 'week', 'Dress plan for the week')} /><View style={{ gap: 8 }}>{week.map(x => <View key={x.day} accessible accessibilityLabel={`${say(x.day)}, ${say(x.does)}: ${say(x.topName)} ${say(colourName(rgb(x.top)))}, ${say(x.bottomName)}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <Text style={[T.body, { width: 42, fontWeight: '700' }]}>{say(x.day)}</Text><View style={{ width: 30, height: 30, borderRadius: 8, backgroundColor: x.top, borderWidth: 1, borderColor: C.inkSoft }} /><View style={{ width: 22, height: 30, borderRadius: 8, backgroundColor: x.bottom, borderWidth: 1, borderColor: C.inkSoft }} />
          <View style={{ flex: 1 }}><Text style={T.body}>{say(x.topName)}, {say(colourName(rgb(x.top))).toLowerCase()}; {say(x.bottomName)}</Text><Text style={T.small}>{say(x.does)}</Text></View></View>)}</View>
        <View style={{ flexDirection: 'row', marginTop: S.sm }}><Btn small kind="ghost" title={$t(K + 'another', 'Show another plan')} onPress={() => setShift(s => s + 1)} /></View>
        {d.weekly?.on && Platform.OS !== 'web' ? <View style={[row, { marginTop: S.sm }]}><Chip icon="bell" label={$t(K + 'weekly', 'Tell me each week')} active={weekly} onPress={async () => { const ok = await setWeekly(!weekly); if (ok) setWeeklyOn(!weekly); else show($t(K + 'weekly_no', 'Notifications are off for LoopVib. Allow them in the phone settings.'), 'err'); }} /></View> : null}
        <Head s={$t(K + 'wear_head', 'What to wear')} /><View style={[row, { marginBottom: S.sm }]}>{Object.keys(OCCASIONS).map(o => <Chip key={o} label={say(o)} active={occ === o} onPress={() => setOcc(o)} />)}</View>
        <View style={{ flexDirection: 'row', gap: 8 }}>{OCCASIONS[occ][who].map(([kind, name], i) => <View key={name + i} style={{ flex: 1, alignItems: 'center' }}><DesignSheet ops={outfit(kind, TONES[tone].good[i], BOTTOMS[[1, 0, 4][i]][0])} w={100} h={170} shown={Math.min(96, W / 3 - 8)} /><Text style={[T.small, { textAlign: 'center' }]}>{say(name)}</Text></View>)}</View></> : null}
      {on('season') ? <><Head s={$t(K + 'season_head', 'Season, place and safety')} />
        <StateDropdown value={profileCode(state) || null} onChange={c => { set({ state: stateCode(c) }); setSeason(''); }} />
        <View style={[row, { marginVertical: S.sm }]}>{Object.entries(d.seasons).map(([k, x]) => <Chip key={k} label={x.name} active={sea === k} onPress={() => setSeason(k)} />)}</View><View style={[row, { marginBottom: S.md }]}>{Object.entries(d.places).map(([k, x]) => <Chip key={k} label={x.name} active={place === k} onPress={() => set({ place: k })} />)}</View><Lines rows={tips} /></> : null}
      {on('hair') ? <><Head s={$t(K + 'hair_head', 'Hair styles for your face shape')} /><View style={[row, { marginBottom: S.sm }]}>{FACES.map(f => <Chip key={f} label={say(f)} active={face === f} onPress={() => set({ face: f })} />)}</View><View style={[row, { marginBottom: S.md }]}>{HAIR_TYPES.map(h => <Chip key={h} label={say(h)} active={hair === h} onPress={() => set({ hair: h })} />)}</View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{hairStyles(face, who, hairHex, skinHex).map((x, i) => <View key={x.name} style={{ width: half, alignItems: 'center' }}><DesignSheet ops={x.ops} w={100} h={108} shown={Math.min(120, half)} /><Text style={T.small}>{say(x.name)}{i ? '' : `, ${$t(K + 'try_first', 'try first')}`}</Text></View>)}</View>
        <View style={{ gap: 6, marginTop: S.sm }}>{hairs.map(h => <Text key={h} style={T.body}>{h}</Text>)}</View></> : null}
      {on('sizes') ? <><Head s={$t(K + 'size_head', 'Height, weight and size')} /><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'size_note', 'You type these. They are never guessed, never sent and not kept after you leave this page.')}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 10 }}><View style={{ flex: 1 }}><Field label={$t(K + 'height', 'Height (cm)')} value={ht} keyboardType="numeric" maxLength={5} onChangeText={setHt} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'weight', 'Weight (kg)')} value={wt} keyboardType="numeric" maxLength={5} onChangeText={setWt} /></View></View>
        <View style={[row, { marginBottom: S.md }]}>{(['Slim', 'Regular', 'Relaxed'] as Fit[]).map(f => <Chip key={f} label={say(f)} active={fit === f} onPress={() => setFit(f)} />)}</View>{size ? <><Lines rows={size} /><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'size_start', 'A starting point. Brands differ, so measure once with a tape.')}</Text></> : null}</> : null}
      <Head s={$t(K + 'keep_head', 'Keep this page')} /><View style={{ alignSelf: 'center', borderRadius: 10, overflow: 'hidden', borderWidth: 1, borderColor: C.inkSoft }}><DesignSheet ref={sheet} ops={ops} w={PAGE.w} h={PAGE.h} shown={Math.min(W - 2, 340)} photoUri={pic ? (!orig && made) || pic.uri : null} /></View>
      {pic ? <View style={[row, { marginTop: S.sm }]}><Chip label={$t(K + 'with_photo', 'With my photo')} active={withPic} onPress={() => setWithPic(true)} /><Chip label={$t(K + 'without_photo', 'Without my photo')} active={!withPic} onPress={() => setWithPic(false)} /></View> : null}
      <View style={[row, { marginTop: S.md }]}><Btn title={busy === 'png' ? '…' : $t(K + 'save', 'Save picture')} icon="download" disabled={!go} onPress={() => save('png')} /><Btn kind="ghost" title={busy === 'pdf' ? '…' : $t(K + 'pdf', 'Save PDF')} disabled={!go || !online()} onPress={() => save('pdf')} /></View>
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted ? $t(K + 'counted', 'This one is counted. Save it again as often as you like.') : leftLine(d.status)}</Text>{price}
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.md }]}>{$t(K + 'note', 'Ideas only, no marks for looks. Saving as a PDF sends the finished page to make the file; it is not kept. Your height and weight are never on it.')}</Text>
    </> : null}
  </Screen>{toast}</View>;
}
