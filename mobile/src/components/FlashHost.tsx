import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { t as $t } from '../lib/config';
import { useFlash } from '../lib/flash';
import { inkOn as readable } from '../lib/contrast';
import { C, S } from '../theme/tokens';

/** vlq #377: the feed's result toast (archive/delete/boost/advertise), with Undo when the action allows it. */
export function FlashHost() {
  const f = useFlash(st => st.cur); const ins = useSafeAreaInsets();
  if (!f) return null;
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 16, right: 16, bottom: ins.bottom + 96 }}>
    <View accessibilityLiveRegion="polite" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: S.md, borderRadius: 14, backgroundColor: f.kind === 'err' ? C.danger : C.ink }}>
      <Text style={{ color: readable(f.kind === 'err' ? C.danger : C.ink), fontWeight: '700', flex: 1 }}>{f.text}</Text>
      {f.undo ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => { const u = f.undo!; useFlash.setState({ cur: null }); u(); }} accessibilityRole="button"><Text style={{ color: readable(f.kind === 'err' ? C.danger : C.ink), textDecorationLine: 'underline', fontWeight: '800' }}>{(f.label ?? $t("app.screens.Social.undo", "Undo"))}</Text></Pressable> : null}
    </View></View>;
}
