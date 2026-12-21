import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Card } from './UI';
import { Icon } from './Icon';
import { useConfig, t as $t } from '../lib/config';
import { isDark } from '../theme/appearance';
import { DESIGN_NAMES, design, setDesign, type DesignName } from '../theme/designs';

const NAMES = (): Record<DesignName | 'current', string> => ({ current: $t("app.components.DesignPicker.current", "Today"), stage: $t("app.components.DesignPicker.stage", "Stage"), tiles: $t("app.components.DesignPicker.tiles", "Tiles"), aura: $t("app.components.DesignPicker.aura", "Aura"), saffron: $t("app.components.DesignPicker.saffron", "Saffron"), clean: $t("app.components.DesignPicker.clean", "Clean light"), midnight: $t("app.components.DesignPicker.midnight", "Midnight"),
  still: $t("app.components.DesignPicker.still", "Still"), frontrow: $t("app.components.DesignPicker.frontrow", "Front Row"), monsoon: $t("app.components.DesignPicker.monsoon", "Monsoon Glass"), orbit: $t("app.components.DesignPicker.orbit", "Orbit"), sunday: $t("app.components.DesignPicker.sunday", "The Sunday Loop"), sticker: $t("app.components.DesignPicker.sticker", "Sticker Book"), raga: $t("app.components.DesignPicker.raga", "Night Raga"), intheloop: $t("app.components.DesignPicker.intheloop", "In the Loop"), yours: $t("app.components.DesignPicker.yours", "Yours Truly"), boardroom: $t("app.components.DesignPicker.boardroom", "Boardroom"), atrium: $t("app.components.DesignPicker.atrium", "Atrium") });
/** Settings → Appearance: shown only while the admin has a design on and lets people choose. */
export function DesignPicker() {
  const d = useConfig(s => s.cfg.theme?.designs); const have = DESIGN_NAMES.filter(n => d?.looks?.[n]); const [no, setNo] = React.useState(false);
  if (!d?.userChoice || !have.length) return null;   // the person may also go back to today's look
  const now = design() ?? 'current'; const names = NAMES();
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t("app.components.DesignPicker.design", "Design")}</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.components.DesignPicker.the_look_of_the_whole_app", "The look of the whole app. The app restarts once to apply it.")}</Text>
      <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{(['current', ...have] as const).map(n => { const l: any = n === 'current' ? null : d.looks[n]!.social; const k = l && isDark() ? { ...l, ...l.dark } : l; const on = n === now;
        return <Pressable key={n} onPress={() => { setNo(false); setDesign(n).catch(() => setNo(true)); }} accessibilityRole="radio" accessibilityState={{ checked: on }} aria-checked={on} accessibilityLabel={names[n]}
          style={{ flexGrow: 1, flexBasis: '46%', minHeight: 64, padding: vsp(12), borderRadius: 14, borderWidth: on ? 2.5 : 1, borderColor: on ? k?.primary ?? C.violet : k?.border ?? C.line, backgroundColor: k?.bg ?? C.bg, justifyContent: 'space-between' }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><Text style={{ flex: 1, color: k?.ink ?? C.ink, fontSize: vfs(15), fontWeight: '700' }}>{names[n]}</Text>{on ? <Icon name="check" size={16} color={k?.ink ?? C.ink} /> : null}</View>
          <View style={{ flexDirection: 'row', gap: 5, marginTop: 8 }}>{(k ? [k.primary, k.accent, k.surface] : [C.violet, C.pink, C.surface]).map((c: string, i: number) => <View key={i} style={{ width: i ? 14 : 30, height: 14, borderRadius: 7, backgroundColor: c, borderWidth: 1, borderColor: k?.border ?? C.line }} />)}</View></Pressable>; })}</View>
      {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{$t("app.components.DesignPicker.not_saved", "The design was not saved. Try again.")}</Text> : null}
    </Card>
  );
}
