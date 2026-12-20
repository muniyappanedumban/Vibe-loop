// Audit 5C: Settings → "Bottom tabs" (features.tabEditor, OFF). Reorder the Glow tabs and hide the optional ones; Home, Make and Me stay.
import { vfs } from '../theme/tokens';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { t as $t, useConfig, useStrings } from '../lib/config';
import { Card, Btn, Toggle } from './UI';
import { C, T, S } from '../theme/tokens';
import { LOCKED, arrange, move, toggleHidden, tabEditorOn } from '../lib/tabOrder';
import { useTabPrefs } from '../lib/tabPrefs';

export function TabEditor() {
  const on = useConfig(s => tabEditorOn(s.cfg.features as any)); const nav = useConfig(s => s.cfg.nav.social); const strings = useStrings();
  const p = useTabPrefs(); if (!on) return null;
  const names = nav.map(x => x.key); const all = arrange(names, { order: p.order, hidden: [] }, true); const label = (n: string) => strings[`nav.${n}`] ?? nav.find(x => x.key === n)?.label ?? n;
  const save = (x: { order: string[]; hidden: string[] }) => p.set(x);
  return <Card style={{ marginBottom: 12 }}>
    <Text style={T.h3}>{$t("app.components.TabEditor.bottom_tabs", "Bottom tabs")}</Text>
    <Text style={[T.small, { marginTop: 2, marginBottom: 8 }]}>{$t("app.components.TabEditor.hint", "Change the order or hide the ones you don't use. Hub, Make and Me always stay.")}</Text>
    {all.map((n, i) => <View key={n} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 48, borderTopWidth: i ? 1 : 0, borderTopColor: C.line }}>
      <Text style={[T.body, { flex: 1, color: p.hidden.includes(n) && !LOCKED.has(n) ? C.inkSoft : C.ink }]}>{label(n)}</Text>
      <Pressable accessibilityRole="button" accessibilityLabel={`${$t("app.components.TabEditor.move_left", "Move earlier")}: ${label(n)}`} disabled={i === 0} onPress={() => save(move(names, p, n, -1))} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', opacity: i === 0 ? 0.3 : 1 }}><Text style={{ fontSize: vfs(18), color: C.ink }}>↑</Text></Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel={`${$t("app.components.TabEditor.move_right", "Move later")}: ${label(n)}`} disabled={i === all.length - 1} onPress={() => save(move(names, p, n, 1))} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', opacity: i === all.length - 1 ? 0.3 : 1 }}><Text style={{ fontSize: vfs(18), color: C.ink }}>↓</Text></Pressable>
      {LOCKED.has(n) ? <Text style={[T.small, { minWidth: 52, textAlign: 'center' }]}>{$t("app.components.TabEditor.always", "Always")}</Text> : <Toggle value={!p.hidden.includes(n)} onChange={() => save(toggleHidden(p, n))} label={`${$t("app.components.TabEditor.show", "Show")} ${label(n)}`} />}
    </View>)}
    <Btn small kind="ghost" title={$t("app.components.TabEditor.reset", "Back to the usual order")} onPress={p.reset} style={{ marginTop: S.sm }} />
  </Card>;
}
