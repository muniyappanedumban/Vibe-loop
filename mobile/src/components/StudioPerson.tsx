// Creator Studio: a drawn person and falling shapes over the film (features.avatarUse and the Studio parts "person" and "fall", OFF): how they stand on the stage, and the panel of the editor. The server draws the film (backend/app/studio_person.py).
import React, { useState } from 'react';
import { Image, Text, View } from 'react-native';
import Svg, { G, Path } from 'react-native-svg';
import { t as $t, useConfig } from '../lib/config';
import { batteryLow } from '../lib/lowBattery';
import { isLowEnd } from '../lib/deviceClass';
import { useStillFor } from '../lib/motion';
import { FALL_KINDS, POSES, faceNow, fallAt, isFall, isPerson, picsOf, talks, type FallKind, type Who } from '../lib/people';
import { usePeople } from '../lib/usePeople';
import { FALL_NAMES } from '../lib/wearNames';
import * as E from '../lib/studioEdit';
import { mediaUri } from './AudioPlayer';
import { LevelBar } from './LevelBar';
import { PersonPick } from './PersonPick';
import { Btn, Card, Chip, Choices, ToggleRow } from './UI';
import { vsp } from '../theme/tokens';
import { C, S, T } from '../theme/tokens';
const K = 'app.components.StudioPerson.'; const w = (k: string, en: string) => $t(K + k, en);
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const, gap = { marginBottom: S.md } as const;
type Edit = (f: (x: E.Project) => E.Project, tag?: string) => void;
const useStill = () => useStillFor('both.canvas_text_anim') || batteryLow();

/** The people of this moment. The mouth shows that somebody speaks; in the film it follows how loud the voice is. */
export function PeopleOver({ p, t, w: W, h: H }: { p: E.Project; t: number; w: number; h: number }) {
  const all = E.items(p, 'overlay').filter(isPerson), now = all.filter(i => t >= i.at && t < i.until), { people } = usePeople('films', !!all.length), still = useStill(); if (!now.length) return null; const voices = E.items(p, 'voice');
  return <>{now.map(i => { const l = i.layer, x = picsOf(people, l.who, l.wear ?? ''), round = l.frame === 'circle', r = x?.ratio ?? 0.75, k = l.scale ?? 1, d = Math.min(W, H) * 0.42 * k, ph = round ? d * 1.5 : H * 0.62 * k, pw = round ? d * 1.5 * r : ph * r;
    const box: any = round ? { width: d, height: d, borderRadius: d / 2, backgroundColor: l.back ?? '#22345F', left: (l.x ?? 0.5) * W - d / 2, top: (l.y ?? 1) * H - d } : { width: pw, height: ph, left: (l.x ?? 0.5) * W - pw / 2, top: (l.y ?? 1) * H - ph + H * 0.01 };
    if (!x) return people ? <View key={i.id} pointerEvents="none" style={{ position: 'absolute', ...box, backgroundColor: 'transparent', borderWidth: 2, borderStyle: 'dashed', borderColor: '#fff', alignItems: 'center', justifyContent: 'center', padding: 6 }}><Text style={{ color: '#fff', fontWeight: '700', textAlign: 'center', textShadowColor: '#000', textShadowRadius: 5 }}>{w('gone', 'Choose somebody else')}</Text></View> : null;
    const face = faceNow(t, talks(i, all, voices, t), still, l.rest === 'laugh' ? 'laugh' : 'plain'), pic = { position: 'absolute' as const, width: pw, height: ph, left: round ? (d - pw) / 2 : 0, top: 0 };
    return <View key={i.id} pointerEvents="none" style={{ position: 'absolute', overflow: 'hidden', ...box, transform: [{ scaleX: l.flip ? -1 : 1 }] }}>{POSES.map(q => (x.pics[q] ? <Image key={q} source={{ uri: mediaUri(x.pics[q]!) }} resizeMode="contain" style={{ ...pic, opacity: q === face ? 1 : 0 }} /> : null))}{x.over ? <Image source={{ uri: mediaUri(x.over) }} resizeMode="contain" style={pic} /> : null}</View>; })}</>;
}

