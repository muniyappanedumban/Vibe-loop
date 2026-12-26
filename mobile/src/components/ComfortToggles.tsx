// Curated #048 / #049: plain mode and vibration, shown in the accessibility card only while the admin has them on.
import { t as $t } from '../lib/config';
import React from 'react';
import { Platform, Text, View } from 'react-native';
import { useConfig } from '../lib/config';
import { useComfort } from '../lib/comfort';
import { buzzOffered, Buzz } from '../lib/comfortRule';
import { Row, Segmented, Toggle } from './UI';
import { NewMark } from './Tip';
import { S, T } from '../theme/tokens';

export function ComfortToggles() {
  const f = useConfig(s => s.cfg.features); const { plain, buzz, still, set } = useComfort();
  return <>
    {f.plainMode === true ? <Row icon="eye" title={$t("app.components.ComfortToggles.plain_mode", "Plain mode")} sub={$t("app.components.ComfortToggles.no_animations_or_background_pictures_and_", "No animations or background pictures, and a shorter Glow home")}
      right={<Toggle label={$t("app.components.ComfortToggles.plain_mode", "Plain mode")} value={plain} onChange={v => set({ plain: v })} />} /> : null}
    {(f as any).lessMotion === true ? <NewMark id="lessMotion" style={{ alignSelf: 'flex-start', marginTop: S.md }} /> : null}
    {(f as any).lessMotion === true ? <Row icon="pause" title={$t("app.components.ComfortToggles.less_motion", "Less motion")} sub={$t("app.components.ComfortToggles.less_motion_sub", "Fewer moving parts across the app. Your phone's own setting still counts.")}
      right={<Toggle label={$t("app.components.ComfortToggles.less_motion", "Less motion")} value={still === true} onChange={v => set({ still: v })} />} /> : null}
    {buzzOffered(f, Platform.OS) ? <View style={{ marginTop: S.md }}>
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.components.ComfortToggles.vibrate_when_i_tap", "Vibrate when I tap")}</Text>
      <Segmented options={[{ key: 'off', label: $t("app.components.ComfortToggles.off", "Off") }, { key: 'light', label: $t("app.components.ComfortToggles.light", "Light") }, { key: 'strong', label: $t("app.components.ComfortToggles.strong", "Strong") }]} value={buzz} onChange={(v: Buzz) => set({ buzz: v })} />
    </View> : null}
  </>;
}
