// Glow's first page in the eleven designs (theme/eleven.ts). Each one lays the same Drops out in its own way; what they do is the same everywhere:
// a tap opens the Drop, and liking, comments and saving work in place. A Drop with a poll, a shop, a song or a paid label keeps the full card.
import { turn, along, rowAt } from '../lib/rtl';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { HOLDS } from '../lib/holds';
import React from 'react';
import { PanResponder, Pressable, ScrollView, Text, View, type TextStyle, type ViewStyle } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, R, S, T } from '../theme/tokens';
import { ELEVEN, type Eleven } from '../theme/eleven';
import { blocksOf, inkOn, type Block } from '../lib/elevenFeed';
import { canLike } from '../lib/postInteractions';
import { reactionText } from '../lib/reactionCount';
import { isGone } from '../lib/gone';
import { ago } from '../lib/util';
import { lensOf, t as $t, useSwitch } from '../lib/config';
import { FadeInUp, Fx, useMotion } from '../lib/motion';
import { compact, creator, useSocial, type Post } from '../store/useSocial';
import { mediaUri } from '../lib/mediaUri';
import { posterOf } from '../lib/uploads';
import { Avatar } from './UI';
import { EditedMedia } from './EditedMedia';
import { Icon } from './Icon';
import { MarkOr } from './Mark';
import { Media } from './Lens';
import { VideoClip } from './VideoClip';

const EDGE = S.lg + 4;   // the page's own side room (Screen)
type Nav = { navigate: (name: string, params?: object) => void };
type Ctx = { nav: Nav; play: boolean; full: (p: Post) => React.ReactNode };
const open = (nav: Nav, p: Post) => () => nav.navigate('PostDetail', { id: p.id });
const who = (p: Post) => creator(p.by, p.authors);
const picture = (p: Post) => mediaUri(p.mediaUrl ?? p.media?.[0]?.url ?? null);
const isVideo = (p: Post) => (p.media?.length ? p.media[0].kind === 'video' : p.mediaKind === 'video');
const hasPicture = (p: Post) => p.kind !== 'thought' && !!picture(p);
const font = (d: Eleven): TextStyle | null => { const f = ELEVEN[d].font; return f ? { fontFamily: require('react-native').Platform.select(f) } : null; };

