// R167-14 VibeRooms (features.vibeRooms, OFF): a group's owner or admins pick one of the themes the LoopVib admin made. A theme sets the group's slow mode,
// who may post and its voice room, so what it changes is written under its name before anybody taps it.
import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SvgXml } from 'react-native-svg';
import { CCard, CChip, ct } from './ui';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { vibeRoomsOn, type RoomTheme } from '../lib/vibeModules';
import { C, S } from '../theme/tokens';
import { PressScale, useMotion } from '../lib/motion';
import { liveSheet } from '../theme/liveSheet';
import { home, iconTok, MOODS, onMoods, roomLook, wallSvg } from '../lib/moodSet';
import { useMoodGates, useRoomMoodOn } from '../lib/moodGates';
import { MoodEmoji, MoodMoving } from '../components/MoodEmoji';
import { chat } from './useChat';

export function RoomThemePicker({ cid, theme, onDone, show }: { cid: string; theme?: string | null; onDone: () => void; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(s => vibeRoomsOn(s.cfg.features)); const [items, setItems] = useState<RoomTheme[]>([]); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; if (on) call<{ items: RoomTheme[] }>('GET', '/vibe-rooms/themes').then(r => { if (live) setItems(r.items); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on || !items.length) return null;      // no theme made yet: nothing to choose
  const put = async (id: string | null) => { if (busy) return; setBusy(true); try { await call('PUT', `/conv/${encodeURIComponent(cid)}/theme`, { theme: id }); show(id ? $t("app.chat.RoomTheme.set", "Room theme set") : $t("app.chat.RoomTheme.gone", "Theme removed. The group's rules stay as they are.")); onDone(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const does = (r: RoomTheme['rules']) => [r.slowModeSec ? $t("app.chat.RoomTheme.slow", "slow mode {n} s").replace('{n}', String(r.slowModeSec)) : $t("app.chat.RoomTheme.no_slow", "no slow mode"), r.onlyAdminsPost ? $t("app.chat.RoomTheme.admins", "only admins post") : $t("app.chat.RoomTheme.all", "everyone posts"),
    r.voiceRoom ? $t("app.chat.RoomTheme.voice", "voice room on") : '', r.stage ? $t("app.chat.RoomTheme.stage", "calls start as a stage") : ''].filter(Boolean).join(', ');
  return <CCard style={{ marginBottom: 10, gap: S.sm }}>
    <Text style={ct.h3}>{$t("app.chat.RoomTheme.title", "Room theme")}</Text>
    <Text style={ct.small}>{$t("app.chat.RoomTheme.about", "A theme changes this group's rules at once.")}</Text>
    {items.map(t => <View key={t.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      <View style={{ width: 18, height: 18, borderRadius: 9, backgroundColor: t.colours.bg ?? 'transparent', borderWidth: 3, borderColor: t.colours.fg ?? t.colours.bg ?? 'transparent' }} />
      <CChip label={t.name} active={theme === t.id} onPress={() => { void put(t.id); }} /><Text style={[ct.small, { flex: 1 }]}>{does(t.rules)}</Text></View>)}
    {theme ? <CChip label={$t("app.chat.RoomTheme.none", "No theme")} onPress={() => { void put(null); }} /> : null}
  </CCard>;
}

// ---------------------------------------------------------------- LoopVib chat mood (owner 26 Dec; features.chatRoomMood, OFF)
// One of the 24 moods recolours MY view of one chat: my bubbles take the mood's shade, the wallpaper its pattern faintly, the top its picture.
// Kept per person like a wallpaper (PUT /conv/{id}/room-mood); the group's VibeRooms theme above and Mood Bubble stay exactly as they are.
/** The choice, under the chat's settings. */
export function RoomMoodPicker({ cid, mood, show }: { cid: string; mood?: string | null; show: (m: string, err?: boolean) => void }) {
  const on = useRoomMoodOn(); const g = useMoodGates(); const mo = useMotion('hush.mood_press'); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const put = async (m: string | null) => {
    if (busy) return; setBusy(true);
    try { await call('PUT', `/conv/${encodeURIComponent(cid)}/room-mood`, { mood: m }); await chat.refreshConvs(); show(m ? $t('app.chat.RoomMood.set', 'Chat mood set. Only you see it.') : $t('app.chat.RoomMood.gone', 'Chat mood off')); }
    catch (e: any) { show(e?.message ?? $t('app.chat.RoomMood.not_saved', 'Not saved'), true); } finally { setBusy(false); }
  };
  return <CCard style={{ marginBottom: 10, gap: S.sm }}>
    <Text style={ct.h3}>{$t('app.chat.RoomMood.title', 'Chat mood')}</Text>
    <Text style={ct.small}>{$t('app.chat.RoomMood.about', 'Colours this chat for you: your bubbles, the wallpaper and the picture at the top. Only you see it.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }} accessibilityRole="radiogroup">{onMoods(g).map(m => (
      <PressScale key={m} scaleTo={mo ? 0.9 : 1} onPress={() => { void put(m); }} accessibilityRole="radio" accessibilityState={{ selected: mood === m, busy }} accessibilityLabel={MOODS[m][0]}
        style={[rs.cell, mood === m && { borderColor: C.violet }]}><MoodEmoji tok={home(m)} size={34} hidden /></PressScale>))}</View>
    {mood ? <CChip label={$t('app.chat.RoomMood.none', 'No chat mood')} onPress={() => { void put(null); }} /> : null}
  </CCard>;
}
/** The palette at the top of the chat: the chat mood's picture (moving where motion place hush.mood_room_picture allows), else the palette icon. */
export function RoomMoodBadge({ mood, onPress }: { mood?: string | null; onPress: () => void }) {
  const on = useRoomMoodOn(); const mo = useMotion('hush.mood_room_picture'); const g = useMoodGates();
  if (!on) return null;
  const tok = mood && MOODS[mood] ? home(mood) : iconTok('palette', g.iconStyle, mood);
  return <Pressable onPress={onPress} accessibilityRole="button" hitSlop={4} style={rs.badge}
    accessibilityLabel={mood && MOODS[mood] ? `${$t('app.chat.RoomMood.title', 'Chat mood')}: ${MOODS[mood][0]}` : $t('app.chat.RoomMood.title', 'Chat mood')}>
    <MoodMoving tok={tok} size={30} on={mo && !!mood} hidden /></Pressable>;
}
/** My bubbles' colours under a chat mood (light to deep of its shade); null: the chat's own theme as today. */
export function useRoomBubble(mood?: string | null): [string, string] | null {
  const on = useRoomMoodOn(); const l = on ? roomLook(mood) : null;
  return l ? [l.deep, l.deep] : null;      // deep: the shade that stays readable behind white words
}
/** The faint pattern behind the chat (only when the chat has no wallpaper of its own). */
export function RoomMoodWall({ mood }: { mood?: string | null }) {
  const on = useRoomMoodOn(); const l = on ? roomLook(mood) : null;
  if (!l) return null;
  const xml = wallSvg(l.shade, l.pattern);
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={[StyleSheet.absoluteFill, { backgroundColor: l.light + '33' }]}>
    {xml ? <SvgXml xml={xml} width="100%" height="100%" /> : null}</View>;
}
const rs = liveSheet(() => StyleSheet.create({
  cell: { width: 48, height: 48, borderRadius: 14, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: 'transparent' },
  badge: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
}));
