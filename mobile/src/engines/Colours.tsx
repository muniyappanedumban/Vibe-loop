// Colours from a photo (features.photoColours, OFF; owner yes 26 Dec 2026): a person's own photo gives its colours to the app, their chats, their bubbles, their profile and their websites, always readable.
// The photo is looked at on this phone and never sent; the server (backend/app/photo_colours.py) checks the colours again. One tap brings everything back as it was. The admin chooses the places and the lowest contrast.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Image, Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { buzz } from '../lib/comfort';
import { flash } from '../lib/flash';
import { pickMedia } from '../lib/media';
import { useReduceMotion } from '../lib/motion';
import { Btn, Card, Segmented, ToggleRow } from '../components/UI';
import { Icon } from '../components/Icon';
import { withVault } from '../components/VaultGate';
import { useHushPrefs } from '../chat/hushPrefs';
import { chat, useChat } from '../chat/useChat';
import { Head, line, Note, Page, useDo, useRead } from '../ideas/kit';
import { wearColours } from '../theme/appearance';
import { DUR, EASE } from '../theme/motionTokens';
import { mix, tones } from '../theme/ownTones';
import { C, S, T, vfs } from '../theme/tokens';
import type { Pal5 } from '../lib/contrast';
import { useKept } from './keep';
import { bubbleKey, bubbleOf, lookOf, mainColours, readBubble, type Look, type Main } from './palette';
import { NO_LOOK, readKeptLook, type KeptLook } from './photoPair';
import { smallPhoto } from './photoReader';

const K = 'app.engines.Colours.';
type State = { places: string[]; sites: { id: string; title: string; worn: boolean }[]; lowest: number; worn: { look: Pal5; pair: string; places: string[]; sites: string[]; at: number } | null };
const placeName = (p: string): string => (({ app: $t(K + 'p_app', 'The whole Glow side'), chats: $t(K + 'p_chats', 'The whole Hush side'), bubbles: $t(K + 'p_bubbles', 'My message bubbles'), profile: $t(K + 'p_profile', 'My profile, when it has no cover photo') }) as Record<string, string>)[p] ?? p;
const nameLook = (k: Look): string => ({ soft: $t(K + 'soft', 'Soft'), strong: $t(K + 'strong', 'Strong'), night: $t(K + 'night', 'Night') })[k];

/** A colour of the photo as a drop: the more of it the photo has, the bigger. The one with the ring leads the look. */
function Drop({ m, i, lead, rm, onPress }: { m: Main; i: number; lead: boolean; rm: boolean; onPress: () => void }) {
  const v = useRef(new Animated.Value(rm ? 1 : 0)).current, d = Math.round(34 + 34 * Math.sqrt(Math.min(1, m.share)));
  useEffect(() => { if (rm) { v.setValue(1); return; } v.setValue(0); const a = Animated.timing(v, { toValue: 1, duration: DUR.gentle, delay: i * 70, easing: EASE.back, useNativeDriver: true }); a.start(); return () => a.stop(); }, [m.hex, rm]);
  return <Pressable accessibilityRole="radio" accessibilityState={{ selected: lead }} accessibilityLabel={$t(K + 'drop', 'Colour {n}, {p} percent of the photo').replace('{n}', String(i + 1)).replace('{p}', String(Math.round(m.share * 100)))} onPress={onPress} style={{ width: 74, height: 74, alignItems: 'center', justifyContent: 'center' }}>
    <Animated.View style={{ opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [-46, 0] }) }, { scale: v }] }}><View style={{ width: d + 10, height: d + 10, borderRadius: d, borderWidth: lead ? 3 : 0, borderColor: C.ink, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: d, height: d, borderRadius: d, backgroundColor: m.hex, borderWidth: 1, borderColor: C.line, overflow: 'hidden' }}><View style={{ position: 'absolute', left: d * 0.2, top: d * 0.16, width: d * 0.3, height: d * 0.18, borderRadius: d, backgroundColor: 'rgba(255,255,255,0.35)', transform: [{ rotate: '-28deg' }] }} /></View></View></Animated.View></Pressable>;
}
/** A small phone that already wears the colours: cover, card, bubbles, button. */
function Sample({ look, pair, uri }: { look: Pal5; pair: [string, string]; uri: string }) {
  const t = tones(look), words = (w: string, col: string, s = 13, b: '600' | '800' = '600') => <Text style={{ color: col, fontSize: vfs(s), fontWeight: b }}>{w}</Text>;
  return <View accessible accessibilityLabel={$t(K + 'sample', 'How it will look')} style={{ alignSelf: 'center', width: '100%', maxWidth: 340, borderRadius: 34, borderWidth: 7, borderColor: '#15161C', backgroundColor: look.bg, overflow: 'hidden' }}>
    <LinearGradient colors={pair} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ height: 84 }}><View style={{ position: 'absolute', top: 7, alignSelf: 'center', width: 62, height: 14, borderRadius: 8, backgroundColor: '#15161C' }} /></LinearGradient>
    <View style={{ paddingHorizontal: 14, paddingBottom: 16, gap: 10 }}><View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 10, marginTop: -26 }}>{uri ? <Image source={{ uri }} style={{ width: 58, height: 58, borderRadius: 29, borderWidth: 3, borderColor: look.bg }} /> : <View style={{ width: 58, height: 58, borderRadius: 29, borderWidth: 3, borderColor: look.bg, backgroundColor: look.accent }} />}<View style={{ flex: 1, paddingBottom: 2 }}>{words($t(K + 's_name', 'You, in your colours'), look.ink, 15, '800')}{words($t(K + 's_sub', 'Seen today'), t.inkSoft, 11.5)}</View></View>
      <View style={{ backgroundColor: look.surface, borderRadius: 18, borderWidth: 1, borderColor: t.line, padding: 12, gap: 8 }}><View style={{ alignSelf: 'flex-start', backgroundColor: t.track, borderRadius: 16, borderBottomLeftRadius: 4, paddingHorizontal: 12, paddingVertical: 8 }}>{words($t(K + 's_them', 'Where was this photo?'), look.ink)}</View><LinearGradient colors={pair} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ alignSelf: 'flex-end', borderRadius: 16, borderBottomRightRadius: 4, paddingHorizontal: 12, paddingVertical: 8 }}>{words($t(K + 's_me', 'By the sea, this morning'), '#FFFFFF')}</LinearGradient></View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><View style={{ backgroundColor: look.primary, borderRadius: 18, paddingHorizontal: 18, paddingVertical: 9 }}>{words($t(K + 's_button', 'Send'), '#FFFFFF', 13, '800')}</View><Icon name="heart" size={22} color={look.accent} /><View style={{ flex: 1, height: 8, borderRadius: 4, backgroundColor: mix(look.accent, look.bg, 0.72), overflow: 'hidden' }}><View style={{ width: '62%', height: 8, borderRadius: 4, backgroundColor: look.accent }} /></View></View></View></View>;
}

