import { sayWith } from '../lib/sayWith';
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Choices } from './UI';
import { useStore } from '../store/useStore';
import { lowBatteryPrefOf, setLowBatteryPref } from '../lib/lowBattery';

/** Mounted once in App: hands the person's saved choice (settings.lowBattery) to lib/lowBattery. Draws nothing. */
export function LowBatteryHost() {
  const pref = useStore(st => (st.settings as any).lowBattery); useEffect(() => { setLowBatteryPref(pref); }, [pref]); return null;
}

/** Look & accessibility: the person's own switch for low-battery mode. Hidden while the admin switch (features.lowBatteryMode) is off. */
export function LowBatteryCard() {
  const feature = useConfig(x => (x.cfg.features as any).lowBatteryMode === true); const pct = useConfig(x => Number((x.cfg as any).limits?.lowBatteryPct) || 20);
  const pref = lowBatteryPrefOf(useStore(st => (st.settings as any).lowBattery));
  if (!feature) return null;
  const options = [{ key: 'auto' as const, label: sayWith($t('app.components.LowBattery.auto', "Auto at {x}"), `${pct}%`) }, { key: 'on' as const, label: $t("app.components.LowBattery.on", "Always on") }, { key: 'off' as const, label: $t("app.components.LowBattery.off", "Off") }];
  return <Card style={{ marginTop: 12 }}>
    <Text accessibilityRole="header" style={T.h3}>{$t("app.components.LowBattery.title", "Low-battery mode")}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{$t("app.components.LowBattery.why", "Stops heavy animations and video autoplay so your battery lasts longer. Nothing else changes.")}</Text>
    <Choices options={options} value={pref} onChange={k => (useStore.getState().setSetting as any)('lowBattery', k)} />
  </Card>;
}
