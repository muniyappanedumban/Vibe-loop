// Hours in which friends see me as offline, each day (owner row 643; features.ghostSchedule, OFF). Shown while the switch is on, and to anyone who has hours set,
// so they can always take them back.
import React from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { connectRealtime, disconnectRealtime } from '../lib/realtime';
import { CBtn, CRow, CToggle, ct } from './ui';
import { GHOST_AT, clockHour, nextHour, type GhostAt } from './ghostRules';

export function GhostHours({ at, save }: { at?: GhostAt | null; save: (b: { ghost_at: GhostAt | null }) => Promise<void> }) {
  const on = useConfig(s => (s.cfg.features as any).ghostSchedule === true);
  if (!on && !at) return null;
  const title = $t("app.chat.GhostHours.title", "Offline at set hours");
  const put = async (v: GhostAt | null) => { await save({ ghost_at: v && { ...v, tz: -new Date().getTimezoneOffset() } }); disconnectRealtime(); setTimeout(connectRealtime, 300); };   // the connection learns the new hours
  const Hour = ({ k, label }: { k: 'start' | 'end'; label: string }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 4 }}>
    <Text style={[ct.small, { flex: 1 }]}>{label}</Text>
    <CBtn small kind="ghost" title={$t("app.chat.GhostHours.earlier", "Earlier")} disabled={!on} onPress={() => put(nextHour(at!, k, -1))} />
    <Text style={[ct.h3, { minWidth: 72, textAlign: 'center' }]}>{clockHour(at![k])}</Text>
    <CBtn small kind="ghost" title={$t("app.chat.GhostHours.later", "Later")} disabled={!on} onPress={() => put(nextHour(at!, k, 1))} />
  </View>;
  return <>
    <CRow icon="clock" title={title} sub={$t("app.chat.GhostHours.sub", "Every day, friends see you as offline in these hours")} right={<CToggle value={!!at} onChange={v => put(v ? GHOST_AT : null)} label={title} />} />
    {at ? <>{Hour({ k: 'start', label: $t("app.chat.GhostHours.from", "From") })}{Hour({ k: 'end', label: $t("app.chat.GhostHours.until", "Until") })}</> : null}
  </>;
}
