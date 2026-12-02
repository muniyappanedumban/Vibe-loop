import React from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Segmented } from './UI';
import { useConfig, t as $t } from '../lib/config';
import { DESIGN_NAMES, design, pickDesign, setDesign, type DesignName } from '../theme/designs';

const NAMES = (): Record<DesignName | 'current', string> => ({ current: $t("app.components.DesignPicker.current", "Today"), stage: $t("app.components.DesignPicker.stage", "Stage"), tiles: $t("app.components.DesignPicker.tiles", "Tiles"), aura: $t("app.components.DesignPicker.aura", "Aura"), saffron: $t("app.components.DesignPicker.saffron", "Saffron"), clean: $t("app.components.DesignPicker.clean", "Clean light"), midnight: $t("app.components.DesignPicker.midnight", "Midnight") });
/** Settings → Appearance: shown only while the admin has both designs on and lets people choose. */
export function DesignPicker() {
  const d = useConfig(s => s.cfg.theme?.designs); const have = DESIGN_NAMES.filter(n => d?.looks?.[n]);
  if (!d?.userChoice || !have.length) return null;   // the person may also go back to today's look
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t("app.components.DesignPicker.design", "Design")}</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.components.DesignPicker.the_look_of_the_whole_app", "The look of the whole app. The app restarts once to apply it.")}</Text>
      <Segmented options={(['current', ...have] as const).map(n => ({ key: n, label: NAMES()[n] }))} value={design() ?? 'current'} onChange={(v: string) => { setDesign(v as DesignName | 'current').catch(() => {}); }} />
    </Card>
  );
}