const star = Array.from({ length: 10 }, (_, i) => { const a = (i * Math.PI) / 5 - Math.PI / 2, r = i % 2 ? 0.42 : 1; return `${(Math.cos(a) * r).toFixed(3)} ${(Math.sin(a) * r).toFixed(3)}`; }).join('L');
const SHAPE: Record<FallKind, string> = { petals: 'M-1 0C-1-.66 1-.66 1 0 1 .66-1 .66-1 0Z', stars: `M${star}Z`, confetti: 'M.9.43L-.9.43-.9-.43.9-.43Z', rain: 'M-.14-1.4H.14V1.4H-.14Z', diyas: 'M-1 0H1Q.8.8 0 .8-.8.8-1 0Z' }, FLAME = 'M0-1.05Q.3-.5.24-.2 0 .1-.24-.2-.3-.5 0-1.05Z';
export function FallOver({ p, t, w: W, h: H }: { p: E.Project; t: number; w: number; h: number }) {
  const i = E.items(p, 'overlay').find(x => isFall(x) && t >= x.at && t < x.until), slow = useStill() || isLowEnd(); if (!i) return null; const l = i.layer, s = t - i.at, what = (SHAPE[l.what as FallKind] ? l.what : 'petals') as FallKind;
  return <Svg pointerEvents="none" width={W} height={H} style={{ position: 'absolute', left: 0, top: 0 }}>{fallAt(l.many ?? 12, slow ? 0 : s).map((q, n) => { const r = Math.min(W, H) * (0.016 + 0.004 * (n % 4)), sway = slow ? 0 : W * 0.012 * Math.sin((2 * Math.PI * s) / 5);
    return <G key={n} transform={`translate(${q.x * W + sway} ${q.y * H}) rotate(${what === 'rain' || what === 'diyas' ? 0 : (n * 2.4 * 180) / Math.PI}) scale(${r})`}><Path d={SHAPE[what]} fill={l.colours?.[n % l.colours.length] ?? '#FFC22E'} />{what === 'diyas' ? <Path d={FLAME} fill="#FFC22E" /> : null}</G>; })}</Svg>;
}

