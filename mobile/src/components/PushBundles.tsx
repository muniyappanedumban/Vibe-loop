// Glow pushes in one bundle: by time, or earlier once enough of them wait (audit E/036, features.pushBundles, OFF). Server: notif_rules.py.
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { inTurn, saver } from '../lib/saver';
import { useGet } from '../lib/useGet';
import { Card, Chip, Row, Toggle } from './UI';
type Rules = { digest: { on: boolean; everyMin: number; atCount?: number; usual?: boolean }; options?: { usual?: boolean } };
const EVERY: [number, string][] = [[30, '30 min'], [60, '1 hour'], [180, '3 hours'], [720, '12 hours'], [1440, '1 day']];
export function PushBundles() {
  const on = useConfig(s => (s.cfg.features as any).pushBundles === true); const { d, setD, err } = useGet<Rules>(on && online() ? '/me/notif-rules' : null); const [no, setNo] = useState('');
  const keep = useRef(inTurn(saver<Rules>({ set: r => { setD(x => ({ ...x, ...r })); setNo(''); }, load: () => call('GET', '/me/notif-rules'), fail: e => setNo(e.message) }))).current;
  if (!on || !online() || (!d && !err)) return null; if (!d) return <Card style={{ marginTop: S.md }}><Text style={T.small}>{err}</Text></Card>;
  const g = d.digest, at = g.atCount ?? 0, set = (x: Partial<Rules['digest']>) => keep(() => call<Rules>('PUT', '/me/notif-rules', { digest: x })), row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8, marginVertical: S.sm };
  return <Card style={{ marginTop: S.md }}>
    <Row icon="bell" title={$t("app.components.PushBundles.title", "Bundle Glow notifications")} sub={$t("app.components.PushBundles.sub", "One notification for several updates")} right={<Toggle label={$t("app.components.PushBundles.title", "Bundle Glow notifications")} value={g.on} onChange={v => set({ on: v })} />} />
    {g.on ? <><Text style={T.small}>{$t("app.components.PushBundles.every", "At the latest after")}</Text><View style={row}>{EVERY.map(([m, l]) => <Chip key={m} label={l} active={g.everyMin === m} onPress={() => set({ everyMin: m })} />)}</View>
      {d.options?.usual && g.everyMin === 1440 ? <Row title={$t("app.components.PushBundles.usual", "When I usually read")} sub={$t("app.components.PushBundles.usual_sub", "We count the hours at which you read notifications. Turning this off deletes the count.")} right={<Toggle label={$t("app.components.PushBundles.usual", "When I usually read")} value={g.usual === true} onChange={v => set({ usual: v })} />} /> : null}
      <Text style={T.small}>{$t("app.components.PushBundles.at", "Or as soon as this many wait")}</Text><View style={row}>{[0, 5, 10, 20].map(n => <Chip key={n} label={n ? String(n) : $t("app.components.PushBundles.never", "Only by time")} active={at === n} onPress={() => set({ atCount: n })} />)}</View></> : null}
    {no ? <Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.small, { color: C.danger }]}>{no}</Text> : null}
  </Card>;
}
