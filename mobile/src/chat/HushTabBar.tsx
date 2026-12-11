// appLayoutV2 (owner order, 8 Dec): the Hush bottom bar with five tabs, Chats / Updates / Calls / Communities / You.
// Shown only while features.appLayoutV2 is ON (default OFF); with it OFF the existing ChatTabBar is drawn, as before.
// Each tab opens an existing screen (see hushTabs.ts). Colours and type come from the theme tokens.
import React from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { HUSH_TABS, tabFor } from './hushTabs';
import { pressTab } from '../navigation/tabPress';

// The tabs that are screens of the Hush tab navigator. The others are app screens: navigate to them from the root.
const TAB_SCREENS = new Set(['Chats', 'Towns', 'ChatMe']);

export function HushTabBar({ state, navigation }: { state: any; navigation: any }) {
  const current = tabFor(state?.routes?.[state?.index]?.name);
  return (
    <View style={st.bar} accessibilityRole="tablist">
      {HUSH_TABS.map(t => {
        const on = t.key === current.key;
        return (
          <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }}
            onPress={() => pressTab(state, navigation, t.route, () => (TAB_SCREENS.has(t.route) ? navigation : (navigation.getParent?.() ?? navigation)).navigate(t.route))}
            style={st.item}>
            <Text style={[st.label, { color: on ? C.violet : C.inkSoft, fontWeight: on ? '800' : '600' }]}>{t.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const st = StyleSheet.create({
  bar: { flexDirection: 'row', backgroundColor: C.surface, borderTopWidth: 1, borderTopColor: C.line, paddingVertical: S.sm, paddingBottom: S.md },
  item: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: 44 },
  label: { ...T.small },
});
