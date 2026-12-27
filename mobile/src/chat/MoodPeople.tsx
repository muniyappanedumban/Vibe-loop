// The people whose Moods I can see, one small row each: the ring has a part for every Mood (new ones in colour, opened ones grey), then the name, what the
// newest one is, when, and a small picture of it. Both looks of the Moods page draw this (UpdatesSimple, Vibes), so there is one list.
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { S, vfs } from '../theme/tokens';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { MoodThumb } from './media';
import { BubbleMoji } from './BubbleMojiView';
import { inkOn } from '../lib/contrast';
import { moodRows, withOpened, type MoodRow } from './inbox';
import { useMoodsOpened } from './moodsOpened';
import { left } from '../lib/moodView';
import { chat, useChat, type CUser, type Status } from './useChat';
import { CAvatar, CBtn, CIconBtn, ct, when } from './ui';

const K = 'app.chat.MoodPeople.';
/** `n` parts round the face; the first `seen` of them are grey. */
export function MoodRing({ n, seen, size = 52, children }: { n: number; seen: number; size?: number; children: React.ReactNode }) {
  const r = size / 2 - 1.5, all = 2 * Math.PI * r, parts = Math.min(n, 12), gap = parts > 1 ? 4 : 0, one = parts ? all / parts : all; const old = Math.round((seen / Math.max(1, n)) * parts);
  return <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
    {parts ? <Svg width={size} height={size} style={{ position: 'absolute', transform: [{ rotate: '-90deg' }] }}>{Array.from({ length: parts }).map((_, i) => <Circle key={i} cx={size / 2} cy={size / 2} r={r} fill="none" stroke={i < old ? CC.line : CC.teal} strokeWidth={2.5} strokeLinecap="round"
      strokeDasharray={[Math.max(1, one - gap), all - Math.max(1, one - gap)]} strokeDashoffset={-(i * one + gap / 2)} />)}</Svg> : null}
    {children}</View>;
}
/** What it is, in a word or two: its own words if it has any. */
export function moodIs(s: Status): string {
  const k = (s.media?.kind as string) ?? s.kind; if (s.text) return s.text;
  return k === 'image' || k === 'photo' ? $t(K + 'photo', 'Photo') : k === 'video' ? $t(K + 'video', 'Video') : k === 'audio' || k === 'voice' ? $t(K + 'voice', 'Voice') : $t(K + 'mood', 'Mood');
}
function Small({ s }: { s: Status }) {
  const k = s.media?.kind as string | undefined; const bg = s.bg ?? CC.teal;
  return <View style={{ width: 40, height: 52, borderRadius: 10, overflow: 'hidden', backgroundColor: k ? CC.line : bg, alignItems: 'center', justifyContent: 'center' }} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    {k === 'image' ? <MoodThumb uri={s.media!.url} kind="image" lens={(s.media as any).lens} /> : k ? <ChatIcon name={k === 'video' ? 'video' : 'mic'} size={18} color={CC.ink} /> : s.moji ? <BubbleMoji id={s.moji} size={30} />
      : <Text numberOfLines={3} maxFontSizeMultiplier={1} style={{ color: inkOn(bg), fontSize: 8, lineHeight: 10, fontWeight: '700', textAlign: 'center', padding: 3 }}>{s.text}</Text>}</View>;
}
const ends = (s: Status) => { const l = left(s.expiresAt, Date.now()); return !l ? '' : (l.unit === 'hours' ? $t(K + 'ends_h', 'ends in {n} h') : $t(K + 'ends_m', 'ends in {n} min')).replace('{n}', String(l.n)); };
const line = { flexDirection: 'row' as const, alignItems: 'center' as const, gap: S.md, minHeight: 64 };