/** Colours and shape of falling things for a chosen festival; the plain ones otherwise. */
export function FallPick({ value, most, onChange }: { value: { what: FallKind; colours: string[]; many: number } | null; most: number; onChange: (v: { what: FallKind; colours: string[]; many: number } | null) => void }) {
  const fest = useConfig(c => (c.cfg as any).festival as { fall?: string; colors?: string[]; calm?: boolean } | undefined), names = FALL_NAMES(), first = fest && !fest.calm && FALL_KINDS.includes(fest.fall as FallKind) ? (fest.fall as FallKind) : null; if (most < 1) return null;
  const own = first && fest?.colors?.length ? fest.colors.filter(c => /^#[0-9a-f]{6}$/i.test(c)).slice(0, 3) : [], PLAIN: Record<FallKind, string[]> = { petals: ['#F06A8A', '#FFB3C6', '#FFD23F'], stars: ['#FFD23F', '#FFFFFF', '#8FD3FF'], rain: ['#9CC9F5', '#CFE6FF', '#7FB2E5'], confetti: ['#E5484D', '#FFD23F', '#3B82F6'], diyas: ['#C2571A', '#A8441A', '#D9772B'] };
  return <View style={{ gap: 6 }}><View style={wrap}><Chip label={w('fall_none', 'None')} active={!value} onPress={() => onChange(null)} />{[...FALL_KINDS].sort((a, b) => Number(b === first) - Number(a === first)).map(k => <Chip key={k} label={names[k]} active={value?.what === k} onPress={() => onChange({ what: k, colours: k === first && own.length ? own : PLAIN[k], many: value?.many ?? Math.min(12, most) })} />)}</View>
    {value ? <LevelBar label={w('fall_many', 'How many')} min={1} value={Math.round((value.many / most) * 100)} text={String(value.many)} onChange={v => onChange({ ...value, many: Math.max(1, Math.round((v / 100) * most)) })} /> : null}</View>;
}

export function StudioPerson({ p, t, all, edit, open, fall }: { p: E.Project; t: number; all: number; edit: Edit; /** switched off: what is on the film can still be taken out */ open: boolean; fall: boolean }) {
  const xs = E.items(p, 'overlay').filter(isPerson), fs = E.items(p, 'overlay').filter(isFall), { on, people } = usePeople('films', open || fall || !!xs.length), [who, setWho] = useState<Who | null>(null), [name, setName] = useState(''), voices = E.items(p, 'voice');
  if (!(on && (open || fall)) && !xs.length && !fs.length) return null; const set = (x: E.Item, v: object, tag?: string) => edit(q => E.setItem(q, 'overlay', x.id, { layer: { ...x.layer, ...v } }), tag && tag + x.id), line = { borderTopWidth: 1, borderTopColor: C.line, marginTop: 12, paddingTop: vsp(8) }, end = t >= all - 0.2;
  const put = () => { if (!who) return; edit(q => E.addItem(q, 'overlay', { at: Math.min(t, all - 0.2), until: all, layer: { kind: 'person', who: who.who, wear: who.wear, value: name.slice(0, 40), x: xs.length ? 0.72 : 0.5, y: 1, scale: 1, flip: false, frame: 'none', act: 'talk' } })); setWho(null); };
  const times = (x: E.Item) => <View style={[wrap, { marginTop: 8 }]}><Btn small kind="ghost" title={w('start', 'Start here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { at: t }))} /><Btn small kind="ghost" title={w('end', 'End here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { until: t }))} /><Btn small kind="ghost" icon="trash" title={w('out', 'Take out')} onPress={() => edit(q => E.dropItem(q, 'overlay', x.id))} /></View>;
  return <>{on && open && people && xs.length < people.most ? <><PersonPick place="films" value={who} onChange={(v, n) => { setWho(v); setName(n); }} title={w('put_title', 'Put a person on')} />{who && picsOf(people, who.who, who.wear) ? <Btn small icon="plus" title={w('put', 'Put this person on the film')} disabled={end} onPress={put} style={{ alignSelf: 'flex-start', ...gap }} /> : null}</> : null}
    {xs.length ? <Card style={gap}><Text style={T.h3}>{w('on_film', 'People on the film')}</Text>{xs.map((x, n) => { const l = x.layer; return <View key={x.id} style={line}><Text style={T.body}>{l.value || (l.who === 'mine' ? w('mine', 'My avatar') : w('person', 'Person {n}').replace('{n}', String(n + 1)))}  <Text style={T.small}>{E.clock(x.at)}</Text></Text>
      <LevelBar label={w('height', 'Height on the picture')} value={Math.round((l.y ?? 1) * 100)} onChange={v => set(x, { y: v / 100 }, 'py')} /><LevelBar label={w('across', 'Left to right')} value={Math.round((l.x ?? 0.5) * 100)} onChange={v => set(x, { x: v / 100 }, 'px')} /><LevelBar label={w('size', 'Size')} min={15} value={Math.round((l.scale ?? 1) * 50)} onChange={v => set(x, { scale: Math.max(0.3, v / 50) }, 'ps')} />
      <View style={{ gap: 8 }}><Choices options={[{ key: 'none', label: w('whole', 'Whole') }, { key: 'circle', label: w('circle', 'In a circle') }]} value={l.frame ?? 'none'} onChange={v => set(x, { frame: v })} /><Choices options={[{ key: 'talk', label: w('talks', 'Talks') }, { key: 'still', label: w('still', 'Listens') }]} value={l.act ?? 'talk'} onChange={v => set(x, { act: v })} /></View>
      <ToggleRow label={w('mirror', 'Mirror')} value={l.flip === true} onChange={v => set(x, { flip: v })} />{times(x)}</View>; })}
      {xs.length > 1 && voices.length ? <View style={line}><Text style={T.h3}>{w('whose', 'Whose voice is it?')}</Text>{voices.map((v, n) => <View key={v.id} style={{ marginTop: 8, gap: 6 }}><Text style={T.small}>{v.name || w('voice_n', 'Voice {n}').replace('{n}', String(n + 1))} · {E.clock(v.at)}</Text><View style={wrap}>{xs.map((x, k) => <Chip key={x.id} label={x.layer.value || w('person', 'Person {n}').replace('{n}', String(k + 1))} active={v.by === x.id} onPress={() => edit(q => E.setItem(q, 'voice', v.id, { by: x.id }))} />)}</View></View>)}</View> : null}
      <Text style={[T.small, { marginTop: 10 }]}>{w('mouth', 'The mouth follows how loud the voice is. Here it only shows that somebody talks; you hear the voice in “See it whole” on the next page.')}</Text></Card> : null}
    {(on && fall && people && people.fallMost > 0) || fs.length ? <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('fall', 'Falling shapes')}</Text>{on && fall ? <FallPick most={people?.fallMost ?? 0} value={fs[0] ? (fs[0].layer as any) : null} onChange={v => edit(q => (!v ? (fs[0] ? E.dropItem(q, 'overlay', fs[0].id) : q) : fs[0] ? E.setItem(q, 'overlay', fs[0].id, { layer: { kind: 'fall', ...v } }) : E.addItem(q, 'overlay', { at: 0, until: all, layer: { kind: 'fall', ...v } })), 'fall')} /> : null}{fs.map(x => <View key={x.id}>{times(x)}</View>)}</Card> : null}</>;
}
