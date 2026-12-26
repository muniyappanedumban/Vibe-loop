// The avatar maker with moods (features.avatarMoods, OFF): hair, colours, an extra and a mood; a tap on the face mixes a surprise. Drawn on this phone. It becomes a photo of mine only with "Use as".
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Pressable, Text, View } from 'react-native';
import { t as $t } from '../../lib/config';
import { colourName } from '../../lib/colourName';
import { keep, kept } from '../../lib/engineKept';
import { buzz } from '../../lib/comfort';
import { useEngineRun } from '../../lib/engineRun';
import { useScreenFocused } from '../../lib/oneSound';
import { COLOURS, EXTRAS, FIRST, HAIRS, LOOKS, MOODS, SKINS, cleanYou, faceAt, surpriseYou, type You } from '../../lib/moods';
import { useEngineValues } from '../../lib/socialEngines';
import { svgFile } from '../../lib/svgFile';
import { uploadMedia } from '../../lib/uploads';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip } from '../UI';
import { MoodFace } from './MoodFace';
const K = 'app.components.engines.AvatarMoods.';
const hairs = (): Record<You['hair'], string> => ({ Long: $t(K + 'long', 'Long'), Waves: $t(K + 'waves', 'Waves'), Bob: $t(K + 'bob', 'Bob'), Bun: $t(K + 'bun', 'Bun'), Curls: $t(K + 'curls', 'Curls'), Short: $t(K + 'short', 'Short'), Fade: $t(K + 'fade', 'Fade'), Headscarf: $t(K + 'scarf', 'Headscarf') });
const extras = (): Record<You['extra'], string> => ({ None: $t(K + 'none', 'Nothing extra'), Glasses: $t(K + 'glasses', 'Glasses'), Earrings: $t(K + 'earrings', 'Earrings'), Beard: $t(K + 'beard', 'Beard') });
const moods = (): Record<You['mood'], string> => ({ Happy: $t(K + 'happy', 'Happy'), Wow: $t(K + 'wow', 'Wow'), Wink: $t(K + 'wink', 'Wink'), Calm: $t(K + 'calm', 'Calm') });
const Dots = ({ list, value, onPick, label }: { list: string[]; value: number; onPick: (i: number) => void; label: string }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{list.map((c, i) => <Pressable key={c} onPress={() => onPick(i)} accessibilityRole="button" accessibilityState={{ selected: value === i }} accessibilityLabel={`${label}: ${colourName(c)}`} hitSlop={6}
  style={{ width: 34, height: 34, borderRadius: 17, backgroundColor: c, borderWidth: value === i ? 3 : 1, borderColor: value === i ? C.ink : C.line }} />)}</View>;
export function AvatarMoods({ onUse }: { onUse: (field: 'avatar_social' | 'avatar_chat', url: string, you?: You) => void }) {
  const { avatarHair, avatarMood } = useEngineValues('avatarMoods'); const { still, save } = useEngineRun('avatarMoods'), here = useScreenFocused(); const [open, setOpen] = useState(false); const [you, setYou] = useState<You>(() => cleanYou({ hair: avatarHair, mood: avatarMood })); const [t, setT] = useState(1); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const svg = useRef<any>(null); const pop = useRef(new Animated.Value(1)).current;
  useEffect(() => { if (!open) return; let live = true; kept<You>('you').then(v => { if (live && v) setYou(o => cleanYou(v, o)); }); return () => { live = false; }; }, [open]);
  useEffect(() => { if (!open || still || save || !here || busy) return; const t0 = Date.now(), i = setInterval(() => setT(1 + (Date.now() - t0) / 1000), 90); return () => clearInterval(i); }, [open, still, save, here, busy]);
  if (!open) return <Btn small kind="ghost" icon="user" title={$t('app.components.AvatarMaker.make', 'Make an avatar')} onPress={() => setOpen(true)} style={{ marginTop: S.sm }} />;
  const put = (y: You) => { setYou(y); keep('you', y); if (still) return; pop.setValue(0.86); Animated.spring(pop, { toValue: 1, speed: 14, bounciness: 14, useNativeDriver: true }).start(); }; const set = (p: Partial<You>) => put({ ...you, ...p });
  // the photo shows the mood itself, not the blink of that moment
  const use = async (field: 'avatar_social' | 'avatar_chat') => { if (busy) return; setBusy(true); setErr(null); setT(1); try { await new Promise(r => setTimeout(r, 60)); const f = await svgFile(svg.current, 640, 640, 'avatar'); const { url } = await uploadMedia(f.uri, 'image/png', 'avatar.png'); onUse(field, url, you); } catch (e: any) { setErr(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.')); } finally { setBusy(false); } };
  const H = hairs(), X = extras(), M = moods(); const Line = ({ title, children }: { title: string; children: React.ReactNode }) => <View style={{ gap: 6, marginTop: S.md }}><Text style={T.small}>{title}</Text>{children}</View>; const chips = (list: readonly string[], now: string, names: Record<string, string>, pick: (v: any) => void) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{list.map(v => <Chip key={v} label={names[v]} active={now === v} onPress={() => pick(v)} />)}</View>;
  return <Card style={{ marginTop: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(K + 'title', 'You, but looped')}</Text>
    <Pressable onPress={() => { buzz(); put(surpriseYou(Math.random)); }} accessibilityRole="button" accessibilityLabel={$t(K + 'mix', 'Tap the face for a surprise mix')} accessibilityHint={`${H[you.hair]}, ${X[you.extra]}, ${M[you.mood]}`} style={{ alignSelf: 'center', marginTop: S.sm }}><Animated.View style={{ width: 200, height: 200, borderRadius: 100, overflow: 'hidden', transform: [{ scale: pop }] }}><MoodFace ref={svg} you={you} size={200} face={faceAt(you.mood, busy ? 1 : t)} /></Animated.View></Pressable>
    <Text style={[T.small, { textAlign: 'center', marginTop: 6 }]}>{$t(K + 'mix', 'Tap the face for a surprise mix')} · {$t(K + 'many', '{n} looks').replace('{n}', String(LOOKS))}</Text>{err ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 6 }]}>{err}</Text> : null}
    {Line({ title: $t(K + 'mood', 'Mood'), children: chips(MOODS, you.mood, M, mood => set({ mood })) })}{Line({ title: $t(K + 'hair', 'Hair'), children: chips(HAIRS, you.hair, H, hair => set({ hair })) })}
    {Line({ title: $t('app.components.AvatarMaker.hair_colour', 'Hair colour'), children: <Dots list={COLOURS} value={you.colour} onPick={colour => set({ colour })} label={$t('app.components.AvatarMaker.hair_colour', 'Hair colour')} /> })}{Line({ title: $t('app.components.AvatarMaker.skin', 'Skin'), children: <Dots list={SKINS} value={you.skin} onPick={skin => set({ skin })} label={$t('app.components.AvatarMaker.skin', 'Skin')} /> })}
    {Line({ title: $t(K + 'extra', 'Extra'), children: chips(EXTRAS, you.extra, X, extra => set({ extra })) })}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn small title={$t('app.components.AvatarMaker.use_glow', 'Use as Glow photo')} disabled={busy} onPress={() => use('avatar_social')} /><Btn small title={$t('app.components.AvatarMaker.use_hush', 'Use as Hush photo')} disabled={busy} onPress={() => use('avatar_chat')} />
      <Btn small kind="ghost" title={$t(K + 'first', 'Start again')} onPress={() => put(cleanYou({ hair: avatarHair, mood: avatarMood }, FIRST))} /><Btn small kind="ghost" title={$t('app.components.AvatarMaker.close', 'Close')} onPress={() => setOpen(false)} /></View></Card>;
}