/** My own row: how many are up and when the newest ends; the face opens them, + makes one. */
export function MyMoodRow({ name, hue, uri, mine, onOpen, onAdd }: { name: string; hue: number; uri?: string | null; mine: Status[]; onOpen: (s: Status) => void; onAdd: () => void }) {
  const sending = chat.pendingStatuses(), stuck = sending.find(s => s.failed), n = mine.length;
  const said = stuck ? stuck.failed! : sending.length ? $t(K + 'sending', 'Sending…') : n ? [n === 1 ? $t(K + 'one', '1 Mood') : $t(K + 'many', '{n} Moods').replace('{n}', String(n)), when(mine[0].at), ends(mine[0])].filter(Boolean).join(' · ') : $t(K + 'tap_add', 'Share a photo, video or words');
  return <View style={line}>
    <Pressable onPress={() => (n ? onOpen(mine[n - 1]) : onAdd())} accessibilityRole="button" accessibilityLabel={n ? $t(K + 'see_mine', 'See my Moods') : $t(K + 'add', 'Add a Mood')} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
      <MoodRing n={n} seen={0}><CAvatar name={name} h={hue} uri={uri} size={42} /></MoodRing>
      <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(15) }]}>{$t(K + 'my_mood', 'My Mood')}</Text><Text numberOfLines={2} style={[ct.small, !!stuck && { color: CC.coral }]}>{said}</Text></View></Pressable>
    <CIconBtn size={44} name="plus" label={$t(K + 'add', 'Add a Mood')} onPress={onAdd} />
  </View>;
}
function PersonRow({ r, onOpen }: { r: MoodRow<Status>; onOpen: (s: Status) => void }) {
  const by = r.last.by as CUser, n = r.all.length; const what = moodIs(r.last); const sub = [when(r.last.at), n > 1 ? $t(K + 'many', '{n} Moods').replace('{n}', String(n)) : null, r.last.city || null].filter(Boolean).join(' · ');
  return <Pressable onPress={() => onOpen(r.open)} accessibilityRole="button" accessibilityLabel={`${by.name}, ${what}, ${sub}${r.fresh ? `, ${$t(K + 'new', 'New')}` : ''}`} style={({ pressed }) => [line, { borderTopWidth: 1, borderTopColor: CC.line, opacity: pressed ? 0.7 : 1 }]}>
    <MoodRing n={n} seen={n - r.fresh}><CAvatar name={by.name} h={by.hue} uri={(by as any).avatar} size={42} /></MoodRing>
    <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{by.name}</Text><Text style={[ct.small, r.fresh > 0 && { color: CC.ink }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{what}</Text><Text style={ct.tiny} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sub}</Text></View>
    <Small s={r.last} />
  </Pressable>;
}
/** Everybody else: first who has something new, then who I have already seen. */
export function MoodPeople({ list, me, onOpen }: { list: readonly Status[]; me?: string | null; onOpen: (s: Status) => void }) {
  const opened = useMoodsOpened(s => s.ids); const all = useChat(s => s.statuses.length); const [more, setMore] = useState(true); const [busy, setBusy] = useState(false);   // the server gives 100 at a time: a page of older ones on a tap
  const older = () => { if (busy) return; setBusy(true); chat.loadOlderStatuses().then(n => setMore(n >= 100)).catch(() => {}).finally(() => setBusy(false)); }; const rows = moodRows(withOpened(list, opened, me), me), fresh = rows.filter(r => r.fresh), old = rows.filter(r => !r.fresh);
  const part = (t: string, l: MoodRow<Status>[]) => l.length ? <><Text style={[ct.tiny, { marginTop: S.md, marginBottom: S.xs }]} accessibilityRole="header">{t}</Text>{l.map(r => <PersonRow key={r.id} r={r} onOpen={onOpen} />)}</> : null;
  return <>{part($t(K + 'new', 'New'), fresh)}{part($t(K + 'seen', 'Seen'), old)}{all >= 100 && more ? <CBtn small kind="ghost" title={busy ? '…' : $t(K + 'older', 'Older Moods')} disabled={busy} style={{ alignSelf: 'center', marginTop: S.sm }} onPress={older} /> : null}</>;
}
