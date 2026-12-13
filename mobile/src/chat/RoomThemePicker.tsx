// R167-14 VibeRooms (features.vibeRooms, OFF): a group's owner or admins pick one of the themes the LoopVib admin made. A theme sets the group's slow mode,
// who may post and its voice room, so what it changes is written under its name before anybody taps it.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { CCard, CChip, ct } from './ui';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { vibeRoomsOn, type RoomTheme } from '../lib/vibeModules';
import { S } from '../theme/tokens';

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
