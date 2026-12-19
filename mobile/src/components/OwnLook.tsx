// LoopVib names and places (owner 16 Dec; features.ownNames, OFF): the parts our own layout adds to Home, Find, Talks and one talk,
// and the person's card for it. Everything opens a page that was already there. The rules are in lib/ownLook.ts.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import type { SkyModule } from '../theme/skyline';
import { t as $t, useConfig, useShownLang } from '../lib/config';
import { useOwnLook, useOwnWord, setOwnLook } from '../lib/own';
import { freshBy, mosaicOf, ownOffered } from '../lib/ownLook';
import { circles } from '../lib/storyRow';
import { creator, useSocial } from '../store/useSocial';
import { useSectionOn } from '../lib/useSection';
import { Card, Chip, Row, ToggleRow } from './UI';
import { Media } from './Lens';
import { Icon } from './Icon';
import { lensOf } from '../lib/config';

const K = 'app.components.OwnLook.';
const SHADE = ['rgba(6,10,30,0.05)', 'rgba(6,10,30,0.78)'] as const;   // keeps the words readable on any picture

/** One tile with words on it: a picture, or our own colours. */
export function WordTile({ title, sub, uri, hue, lens, h = 76, label, icon, onPress, style }: { title?: string; sub?: string; uri?: string | null; hue: number; lens?: string | null; h?: number; label?: string; icon?: any; onPress: () => void; style?: any }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label ?? [title, sub].filter(Boolean).join(', ')} style={[{ flex: 1, height: h, borderRadius: 18, overflow: 'hidden' }, style]}>
    <Media uri={uri} hue={hue} lens={lens} h={h} /><LinearGradient pointerEvents="none" colors={SHADE as any} style={StyleSheet.absoluteFill} />
    {icon ? <View pointerEvents="none" style={{ position: 'absolute', top: 10, right: 10 }}><Icon name={icon} size={18} color="#fff" /></View> : null}
    {title ? <View pointerEvents="none" style={{ position: 'absolute', left: 12, right: 10, bottom: 9 }}><Text numberOfLines={1} maxFontSizeMultiplier={1.3} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(14) }}>{title}</Text>
      {sub ? <Text numberOfLines={1} maxFontSizeMultiplier={1.3} style={{ color: '#fff', fontSize: vfs(12), fontWeight: '600' }}>{sub}</Text> : null}</View> : null}
  </Pressable>;
}

/** Home: the greeting and the day. */
export function OwnHello({ hello, name }: { hello: string; name: string }) {
  const sky = useSkyline('glow'); const lang = useShownLang(); let day = ''; try { day = new Date().toLocaleDateString(`${lang || 'en'}-IN`, { weekday: 'long' }); } catch { /* no such language on this phone: no day */ }
  return <View style={{ marginBottom: S.md }}><Text accessibilityRole="header" style={[T.h1, sky && { fontFamily: sky.font.heading, color: sky.c.ink }]}>{hello}, {name}</Text>{day ? <Text style={T.small}>{day}</Text> : null}</View>;
}

/** Home: stories as tiles, two in a row and the rest sideways. Same stories, same order and same pages as the round row. */
export function StoryTiles({ navigation, show }: { navigation: any; show: (u?: string | null) => any }) {
  const sp = useSocial(s => s.sparks), seen = useSocial(s => s.seenSparks); const word = useOwnWord(); const my = word('my24', $t('app.screens.Social.your_story', 'Your story'));
  const { ScrollView } = require('react-native') as typeof import('react-native');
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingHorizontal: vsp(20) }} style={{ marginHorizontal: -20 }}>
    <WordTile style={{ flexGrow: 0, flexShrink: 0, flexBasis: 'auto', width: 148 }} title={my} sub={$t(K + 'add_yours', 'Add yours')} hue={24} icon="plus" onPress={() => navigation.navigate('NewPost', { mode: 'story' })} />
    {circles(sp, seen).map(({ x, at, fresh }) => { const c = creator(x.by, (x as any).authors); const n = freshBy(sp, seen, x.by);
      return <WordTile key={x.id} style={{ flexGrow: 0, flexShrink: 0, flexBasis: 'auto', width: 148, opacity: fresh ? 1 : 0.72 }} title={c.name.split(' ')[0]} sub={(x as any).suggested ? $t('app.screens.Social.suggested', 'Suggested') : n ? $t(K + 'n_new', '{n} new').replace('{n}', String(n)) : $t(K + 'seen', 'Seen')} uri={show(x.mediaUrl)} lens={x.lens} hue={x.hue ?? c.hue} onPress={() => navigation.navigate('Sparks', { start: at })} />; })}
  </ScrollView>;
}

/** Home: how many new posts the people I picked have; opens only those, and goes back. */
export function CatchMeUp({ n, open, onPress }: { n: number; open: boolean; onPress: () => void }) {
  if (!n && !open) return null;
  return <Card style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md }}><View style={{ flex: 1 }}><Text style={T.h3}>{$t(K + 'catch', 'Catch me up')}</Text>
    <Text style={T.small}>{open ? $t(K + 'only_picks', 'Only people you picked') : n === 1 ? $t(K + 'one_post', '1 post from people you picked') : $t(K + 'n_posts', '{n} posts from people you picked').replace('{n}', String(n))}</Text></View>
    <Chip label={open ? $t(K + 'all_posts', 'All posts') : $t(K + 'open', 'Open')} onPress={onPress} /></Card>;
}

