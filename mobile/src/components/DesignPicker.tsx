import React from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Segmented } from './UI';
import { useConfig, t as $t } from '../lib/config';
import { DESIGN_NAMES, design, pickDesign, setDesign, type DesignName } from '../theme/designs';

const NAMES = (): Record<DesignName, string> => ({ stage: $t("app.components.DesignPicker.stage", "Stage"), aura: $t("app.components.DesignPicker.aura", "Aura") });
/** Settings → Appearance: shown only while the admin has both designs on and lets people choose. */
export function DesignPicker() {
  const d = useConfig(s => s.cfg.theme?.designs); const have = DESIGN_NAMES.filter(n => d?.looks?.[n]);
  if (!d?.userChoice || have.length < 2) return null;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t("app.components.DesignPicker.design", "Design")}</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{$t("app.components.DesignPicker.the_look_of_the_whole_app", "The look of the whole app. The app restarts once to apply it.")}</Text>
      <Segmented options={have.map(n => ({ key: n, label: NAMES()[n] }))} value={design() ?? pickDesign(d, null)!} onChange={(v: string) => { setDesign(v as DesignName).catch(() => {}); }} />
    </Card>
  );
}
