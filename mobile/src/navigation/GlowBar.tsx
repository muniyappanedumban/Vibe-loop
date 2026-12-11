// appLayoutV2: the Glow bottom bar (Home / Videos / Create / Messages / Library). Drawn only while features.appLayoutV2 is ON.
// Colours and type come from the theme tokens; each tab opens an existing screen (see glowTabs.ts).
import React from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { GLOW_TABS, glowTabFor } from './glowTabs';
import { pressTab } from './tabPress';

export function GlowBar({ state, navigation }: { state: any; navigation: any }) {
  const current = glowTabFor(state?.routes?.[state?.index]?.name);
  return (
    <View style={st.bar} accessibilityRole="tablist">
      {GLOW_TABS.map(t => {
        const on = t.key === current.key;
        return (
          <Pressable key={t.key} accessibilityRole="tab" accessibilityLabel={t.label} accessibilityState={{ selected: on }}
            onPress={() => pressTab(state, navigation, t.route, () => navigation.navigate(t.route))} style={st.item}>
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
