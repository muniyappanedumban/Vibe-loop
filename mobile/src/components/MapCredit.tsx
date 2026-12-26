// People see VibeMap only (owner, 15 Dec 2026). The free map data still needs its credit by its licence (ODbL): one tap on the "i", and only where
// something from that data is really on the page. Never put the credit on an empty page.
import { vfs } from '../theme/tokens';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { linkKey } from '../lib/linkKey';
import { MAP_LICENCE } from '../lib/cityMap';
import { openLinkSafely } from '../lib/linkSafety';

const licence = () => openLinkSafely(MAP_LICENCE);

export function MapCredit({ show }: { show: boolean }) {
  const [open, setOpen] = useState(false); if (!show) return null;
  return <View style={{ marginTop: S.lg }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.small, { fontWeight: '700' }]}>{$t("app.components.MapCredit.vibemap", "VibeMap")}</Text>
      <Pressable onPress={() => setOpen(x => !x)} hitSlop={12} accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityLabel={$t("app.components.MapCredit.about", "About the map data")}
        style={{ width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: C.line, backgroundColor: C.surface }}><Text style={{ fontSize: vfs(12), fontWeight: '700', color: C.ink }}>i</Text></Pressable></View>
    {open ? <Text onPress={licence} {...linkKey(licence)} accessibilityRole="link" style={[T.small, { marginTop: 4, color: C.inkSoft }]}>{$t("app.components.MapCredit.open", "Map data credits and licence")}</Text> : null}
  </View>;
}