/** Home: the first three posts with a picture, one large and two beside it. The list below leaves these three out. */
export function Mosaic({ posts, navigation, show, boxes }: { posts: any[]; navigation: any; show: (u?: string | null) => any; boxes: React.MutableRefObject<Record<string, { y: number; h: number }>> }) {
  const y = React.useRef(0); if (posts.length < 3) return null; const [a, b, c] = posts; const uri = (p: any) => show(pictureOf(p));
  const tile = (p: any, h: number) => { const who = creator(p.by, p.authors).name; return <WordTile key={p.id} h={h} style={{ flexGrow: 0, flexShrink: 0, flexBasis: 'auto', width: '100%' }} title={who.split(' ')[0]} label={`${who}: ${p.text ?? ''}`} uri={uri(p)} lens={lensOf(p)} hue={p.hue} icon={p.mediaKind === 'video' || p.kind === 'motion' ? 'play' : undefined} onPress={() => navigation.navigate('PostDetail', { id: p.id })} />; };
  // each tile tells Home where it is, so a view is counted as it is for a card
  const at = () => { boxes.current[a.id] = { y: y.current, h: 210 }; boxes.current[b.id] = { y: y.current, h: 100 }; boxes.current[c.id] = { y: y.current + 110, h: 100 }; };
  return <View onLayout={e => { y.current = e.nativeEvent.layout.y; at(); }} style={{ flexDirection: 'row', gap: 10, marginBottom: S.lg }}><View style={{ flex: 1.25 }}>{tile(a, 210)}</View><View style={{ flex: 1, gap: 10 }}>{tile(b, 100)}{tile(c, 100)}</View></View>;
}
export const pictureOf = (p: any): string | null => { const m = p.media?.[0]; return p.mediaUrl ?? (typeof m === 'string' ? m : m?.url) ?? null; };
export const homeMosaic = (list: any[]) => mosaicOf(list, pictureOf);

/** Find: four doors and two rows, each only while its page is switched on. */
export function FindDoors({ navigation }: { navigation: any }) {
  const allPage = useSectionOn('SearchAll'), allOn = useOn('unifiedSearch'), near = useSectionOn('Nearby'), city = useSectionOn('CityMap'), sounds = useSectionOn('Audio'), market = useSectionOn('VibeMarket'), deals = useSectionOn('LocalDealsBoard'), learn = useSectionOn('Learn');
  const all = allPage && allOn;
  const doors = [{ k: 'people', t: $t(K + 'people', 'People'), hue: 205, go: () => (all ? navigation.navigate('SearchAll', { tab: 'people' }) : navigation.navigate('Search')) },
    city || near ? { k: 'places', t: $t(K + 'places', 'Places'), hue: 40, go: () => navigation.navigate(city ? 'CityMap' : 'Nearby') } : null,
    sounds ? { k: 'sounds', t: $t(K + 'sounds', 'Sounds'), hue: 330, go: () => navigation.navigate('Audio') } : null,
    market || deals ? { k: 'shops', t: $t(K + 'shops', 'Shops'), hue: 155, go: () => navigation.navigate(market ? 'VibeMarket' : 'LocalDealsBoard') } : null].filter(Boolean) as { k: string; t: string; hue: number; go: () => void }[];
  return <View style={{ gap: 10, marginTop: S.md, marginBottom: S.md }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{doors.map(d => <WordTile key={d.k} style={{ flexGrow: 1, flexShrink: 0, flexBasis: '45%' }} h={64} title={d.t} hue={d.hue} onPress={d.go} />)}</View>
    {near ? <Row icon="pin" title={$t(K + 'near', 'Near you')} sub={$t(K + 'near_sub', 'Posts and people around you')} onPress={() => navigation.navigate('Nearby')} /> : null}
    {learn ? <Row icon="book" title={$t(K + 'learn', 'Learn something')} sub={$t(K + 'learn_sub', 'Short lessons')} onPress={() => navigation.navigate('Learn')} /> : null}
  </View>;
}
const useOn = (k: string) => useConfig(s => (s.cfg.features as any)?.[k] === true);

/** The person's own card: names and places, or the plain look. Sits with "More tools" in every settings page. */
export function OwnLookCard() {
  const f = useConfig(s => s.cfg.features); const cfg = useConfig(s => (s.cfg as any).ownNames); const me = useOwnLook(); if (!ownOffered(f, cfg)) return null;
  const may = cfg.mayGoBack !== false, plain = may && me.plain === true;
  const two = (label: string, a: string, b: string, second: boolean, set: (v: boolean) => void) => <View style={{ paddingVertical: S.sm, gap: 6 }}><Text style={{ ...T.body, color: C.ink, fontWeight: '700' }}>{label}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }} accessibilityRole="radiogroup"><Chip label={a} active={!second} onPress={() => set(false)} /><Chip label={b} active={second} onPress={() => set(true)} /></View></View>;
  return <Card style={{ marginBottom: 12 }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'Names and places')}</Text><Text style={T.small}>{$t(K + 'title_sub', 'How my app looks')}</Text>
    {may ? two($t(K + 'names', 'Names'), $t(K + 'names_own', 'LoopVib names'), $t(K + 'names_plain', 'Plain look'), plain, v => setOwnLook({ plain: v })) : null}
    {plain ? null : <><ToggleRow label={$t(K + 'faces', 'Big faces on top')} value={me.facesOff !== true} onChange={(v: boolean) => setOwnLook({ facesOff: !v })} />
      {two($t(K + 'make_side', 'Make button'), $t(K + 'right', 'Right side'), $t(K + 'left', 'Left side'), me.makeLeft === true, v => setOwnLook({ makeLeft: v }))}
      {two($t(K + 'video_buttons', 'Video buttons'), $t(K + 'under', 'Under the video'), $t(K + 'side', 'At the side'), me.videoSide === true, v => setOwnLook({ videoSide: v }))}</>}
  </Card>;
}
export type { SkyModule };