function PhotoColoursScreen({ route }: any) {
  const convId: string | undefined = route?.params?.convId, conv = useChat(s => s.convs.find(c => c.id === convId)), wall = useConfig(s => { const w = s.cfg.appearance?.wallpapers as any; return w?.enabled === true && (w.kinds ?? {}).color !== false; }), rm = useReduceMotion(); const { run, busy, toast, show } = useDo(); const read = useRead<State>('/me/photo-colours'), d = read.d;
  const [kept, keep] = useKept<KeptLook>('colours', NO_LOOK, readKeptLook), [uri, setUri] = useState(''), [here, setHere] = useState(!!convId), [ground, setGround] = useState(true), [places, setPlaces] = useState<string[]>(convId ? [] : ['bubbles']), [sites, setSites] = useState<string[]>([]), need = d?.lowest ?? 4.5, room = d?.places.includes('bubbles') ?? false;
  const look = useMemo(() => lookOf(kept.list, kept.look, need, kept.lead), [kept, need]), pair = useMemo(() => bubbleOf(kept.list, need, kept.lead), [kept, need]), flip = (l: string[], x: string) => (l.includes(x) ? l.filter(i => i !== x) : [...l, x]), leads = useMemo(() => { if (kept.lead >= 0) return kept.lead; let n = 0, most = -1; kept.list.forEach((_, i) => { const p = bubbleOf(kept.list, 4.5, i); if (p[0] === bubbleOf(kept.list, 4.5)[0] && kept.list[i].share > most) { most = kept.list[i].share; n = i; } }); return n; }, [kept]);
  const pick = () => run(async () => { const f = await pickMedia('gallery', 'images'); if (!f) return; const px = await smallPhoto(f.uri, f.width ?? 0, f.height ?? 0, 180), list = px ? mainColours(px.d, px.w, px.h) : []; if (!list.length) throw new Error($t(K + 'cant', 'This photo could not be read. Choose another one.')); setUri(f.uri); keep(k => ({ ...k, list, lead: -1 })); });
  const wear = () => run(async () => {
    const key = bubbleKey(pair), all = places.filter(p => d?.places.includes(p)); if (!all.length && !sites.length && !(here && conv)) return show($t(K + 'where_first', 'Choose where to use the colours'), 'err');
    if (all.length || sites.length) read.setD(await call<State>('PUT', '/me/photo-colours', { look, pair: key, places: all, sites })); if (here && conv) await chat.patchConv(conv.id, { theme: key, ...(ground && wall ? { wallpaper: `color:${look.bg}` } : {}) }); if (all.includes('bubbles')) void useHushPrefs.getState().load(true); buzz();
    flash($t(K + 'done', 'Your colours are on')); if (all.includes('app') || all.includes('chats')) await wearColours({ ...(all.includes('app') ? { glow: look } : {}), ...(all.includes('chats') ? { hush: look } : {}) });
  });
  const back = () => run(async () => { const r = await call<{ colors: { glow?: Pal5; hush?: Pal5 } }>('DELETE', '/me/photo-colours'), had = d?.worn?.places ?? []; void useHushPrefs.getState().load(true); flash($t(K + 'back_done', 'Everything looks as before')); void read.load(); if (had.includes('app') || had.includes('chats')) await wearColours({ glow: r.colors.glow ?? null, hush: r.colors.hush ?? null }); });
  const plain = () => run(async () => { if (conv) await chat.patchConv(conv.id, { theme: null as any, ...(conv.wallpaper?.startsWith('color:') ? { wallpaper: 'none' } : {}) }); }, $t(K + 'chat_back', 'This chat looks as before'));
  return <Page title={$t(K + 'title', 'Colours from a photo')} sub={$t(K + 'sub', 'Your own photo gives the colours')} read={read} toast={toast}>
    <Card style={{ gap: S.sm }}><View style={[line, { gap: S.md }]}>{uri ? <Image source={{ uri }} style={{ width: 76, height: 76, borderRadius: 18 }} /> : <LinearGradient colors={kept.list.length ? pair : [C.violet, C.pink]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: 76, height: 76, borderRadius: 18, alignItems: 'center', justifyContent: 'center' }}><Icon name="palette" size={30} color="#fff" /></LinearGradient>}<View style={{ flex: 1, minWidth: 0, gap: 6 }}><Text style={T.body}>{kept.list.length ? $t(K + 'tap', 'Tap the colour that should lead.') : $t(K + 'intro', 'Choose a photo you love: a sari, the sea, your bike. LoopVib takes its colours.')}</Text><Btn small icon="image" title={kept.list.length ? $t(K + 'other', 'Another photo') : $t(K + 'pick', 'Choose a photo')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={pick} /></View></View>
      {kept.list.length ? <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap' }}>{kept.list.map((m, i) => <Drop key={i} m={m} i={i} rm={rm} lead={i === leads} onPress={() => { buzz(); keep(k => ({ ...k, lead: i })); }} />)}</View> : null}<Note>{$t(K + 'private', 'The photo stays on this phone. Only the colours are kept with your account.')}</Note></Card>
    {kept.list.length ? <><Segmented options={(['soft', 'strong', 'night'] as const).map(k => ({ key: k, label: nameLook(k) }))} value={kept.look} onChange={k => keep(x => ({ ...x, look: k }))} /><Sample look={look} pair={pair} uri={uri} />
      <Card style={{ gap: S.sm }}><Head>{$t(K + 'where', 'Where to use them')}</Head>{conv && room ? <><ToggleRow label={$t(K + 'p_chat', 'This chat: {n}').replace('{n}', conv.title)} value={here} onChange={setHere} />{wall && here ? <ToggleRow label={$t(K + 'p_wall', 'Also as the background of this chat')} value={ground} onChange={setGround} /> : null}</> : null}
        {(d?.places ?? []).filter(p => ['app', 'chats', 'bubbles', 'profile'].includes(p)).map(p => <ToggleRow key={p} label={placeName(p)} value={places.includes(p)} onChange={() => setPlaces(l => flip(l, p))} />)}{(d?.sites ?? []).map(s => <ToggleRow key={s.id} label={$t(K + 'p_site', 'My website: {n}').replace('{n}', s.title)} value={sites.includes(s.id)} onChange={() => setSites(l => flip(l, s.id))} />)}
        {d?.places.some(p => p === 'ads' || p === 'stories') ? <Note>{$t(K + 'elsewhere', 'You also find these colours when you make a story or an ad picture.')}</Note> : null}<Btn icon="check" title={busy ? $t(K + 'wait', 'One moment…') : $t(K + 'use', 'Use these colours')} disabled={busy} onPress={wear} /></Card></> : null}
    {d?.worn || readBubble(conv?.theme) ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'back_head', 'As it was')}</Head>{readBubble(conv?.theme) ? <Btn small kind="ghost" icon="undo" title={$t(K + 'back_chat', 'This chat as before')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={plain} /> : null}{d?.worn ? <Btn small kind="ghost" icon="undo" title={$t(K + 'back', 'Everything as before')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={back} /> : null}</Card> : null}
  </Page>;
}
export const PhotoColours = withVault('PhotoColours', PhotoColoursScreen);
