// Quiet hours: one night can have its own times, or none (audit E/039, features.quietDays, OFF).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { DAYS, nightWords, type Night, type Nights } from './quietRules';
import { CChip, CRow, ct } from './ui';
const HOURS = Array.from({ length: 24 }, (_, i) => i);
const Pick = ({ list, value, onPick }: { list: number[]; value: number; onPick: (h: number) => void }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{list.map(h => <CChip key={h} label={`${h}:00`} active={h === value} onPress={() => onPick(h)} />)}</View>;
export function QuietNights({ days, usual, save }: { days?: Nights; usual: { from: number; to: number }; save: (d: Record<string, Night | null>) => void }) {
  const on = useConfig(s => (s.cfg.features as any).quietDays === true); const [open, setOpen] = useState<string | null>(null); if (!on && !DAYS.some((_, i) => days?.[String(i)])) return null;   // switched off: saved nights still apply, so they can still be taken back
  return <><Text style={[ct.small, { marginTop: 10 }]}>{$t("app.chat.QuietNights.title", "Nights with their own times")}</Text>
    {DAYS.map((name, i) => { const k = String(i), n = days?.[k], own = on && n && !n.off ? n : null; if (!on && !n) return null; return <View key={k}>
      <CRow icon="moon" title={name} sub={nightWords(n)} onPress={() => setOpen(open === k ? null : k)} />
      {open === k ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>
        <CChip label={$t("app.chat.QuietNights.usual", "As usual")} active={!n} onPress={() => save({ [k]: null })} />
        {on ? <><CChip label={$t("app.chat.QuietNights.none", "No quiet hours")} active={!!n?.off} onPress={() => save({ [k]: { off: true } })} />
        <CChip label={$t("app.chat.QuietNights.own", "Own times")} active={!!own} onPress={() => save({ [k]: { from: usual.from, to: usual.to } })} /></> : null}</View>
        {own ? <><Text style={ct.small}>{$t("app.chat.QuietNights.from", "From")}</Text><Pick list={HOURS.filter(h => h >= 18 || h <= 2)} value={own.from} onPick={from => save({ [k]: { from, to: own.to } })} />
          <Text style={ct.small}>{$t("app.chat.QuietNights.until", "Until")}</Text><Pick list={HOURS.filter(h => h >= 5 && h <= 12)} value={own.to} onPick={to => save({ [k]: { from: own.from, to } })} /></> : null}</> : null}</View>; })}</>;
}