/** The Drop's photo or video with the person's own crop, or its words when it has no picture. */
function Pic({ p, h, play = false, radius = 0, words }: { p: Post; h: number; play?: boolean; radius?: number; words?: TextStyle | null }) {
  const uri = picture(p); const crop = p.canvas?.photos?.[0]; const n = p.media?.length ?? 0;
  if (!hasPicture(p)) { const bg = p.bg ?? C.violet; return <View style={{ height: h, borderRadius: radius, backgroundColor: bg, padding: h > 200 ? S.xl : S.md, justifyContent: 'center' }}>
    <Text style={[{ color: /^#[0-9a-f]{6}$/i.test(bg) ? inkOn(bg) : '#fff', fontSize: h > 300 ? 28 : h > 170 ? 19 : 15, fontWeight: '600' }, words]} numberOfLines={h > 200 ? 8 : 5}>{p.text}</Text></View>; }
  return <View style={{ height: h, borderRadius: radius, overflow: 'hidden' }}>
    {isVideo(p) ? <VideoClip uri={uri!} poster={posterOf(p)} keepPlace edit={p.edit} lens={lensOf(p)} city={p.place} h={h} active={play} localSound={play} ctlTop={radius * 2 >= h ? h / 2 - 18 : n > 1 ? 46 : 14} /> : crop ? <EditedMedia uri={uri!} edit={crop} height={h} /> : <Media uri={uri} hue={p.hue} lens={lensOf(p)} city={p.place?.split(',').pop()?.trim()} h={h} />}
    {n > 1 ? <View style={{ position: 'absolute', top: 10, right: 10, backgroundColor: 'rgba(5,8,26,0.7)', borderRadius: R.pill, paddingHorizontal: vsp(8), paddingVertical: vsp(3) }}><Text style={{ color: '#fff', fontSize: vfs(12), fontWeight: '700' }}>{`1/${n}`}</Text></View> : null}
    {isVideo(p) && !play ? <View pointerEvents="none" style={{ position: 'absolute', top: 10, left: 10 }}><Icon name="play" size={18} color="#fff" /></View> : null}
  </View>;
}
/** The full card (its menu, who can see it, pinned, the large picture) opens under the short one. */
const Wide = React.createContext<{ ids: string[]; flip: (id: string) => void }>({ ids: [], flip: () => {} });
function More({ p, size = 20, color = C.ink, style }: { p: Post; size?: number; color?: string; style?: ViewStyle }) {
  const { ids, flip } = React.useContext(Wide); const on = ids.includes(p.id);
  return <Pressable onPress={() => flip(p.id)} style={[{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }, style]} accessibilityRole="button" accessibilityState={{ expanded: on }} accessibilityLabel={$t("app.components.ElevenFeed.more", "More")}><MarkOr id="VL_SOCIAL_MORE" size={size}><Icon name="more" size={size} color={color} /></MarkOr></Pressable>;
}
/** Like, comments and save, with the same movement keys as the full card. */
function Acts({ p, nav, color = C.ink, size = 22, col = false, save = true }: { p: Post; nav: Nav; color?: string; size?: number; col?: boolean; save?: boolean }) {
  const react = useSocial(s => s.react); const keep = useSocial(s => s.save); const mine = useSocial(s => s.myReacts[p.id]); const kept = useSocial(s => s.saved.includes(p.id));
  const moLike = useMotion('glow.like'); const moSave = useMotion('glow.save_post');
  const b: ViewStyle = { minWidth: 44, minHeight: 44, flexDirection: col ? 'column' : 'row', alignItems: 'center', justifyContent: 'center', gap: col ? 2 : 6 }; const n: TextStyle = { color, fontSize: vfs(13), fontWeight: '600' };
  return <View style={{ flexDirection: col ? 'column' : 'row', alignItems: 'center', gap: col ? 4 : save ? 8 : 0 }}>
    {canLike(p) ? <Pressable onPress={() => react(p.id, 'heart')} style={b} accessibilityRole="button" accessibilityState={{ selected: !!mine }} accessibilityLabel={$t("app.components.ElevenFeed.like", "Like")}><Fx on={moLike} kind="pop" changesOnly trigger={mine ?? ''}><MarkOr id="VL_SOCIAL_LIKE" size={size} state={mine ? 'active' : undefined}><Icon name="heart" size={size} color={mine ? C.pink : color} stroke={mine ? 3 : 2} /></MarkOr></Fx><Text style={n}>{reactionText(p, compact)}</Text></Pressable> : null}
    <Pressable onPress={() => nav.navigate('Comments', { id: p.id })} style={b} accessibilityRole="button" accessibilityLabel={$t("app.components.ElevenFeed.comments", "Comments")}><MarkOr id="VL_SOCIAL_COMMENT" size={size}><Icon name="comment" size={size} color={color} /></MarkOr><Text style={n}>{p.comments.length}</Text></Pressable>
    {save ? <Pressable onPress={() => keep(p.id)} style={b} accessibilityRole="button" accessibilityState={{ selected: kept }} accessibilityLabel={$t("app.components.ElevenFeed.save", "Save")}><Fx on={moSave} kind="pop" changesOnly trigger={kept}><MarkOr id="VL_SOCIAL_SAVE" size={size} state={kept ? 'active' : undefined}><Icon name="bookmark" size={size} color={kept ? C.pink : color} stroke={kept ? 3 : 2} /></MarkOr></Fx></Pressable> : null}
    <More p={p} size={size} color={color} />
  </View>;
}
function Who({ p, nav, size = 34, color = C.ink, soft = C.inkSoft, face = true, style }: { p: Post; nav: Nav; size?: number; color?: string; soft?: string; face?: boolean; style?: ViewStyle }) {
  const c = who(p);
  // owner 28 Dec (features.postFollowChip, OFF): "Follow" beside the name on a post from somebody not followed yet, as the big apps do; the same follow as on the profile
  const chipOn = useSwitch('postFollowChip'); const known = useSocial(s => p.by === 'me' || s.following.includes(p.by) || s.requested.includes(p.by) || s.blocked.includes(p.by)); const follow = useSocial(s => s.follow);
  return <Pressable {...HOLDS} onPress={() => (p.by === 'me' ? open(nav, p)() : nav.navigate('CreatorProfile', { id: p.by }))} accessibilityRole="button" accessibilityLabel={c.name} style={[{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 }, style]}>
    {face ? <Avatar name={c.name} hue={c.hue} size={size} /> : null}
    <View style={{ flexShrink: 1 }}><Text style={{ color, fontWeight: '700', fontSize: vfs(15) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}</Text><Text style={{ color: soft, fontSize: vfs(12) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.place ? `${p.place}, ` : ''}{ago(p.at)}</Text></View>
    {chipOn && !known ? <Pressable onPress={() => follow(p.by)} hitSlop={6} accessibilityRole="button" accessibilityLabel={`${$t('app.components.ElevenFeed.follow', 'Follow')} ${c.name}`} style={{ minHeight: 32, paddingHorizontal: vsp(12), borderRadius: R.pill, borderWidth: 1.5, borderColor: color, justifyContent: 'center' }}><Text style={{ color, fontWeight: '800', fontSize: vfs(13) }}>{$t('app.components.ElevenFeed.follow', 'Follow')}</Text></Pressable> : null}
  </Pressable>;
}
const Tap = ({ p, nav, style, children }: { p: Post; nav: Nav; style?: ViewStyle | ViewStyle[]; children: React.ReactNode }) => <Pressable onPress={open(nav, p)} accessibilityRole="button" accessibilityLabel={`${who(p).name}: ${p.text ?? ''}`} style={style}>{children}</Pressable>;
const Cap = ({ p, style, lines = 3 }: { p: Post; style?: TextStyle | (TextStyle | null)[]; lines?: number }) => (hasPicture(p) && p.text ? <Text style={[T.body, style]} numberOfLines={lines}>{p.text}</Text> : null);
type One = { b: Block<Post>; w: number; c: Ctx; big: TextStyle | null; show: (ids: string[]) => void };

// 1 Still: one picture at a time, pushed off the centre line, with its words set large below.
const Still = ({ b, w, c }: One) => { const p = b.posts[0]; const left = b.at % 2 === 0; return <View style={{ marginBottom: 64, ...(left ? { marginLeft: -EDGE, marginRight: w * 0.14 } : { marginRight: -EDGE, marginLeft: w * 0.14 }) }}>
  <Tap p={p} nav={c.nav}><Pic p={p} h={w * 1.12} play={c.play} /></Tap>
  <View style={{ paddingTop: S.lg, ...(left ? { paddingLeft: EDGE } : { paddingRight: EDGE }) }}><Cap p={p} style={{ fontSize: vfs(22), lineHeight: 30, letterSpacing: -0.3 }} /><Who p={p} nav={c.nav} face={false} style={{ marginTop: S.sm }} /><View style={{ marginLeft: -10 }}><Acts p={p} nav={c.nav} size={19} /></View></View></View>; };
// 2 Front Row: the picture is the page; everything floats on it.
const FrontRow = ({ b, w, c }: One) => { const p = b.posts[0]; const h = Math.min(640, (w + EDGE * 2) * 1.5); return <View style={{ marginHorizontal: -EDGE, marginBottom: 6, height: h }}>
  <Tap p={p} nav={c.nav}><Pic p={p} h={h} play={c.play} words={{ fontSize: vfs(38), fontWeight: '900', letterSpacing: -1 }} /></Tap>
  <LinearGradient pointerEvents="none" colors={['rgba(10,15,53,0)', 'rgba(10,15,53,0.92)']} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 260 }} />
  <View pointerEvents="box-none" style={{ position: 'absolute', left: EDGE, right: 76, bottom: EDGE }}><Who p={p} nav={c.nav} size={44} color="#fff" soft="rgba(255,255,255,0.85)" /><Cap p={p} style={{ color: '#fff', fontSize: vfs(24), lineHeight: 28, fontWeight: '800', letterSpacing: -0.5, marginTop: 6 }} /></View>
  <View style={{ position: 'absolute', right: 12, bottom: EDGE }}><Acts p={p} nav={c.nav} color="#fff" col size={27} /></View></View>; };
// 3 Monsoon Glass: a photo behind glass; the caption is a pane laid over its lower edge.
const Monsoon = ({ b, w, c }: One) => { const p = b.posts[0]; return <View style={{ marginBottom: S.xl }}>
  <Tap p={p} nav={c.nav}><Pic p={p} h={w * 1.15} play={c.play} radius={34} /></Tap>
  <View style={{ marginHorizontal: 14, marginTop: -74, padding: vsp(14), borderRadius: 26, borderWidth: 1, borderColor: 'rgba(255,255,255,0.5)', backgroundColor: C.surface + 'E6' }}><Who p={p} nav={c.nav} /><Cap p={p} lines={2} style={{ marginTop: 4 }} /><Acts p={p} nav={c.nav} size={20} /></View></View>; };
// 4 Orbit: one large round world with its maker circling it, then two small ones.
const Orbit = ({ b, w, c }: One) => { const p = b.posts[0]; const left = (b.at / 3) % 2 < 1; if (b.step === 0) { const d = w * 0.86; return <View style={{ marginBottom: S.xl, alignItems: left ? 'flex-start' : 'flex-end' }}>
  <View style={{ width: d, height: d, marginHorizontal: -10 }}><View style={{ position: 'absolute', top: -9, left: -9, right: -9, bottom: -9, borderRadius: d, borderWidth: 1.5, borderStyle: 'dashed', borderColor: C.line }} /><Tap p={p} nav={c.nav}><Pic p={p} h={d} play={c.play} radius={d / 2} words={{ textAlign: 'center', fontSize: vfs(22) }} /></Tap>
    <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', bottom: 8, ...(left ? { right: 12 } : { left: 12 }), borderWidth: 4, borderColor: C.bg, borderRadius: 40 }}><Avatar name={who(p).name} hue={who(p).hue} size={58} /></View></View>
  <View style={{ width: '100%', marginTop: S.lg, alignItems: left ? 'flex-start' : 'flex-end' }}><Who p={p} nav={c.nav} face={false} /><Cap p={p} lines={2} style={{ textAlign: left ? 'left' : 'right' }} /><Acts p={p} nav={c.nav} size={20} /></View></View>; }
  const d = (w - S.lg) / 2; return <View style={{ flexDirection: 'row', gap: S.lg, marginBottom: S.xl }}>{b.posts.map((q, i) => <View key={q.id} style={{ width: d, marginTop: i ? 34 : 0, alignItems: 'center' }}><Tap p={q} nav={c.nav} style={{ width: d }}><Pic p={q} h={d} radius={d / 2} words={{ textAlign: 'center' }} /></Tap><Text style={{ color: C.ink, fontWeight: '700', marginTop: 8 }} numberOfLines={1}>{who(q).name}</Text><Acts p={q} nav={c.nav} size={18} save={false} /></View>)}</View>; };
// 5 The Sunday Loop: a cover story, then ruled stories, then a pair.
const Sunday = ({ b, w, c, big }: One) => { const p = b.posts[0]; const rule = { borderTopWidth: 1, borderColor: C.line, paddingVertical: S.lg } as const;
  if (b.step === 0) return <View style={{ borderTopWidth: 4, borderColor: C.ink, paddingTop: S.md, marginBottom: S.lg }}><Tap p={p} nav={c.nav}><Text style={[T.h1, big, { fontSize: vfs(38), lineHeight: 41, fontWeight: '400', letterSpacing: -1, marginBottom: S.md }]} numberOfLines={4}>{p.text}</Text>{hasPicture(p) ? <Pic p={p} h={w * 1.05} play={c.play} /> : null}</Tap><View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Who p={p} nav={c.nav} face={false} /><Acts p={p} nav={c.nav} size={18} /></View></View>;
  if (b.step < 3) { const flip = b.step === 2; return <View style={{ ...rule, flexDirection: flip ? 'row-reverse' : 'row', gap: S.lg }}>{hasPicture(p) ? <Tap p={p} nav={c.nav} style={{ width: w * 0.42 }}><Pic p={p} h={w * 0.52} /></Tap> : null}<View style={{ flex: 1 }}><Tap p={p} nav={c.nav}><Text style={[T.h2, big, { fontSize: vfs(22), lineHeight: 26, fontWeight: '400' }]} numberOfLines={5}>{p.text}</Text></Tap><Who p={p} nav={c.nav} face={false} /><View style={{ marginLeft: -8 }}><Acts p={p} nav={c.nav} size={17} save={false} /></View></View></View>; }
  return <View style={{ ...rule, flexDirection: 'row', gap: S.lg }}>{b.posts.map(q => <View key={q.id} style={{ flex: 1 }}><Tap p={q} nav={c.nav}><Pic p={q} h={w * 0.4} words={big} /><Text style={[T.h3, big, { fontWeight: '400', fontSize: vfs(18), marginTop: 8 }]} numberOfLines={3}>{hasPicture(q) ? q.text : who(q).name}</Text></Tap><View style={{ marginLeft: -8 }}><Acts p={q} nav={c.nav} size={17} save={false} /></View></View>)}</View>; };
// 6 Sticker Book: instant photos stuck on a page, each at its own tilt.
const Sticker = ({ b, w, c, big }: One) => { const one = b.posts.length === 1; const pw = one ? w * 0.92 : (w - S.md) / 2; return <View style={{ flexDirection: 'row', justifyContent: one ? 'center' : 'space-between', marginBottom: S.xl }}>
  {b.posts.map((p, i) => { const tilt = ((b.at + i) % 3 - 1) * 2.2 || 1.2; return <View key={p.id} style={{ width: pw, marginTop: i ? 26 : 0, backgroundColor: C.surface, borderRadius: 18, padding: one ? 12 : 8, transform: [{ rotate: `${tilt}deg` }], shadowColor: '#2A1657', shadowOpacity: 0.22, shadowRadius: 12, shadowOffset: { width: 0, height: 8 }, elevation: 5 }}>
    <View pointerEvents="none" style={{ position: 'absolute', zIndex: 2, top: -10, alignSelf: 'center', width: one ? 92 : 60, height: 22, backgroundColor: ['#FFD84D', '#7CE0C3', '#FF9DB8'][(b.at + i) % 3] + 'D9', transform: [{ rotate: `${-tilt * 2}deg` }] }} />
    <Tap p={p} nav={c.nav}><Pic p={p} h={one ? w * 0.86 : pw * 1.05} play={one && c.play} radius={12} words={big} /><Text style={[{ color: C.ink, fontSize: one ? 18 : 14, marginTop: 10, textAlign: 'center' }, big]} numberOfLines={2}>{hasPicture(p) && p.text ? p.text : who(p).name}</Text></Tap>
    <View style={{ alignItems: 'center' }}><Acts p={p} nav={c.nav} size={one ? 22 : 18} save={one} /></View></View>; })}</View>; };
// 7 Night Raga: one wide scene, then a shelf of tall posters that slides.
const Raga = ({ b, w, c, big, show }: One) => { const p = b.posts[0]; const pw = 132; const ids = b.posts.map(x => x.id); const see = (x: number) => show(ids.filter((_, i) => { const l = i * (pw + 12) - x; return l > -pw / 2 && l + pw / 2 < w; }));
  React.useEffect(() => { if (b.step === 1) see(0); }, [ids.join()]);
  if (b.step === 0) return <View style={{ marginBottom: S.xl, marginRight: -EDGE }}><Tap p={p} nav={c.nav}><Pic p={p} h={w * 0.82} play={c.play} words={big} /><LinearGradient pointerEvents="none" colors={['rgba(28,12,24,0)', 'rgba(28,12,24,0.9)']} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, paddingTop: vsp(70), padding: S.lg }}>{hasPicture(p) ? <Text style={[{ color: '#F8E9E4', fontSize: vfs(27), lineHeight: 31 }, big]} numberOfLines={3}>{p.text}</Text> : null}</LinearGradient></Tap>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', borderBottomWidth: 1, borderColor: '#C08A3A', paddingRight: EDGE }}><Who p={p} nav={c.nav} face={false} /><Acts p={p} nav={c.nav} size={19} /></View></View>;
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} scrollEventThrottle={200} onScroll={e => see(rowAt(e.nativeEvent))} style={{ marginRight: -EDGE, marginBottom: S.xl }} contentContainerStyle={{ gap: 12, paddingRight: EDGE }}>
    {b.posts.map(q => <View key={q.id} style={{ width: pw }}><Tap p={q} nav={c.nav}><Pic p={q} h={198} words={big} /><Text style={[{ color: C.ink, fontSize: vfs(17), marginTop: 8 }, big]} numberOfLines={1}>{who(q).name}</Text></Tap><View style={{ marginLeft: -10 }}><Acts p={q} nav={c.nav} size={17} save={false} /></View></View>)}</ScrollView>; };
// 8 In the Loop: a deck. Swipe or press to turn it; the last one leads back to the first.
const Loop = ({ b, w, c, big, show }: One) => { const [at, setAt] = React.useState(0); const n = b.posts.length; const i = at % n; const p = b.posts[i]; const turn = (by: number) => setAt(x => (x + by + n) % n); const go = React.useRef(turn); go.current = turn;
  React.useEffect(() => { show([p.id]); }, [p.id]);
  const pan = React.useRef(PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 18 && Math.abs(g.dx) > Math.abs(g.dy) * 1.6, onPanResponderRelease: (_, g) => { if (Math.abs(g.dx) > 40) go.current(along(g.dx) < 0 ? 1 : -1); } })).current; const h = w * 1.18;
  const knob = (by: number, l: string) => <Pressable onPress={() => turn(by)} disabled={n < 2} accessibilityRole="button" accessibilityLabel={l} style={{ width: 52, height: 52, borderRadius: 26, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center', opacity: n < 2 ? 0.4 : 1 }}><View style={{ transform: [{ scaleX: by }] }}><Icon name="chevron" size={22} color={inkOn(C.violet)} /></View></Pressable>;
  return <View style={{ marginBottom: 36 }} {...pan.panHandlers}>
    {[2, 1].map(k => (n > k ? <View key={k} pointerEvents="none" style={{ position: 'absolute', top: 0, left: k * 16, right: k * 16, height: h + 18, borderRadius: 44, transform: [{ translateY: k * 12 }], backgroundColor: k === 1 ? C.violet : C.pink, opacity: k === 1 ? 0.55 : 0.35 }} /> : null))}
    <FadeInUp key={p.id} distance={30}><View style={{ borderRadius: 44, overflow: 'hidden', backgroundColor: C.surface, height: h }}><Tap p={p} nav={c.nav}><Pic p={p} h={h - 96} play={c.play} words={big} /></Tap><View style={{ paddingHorizontal: S.xl, paddingTop: vsp(8) }}><Who p={p} nav={c.nav} size={40} /><Text style={[{ color: C.ink }, big]} numberOfLines={1}>{hasPicture(p) ? p.text : ''}</Text></View></View></FadeInUp>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 48 }}>{knob(-1, $t("app.components.ElevenFeed.previous", "Previous Drop"))}<View style={{ alignItems: 'center' }}><Acts p={p} nav={c.nav} /><Text style={T.small}>{`${i + 1}/${n}`}</Text></View>{knob(1, $t("app.components.ElevenFeed.next", "Next Drop"))}</View></View>; };
