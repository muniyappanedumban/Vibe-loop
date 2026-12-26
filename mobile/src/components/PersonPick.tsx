// The one chooser of a person for films, clips, stickers, stories and pictures (features.avatarUse, OFF): one's own avatar or one of our drawn people, and what they wear. It makes nobody; that is MyAvatar.
// Way one, value + onChange: only the choice is told. Way two, then: one finished picture is made on this phone and handed to the page, which then opens its own "choose a photo" and finds it there.
import React, { useEffect, useRef, useState } from 'react';
import { Image, PixelRatio, Platform, Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { buzz } from '../lib/comfort';
import { t as $t, useConfig } from '../lib/config';
import type { Op } from '../lib/designKinds';
import { dataOf } from '../lib/dataOf';
import { hold } from '../lib/givenFiles';
import { groundOps, thingOps } from '../lib/groundPicture';
import { FILE } from '../lib/myAvatar';
import { noteMine } from '../lib/mineMark';
import { nextFor, picsOf, type Place, type Pose, type Who } from '../lib/people';
import { usePeople } from '../lib/usePeople';
import { THINGS, WEARS } from '../lib/wearNames';
import { wrap } from '../ideas/kit';
import { mediaUri } from './AudioPlayer';
import { AvatarShots } from './AvatarShots';
import { DesignSheet, type SheetRef } from './DesignSheet';
import { Icon } from './Icon';
import { Btn, Card, Chip } from './UI';
import { C, R, S, T } from '../theme/tokens';
const K = 'app.components.PersonPick.';
const festivalFirst = <X extends { festival: string[] }>(l: X[], today?: string) => (today ? [...l].sort((a, b) => Number(b.festival.includes(today)) - Number(a.festival.includes(today))) : l);

export function PersonPick({ place, value, onChange, then, title }: { place: Place; value?: Who | null; onChange?: (v: Who, name: string) => void; then?: () => unknown; title?: string }) {
  const { on, people: p, no } = usePeople(place), nav = useNavigation<any>(), [own, setOwn] = useState<Who | null>(null), v = value !== undefined ? value : own, today = useConfig(c => (c.cfg as any).festival?.id as string | undefined);
  const [face, setFace] = useState<Pose>('plain'), [ground, setGround] = useState<string | null>(null), [thing, setThing] = useState<string | null>(null), [busy, setBusy] = useState(false), [bad, setBad] = useState(''), [data, setData] = useState<string[] | null>(null), sheet = useRef<SheetRef>(null), live = useRef(true); useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const me = $t(K + 'me', 'My avatar'), names = WEARS(), x = v && p ? picsOf(p, v.who, v.wear) : null, step = v?.who === 'mine' ? nextFor(p?.mine, v.wear) : 'ready';
  if (!on || (!p && !no)) return null; if (!p) return <Text style={[T.small, { marginVertical: S.sm }]}>{no}</Text>; if (!p.items.length && !p.mine) return null;
  const pick = (w: Who) => { buzz(); setBad(''); setOwn(w); onChange?.(w, w.who === 'mine' ? me : p.items.find(i => i.id === w.who)?.name ?? ''); };
  const wears = festivalFirst(v?.who === 'mine' ? p.clothes : p.clothes.filter(c => p.items.find(i => i.id === v?.who)?.wears.includes(c.id)), today), row = (l: typeof wears) => <View style={wrap}>{l.map(c => <Chip key={c.id} label={names[c.id] ?? c.name} active={v?.wear === c.id} onPress={() => pick({ who: v!.who, wear: v?.wear === c.id ? '' : c.id })} />)}</View>, days = wears.filter(c => c.festival.length);
  // ---- way two: the picture
  const g = p.grounds.find(i => i.id === ground), th = p.things.find(i => i.id === thing), ratio = x?.ratio ?? 1, H = 1200, W = g ? 960 : Math.round(H * ratio), word = $t('app.screens.MyAvatar.mark', 'Avatar'), pw = Math.min(W, H * 0.92 * ratio), ph = pw / ratio;
  const ops: Op[] = [...(g ? groundOps(g, W, H) : []), { t: 'photo', x: g ? (W - pw) / 2 : 0, y: g ? H - ph : 0, w: g ? pw : W, h: g ? ph : H, n: 0, meet: true }, ...(x?.over ? [{ t: 'photo', x: g ? (W - pw) / 2 : 0, y: g ? H - ph : 0, w: g ? pw : W, h: g ? ph : H, n: 1, meet: true } as Op] : []), ...(th ? thingOps(th.parts, W * 0.32).map(o => (o.t === 'path' && o.at ? { ...o, at: [o.at[0] + W * 0.04, o.at[1] + H - W * 0.36, o.at[2]] as [number, number, number] } : o)) : []),
    ...(v?.who === 'mine' ? [{ t: 'rect', x: W / 2 - 78, y: H - 68, w: 156, h: 48, r: 24, fill: '#10121C', opacity: 0.62 }, { t: 'text', x: W / 2, y: H - 34, size: 30, weight: '700', anchor: 'middle', fill: '#FFFFFF', text: word }] as Op[] : [])];
  const use = async () => { if (busy || !x?.pics[face]) return; setBusy(true); setBad(''); try {
    const d = await Promise.all([x.pics[face]!, ...(x.over ? [x.over] : [])].map(u => dataOf(mediaUri(u)))); if (!live.current) return; setData(d); await new Promise(q => setTimeout(q, 500)); if (!live.current) return;      // drawn only from what is really here: a drawing made while a picture is still loading would be empty
    const k = Platform.OS === 'ios' ? 1 / PixelRatio.get() : 1, raw = (await sheet.current!.png(Math.round(W * k), Math.round(H * k))).replace(/^data:[^,]*,/, '').replace(/\s/g, ''), name = `${v!.who === 'mine' ? FILE : 'person'}.png`; let uri = `data:image/png;base64,${raw}`;
    if (Platform.OS !== 'web') { const F: any = await import('expo-file-system/legacy'); uri = `${F.cacheDirectory}${name.replace('.png', '')}-${Date.now()}.png`; await F.writeAsStringAsync(uri, raw, { encoding: 'base64' }); }
    if (!live.current) return; if (v!.who === 'mine') noteMine(uri); hold([{ uri, name, mime: 'image/png', size: Math.round(raw.length * 0.75), kind: 'image', w: W, h: H, ...(g ? {} : { clear: true }) }]); try { await then!(); } finally { hold([]); }
  } catch (e: any) { if (live.current) setBad(e?.message || $t(K + 'fail', 'The picture could not be made. Try again.')); } finally { if (live.current) { setBusy(false); setData(null); } } };
  const tile = (id: string, name: string, pic: string | undefined, alt: string) => { const sel = v?.who === id; return <Pressable key={id} accessibilityRole="radio" accessibilityState={{ checked: sel }} accessibilityLabel={alt} disabled={busy} onPress={() => pick({ who: id, wear: id === 'mine' && p.mine?.sets[v?.wear ?? ''] && sel ? v!.wear : '' })} style={{ width: 84, alignItems: 'center', gap: 4 }}>
    <View style={{ width: 72, height: 72, borderRadius: 36, overflow: 'hidden', backgroundColor: C.violetSoft, borderWidth: sel ? 3 : 1, borderColor: sel ? C.violet : C.line, alignItems: 'center', justifyContent: 'center' }}>{pic ? <Image source={{ uri: mediaUri(pic) }} style={{ width: 66, height: 88, marginTop: 14 }} resizeMode="cover" /> : <Icon name="user" size={28} color={C.violet} />}</View>
    <Text numberOfLines={2} style={[T.small, { textAlign: 'center' }]}>{name}</Text></Pressable>; };
  const firstSet = p.mine ? Object.values(p.mine.sets).find(s => s.plain) : undefined;
  return <Card style={{ gap: S.sm, marginBottom: S.md }}><Text accessibilityRole="header" style={T.h3}>{title ?? $t(K + 'title', 'A drawn person')}</Text>
    <View accessibilityRole="radiogroup" style={wrap}>{p.mine ? tile('mine', me, firstSet?.plain, me) : null}{p.items.map(i => tile(i.id, i.name, i.pics.plain, i.alt))}</View>
    {p.items.length ? <Text style={T.small}>{$t(K + 'ours', 'Our people are drawn for LoopVib. Free to use, also for a business.')}</Text> : null}
    {step === 'make' ? <Btn small icon="user" title={$t(K + 'make', 'Make my avatar')} onPress={() => nav.navigate('MyAvatar')} style={{ alignSelf: 'flex-start' }} /> : step === 'draw' && p.mine ? <AvatarShots key={v!.wear} mine={p.mine} wear={v!.wear} /> : step === 'wait' ? <Text accessibilityLiveRegion="polite" style={T.small}>{$t(K + 'wait', 'Your avatar pictures are still being checked. This takes a moment.')}</Text> : null}
    {v && step !== 'make' && wears.length ? <View style={{ gap: 6 }}><Text style={T.small}>{$t(K + 'every_day', 'Clothes for every day')}</Text>{row(wears.filter(c => !c.festival.length))}{days.length ? <><Text style={T.small}>{$t(K + 'festivals', 'Clothes for festivals')}</Text>{row(days)}</> : null}<Text style={T.small}>{$t(K + 'you_pick', 'You choose it. Nothing is put on by itself, and the face stays the same.')}</Text></View> : null}
    {then && x && step === 'ready' ? <View style={{ gap: 6 }}><View style={wrap}>{([['plain', $t(K + 'f_plain', 'Calm')], ['laugh', $t(K + 'f_laugh', 'Laughing')], ['talk', $t(K + 'f_talk', 'Speaking')]] as [Pose, string][]).map(([k, l]) => <Chip key={k} label={l} active={face === k} onPress={() => setFace(k)} />)}</View>
      {p.grounds.length ? <><Text style={T.small}>{$t(K + 'ground', 'Background')}</Text><View style={wrap}><Chip label={$t(K + 'clear', 'None')} active={!ground} onPress={() => setGround(null)} />{festivalFirst(p.grounds, today).map(i => <Chip key={i.id} label={names[i.id] ?? i.name} active={ground === i.id} onPress={() => setGround(i.id)} />)}</View></> : null}
      {p.things.length ? <><Text style={T.small}>{$t(K + 'thing', 'A small thing beside it')}</Text><View style={wrap}><Chip label={$t(K + 'clear', 'None')} active={!thing} onPress={() => setThing(null)} />{festivalFirst(p.things, today).map(i => <Chip key={i.id} label={THINGS()[i.id] ?? i.name} active={thing === i.id} onPress={() => setThing(i.id)} />)}</View></> : null}
      <Btn small icon="plus" title={busy ? '…' : $t(K + 'use', 'Use this person')} disabled={busy} onPress={() => void use()} style={{ alignSelf: 'flex-start' }} />
      {busy && data ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', opacity: 0.02 }}><DesignSheet ref={sheet} ops={ops} w={W} h={H} shown={120} photos={data} /></View> : null}</View> : null}
    {bad ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{bad}</Text> : null}</Card>;
}
