// M23: the box for describing each picture. Optional; people who use a screen reader hear it.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Field } from './UI';
import { ALT_MAX, anyAlt, type Alts } from '../lib/imageAlt';
import type { TrayItem } from '../lib/media';
export const useAltOn = () => useConfig(s => (s.cfg.features as any).imageAlt === true);   // missing (older server) = off
export function AltTexts({ items, locked, alts, onChange }: { items: TrayItem[]; locked: boolean; alts: Alts; onChange: (a: Alts) => void }) {
  const on = useAltOn(); const [open, setOpen] = useState(false); const pics = items.map((it, i) => ({ it, n: i + 1 })).filter(x => x.it.file.kind === 'image');
  if (!on || !pics.length) return null;
  if (!open) return <Btn small kind="ghost" title={anyAlt(items, alts) ? $t("app.components.AltTexts.edit", "Edit picture descriptions") : $t("app.components.AltTexts.add", "Describe your pictures")} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />;
  return <View style={{ marginTop: S.sm }}>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.components.AltTexts.why", "Optional. People who use a screen reader hear this.")}</Text>
    {pics.map(({ it, n }) => <Field key={it.id} label={`${$t("app.components.AltTexts.picture", "Picture")} ${n}`} value={alts[it.file.uri] ?? ''} editable={!locked} maxLength={ALT_MAX} multiline onChangeText={v => onChange({ ...alts, [it.file.uri]: v })} />)}
  </View>;
}