// 9 Yours Truly: a board of blocks, each as big as its place.
const Yours = ({ b, w, c, big }: One) => { const g = 10; const half = (w - g) / 2; const tall = w * 0.98; const cell = (p: Post, cw: number, h: number) => <View key={p.id} style={{ width: cw, height: h, borderRadius: 20, overflow: 'hidden', backgroundColor: C.surface }}><Tap p={p} nav={c.nav}><Pic p={p} h={h - 50} play={c.play && h === tall} words={big} /></Tap>
    <More p={p} style={{ position: 'absolute', right: 6, bottom: 56, borderRadius: 22, backgroundColor: C.surface + 'E6' }} />
    <View style={{ flexDirection: 'row', alignItems: 'center', height: 50, paddingLeft: vsp(12) }}><Text style={[{ flex: 1, color: C.ink, fontSize: vfs(15), fontWeight: '700' }, big]} numberOfLines={1}>{who(p).name}</Text><Acts1 p={p} /></View></View>;
  const q = b.posts; return <View style={{ marginBottom: g, flexDirection: 'row', gap: g }}>{q.length === 1 ? cell(q[0], w, w * 0.7) : q.length === 2 ? <>{cell(q[0], half, half * 1.15)}{cell(q[1], half, half * 1.15)}</>
    : <>{cell(q[0], half * 1.16, tall)}<View style={{ gap: g }}>{cell(q[1], half * 0.84, (tall - g) / 2)}{cell(q[2], half * 0.84, (tall - g) / 2)}</View></>}</View>; };
function Acts1({ p }: { p: Post }) { const react = useSocial(s => s.react); const mine = useSocial(s => s.myReacts[p.id]); const mo = useMotion('glow.like');
  return canLike(p) ? <Pressable onPress={() => react(p.id, 'heart')} style={{ width: 46, height: 46, alignItems: 'center', justifyContent: 'center' }} accessibilityRole="button" accessibilityState={{ selected: !!mine }} accessibilityLabel={$t("app.components.ElevenFeed.like", "Like")}><Fx on={mo} kind="pop" changesOnly trigger={mine ?? ''}><MarkOr id="VL_SOCIAL_LIKE" size={20} state={mine ? 'active' : undefined}><Icon name="heart" size={20} color={mine ? C.pink : C.ink} stroke={mine ? 3 : 2} /></MarkOr></Fx></Pressable> : null; }
// 10 Boardroom: a tight list; a row opens into the full Drop where it stands.
const Board = ({ b, c }: One) => { const p = b.posts[0]; const [wide, setWide] = React.useState(false); const m = who(p); return <View style={{ borderBottomWidth: 1, borderColor: C.line }}>
  <Pressable onPress={() => setWide(!wide)} accessibilityRole="button" accessibilityState={{ expanded: wide }} accessibilityLabel={`${m.name}: ${p.text ?? ''}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 68, paddingVertical: vsp(8) }}>
    <Avatar name={m.name} hue={m.hue} size={34} /><View style={{ flex: 1 }}><View style={{ flexDirection: 'row', gap: 8 }}><Text style={{ color: C.ink, fontWeight: '700', flexShrink: 1 }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{m.name}</Text><Text style={T.small}>{ago(p.at)}</Text>{(p as any).boosted ? <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{(p as any).boostLabel ?? $t("app.components.ElevenFeed.boosted", "Boosted")}</Text> : null}</View><Text style={{ color: C.ink, fontSize: vfs(14) }} numberOfLines={wide ? 1 : 2}>{p.text}</Text>
      <Text style={[T.small, { fontSize: vfs(12) }]}>{reactionText(p, compact)} {$t("app.components.ElevenFeed.likes", "likes")}, {p.comments.length} {$t("app.components.ElevenFeed.comments_n", "comments")}</Text></View>
    {!wide && hasPicture(p) ? <View style={{ width: 52 }}><Pic p={p} h={52} radius={4} /></View> : null}<View style={{ transform: [{ rotate: turn(wide ? '90deg' : '0deg') }] }}><Icon name="chevron" size={16} color={C.inkSoft} /></View></Pressable>
  {wide ? c.full(p) : null}</View>; };
// 11 Atrium: a soft card; the maker stands at the edge of the picture.
const Atrium = ({ b, w, c }: One) => { const p = b.posts[0]; const m = who(p); return <View style={{ marginBottom: S.xl, borderRadius: 24, backgroundColor: C.surface, shadowColor: '#1D2F3D', shadowOpacity: 0.1, shadowRadius: 22, shadowOffset: { width: 0, height: 8 }, elevation: 3 }}>
  <Tap p={p} nav={c.nav}><View style={{ borderTopLeftRadius: 24, borderTopRightRadius: 24, overflow: 'hidden' }}><Pic p={p} h={w * 0.74} play={c.play} /></View></Tap>
  <View pointerEvents="none" style={{ position: 'absolute', top: w * 0.74 - 30, left: 20, borderRadius: 34, borderWidth: 4, borderColor: C.surface }}><Avatar name={m.name} hue={m.hue} size={54} /></View>
  <View style={{ padding: vsp(20), paddingTop: vsp(6) }}><View style={{ marginLeft: 72 }}><Who p={p} nav={c.nav} face={false} /></View><Cap p={p} style={{ lineHeight: 22, marginTop: 8 }} /><View style={{ marginLeft: -8, marginTop: 4 }}><Acts p={p} nav={c.nav} size={20} /></View></View></View>; };

const DRAW: Record<Eleven, React.ComponentType<One>> = { still: Still, frontrow: FrontRow, monsoon: Monsoon, orbit: Orbit, sunday: Sunday, sticker: Sticker, raga: Raga, intheloop: Loop, yours: Yours, boardroom: Board, atrium: Atrium };

export function ElevenFeed({ d, mid, posts, navigation, cuAt, catchUp, boxes, play, full, promo, ad }: { d: Eleven; /** what follows the first Drops */ mid: React.ReactNode; posts: Post[]; navigation: Nav; cuAt: number; catchUp: React.ReactNode; /** what is on the screen, for view counts */ boxes: React.MutableRefObject<Record<string, { y: number; h: number }>>; play: boolean; full: (p: Post) => React.ReactNode; promo: React.ReactNode; ad: React.ReactNode }) {
  const blocked = useSocial(x => x.blocked); const [w, setW] = React.useState(0); const gy = React.useRef(0);
  const at = React.useRef<Record<string, { y: number; h: number }>>({}); const some = React.useRef<Record<string, string[]>>({});   // a shelf or a deck shows only some of its Drops
  const blocks = blocksOf(d, posts, cuAt >= 0 ? posts[cuAt]?.id ?? null : null, p => isGone(blocked, p)); const now = React.useRef(blocks); now.current = blocks;
  const seen = React.useRef<string[]>([]); const [ids, setIds] = React.useState<string[]>([]);
  const wide = React.useMemo(() => ({ ids, flip: (id: string) => setIds(x => (x.includes(id) ? x.filter(y => y !== id) : [...x, id])) }), [ids]);
  const push = () => { const here = now.current.flatMap(b => b.posts.map(p => p.id)); for (const id of seen.current) if (!here.includes(id)) delete boxes.current[id]; seen.current = here;
    for (const b of now.current) { const k = b.posts[0].id; const box = at.current[k]; const only = some.current[k]; for (const p of b.posts) { if (box && (!only || only.includes(p.id))) boxes.current[p.id] = { y: gy.current + box.y, h: box.h }; else delete boxes.current[p.id]; } } };
  const all = posts.map(p => p.id).join(); React.useEffect(() => { push(); }, [all]); React.useEffect(() => () => { for (const id of seen.current) delete boxes.current[id]; }, []);   // a Drop that left is not counted as seen
  const Draw = DRAW[d]; const c: Ctx = { nav: navigation, play, full }; const big = font(d);
  return <Wide.Provider value={wide}><View onLayout={e => { gy.current = e.nativeEvent.layout.y; setW(e.nativeEvent.layout.width); push(); }}>
    {w ? blocks.map((b, i) => { const k = b.posts[0].id; return <React.Fragment key={k}>{b.catchUp ? catchUp : null}
      <View onLayout={e => { at.current[k] = { y: e.nativeEvent.layout.y, h: e.nativeEvent.layout.height }; push(); }}><FadeInUp index={i}>{b.card ? full(b.posts[0]) : <Draw b={b} w={w} c={c} big={big} show={ids => { some.current[k] = ids; push(); }} />}{b.card ? null : b.posts.filter(p => ids.includes(p.id)).map(p => <React.Fragment key={p.id}>{full(p)}</React.Fragment>)}</FadeInUp></View>
      {b.promo ? promo : null}{i === 0 ? mid : null}{b.ad ? ad : null}</React.Fragment>; }) : null}{w && !blocks.length ? mid : null}
  </View></Wide.Provider>;
}
