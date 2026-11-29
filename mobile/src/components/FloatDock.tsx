// Floating bottom tab bar shared by Glow and Hush: a white rounded bar that floats above the content, labels under
// every icon, and the active tab lifted into a white circle that breaks out of the bar's top edge.
import React from 'react';
import { Fx, useMotion } from '../lib/motion';
import { View, Text, Pressable, StyleSheet, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export type DockItem = { key: string; label: string; focused: boolean; onPress: () => void; icon: (color: string, size: number) => React.ReactNode; badge?: number };
export function FloatDock({ items, primary, ink, muted, canvas, surface = '#FFFFFF', badgeColor = '#E5484D' }:
  { items: DockItem[]; primary: string; ink: string; muted: string; canvas: string; surface?: string; badgeColor?: string }) {
  const ins = useSafeAreaInsets(); const { width } = useWindowDimensions(); const small = width < 360;
  const lift = small ? 54 : 62; const mo = useMotion('both.bottom_tabs');
  return (
    <View pointerEvents="box-none" style={[st.wrap, { bottom: Math.max(ins.bottom, 10) }]}>
      <View style={[st.bar, { backgroundColor: surface }]} accessibilityRole="tablist" role="tablist">
        {items.map(it => (
          <Pressable key={it.key} onPress={it.onPress} accessibilityRole="tab" accessibilityState={{ selected: it.focused }} aria-selected={it.focused} accessibilityLabel={it.badge ? `${it.badge > 99 ? '99+' : it.badge} ${it.label}, new` : it.label} style={st.item}>
            {it.focused ? (
              <Fx on={mo} kind="pop" style={[st.lift, { width: lift, height: lift, borderRadius: lift / 2, top: -lift / 2 - 6, backgroundColor: surface, borderColor: canvas }]}>
                {it.icon(primary, small ? 22 : 24)}
              </Fx>
            ) : <View style={st.iconBox}>{it.icon(muted, small ? 21 : 23)}</View>}
            {it.badge ? <View style={[st.badge, { backgroundColor: badgeColor, top: it.focused ? -lift / 2 - 4 : 0 }]}><Text style={st.badgeT}>{it.badge > 99 ? '99+' : it.badge}</Text></View> : null}
            <Text numberOfLines={1} style={[st.lbl, { color: it.focused ? primary : muted, fontWeight: it.focused ? '700' : '500', marginTop: it.focused ? lift / 2 - 10 : 4, fontSize: small ? 11 : 12 }]}>{it.badge ? ' ' : ''}{it.label}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}
const st = StyleSheet.create({
  wrap: { position: 'absolute', left: 12, right: 12 },
  bar: { flexDirection: 'row', alignItems: 'flex-end', borderRadius: 30, paddingTop: 12, paddingBottom: 12, paddingHorizontal: 6,
    shadowColor: '#0E1838', shadowOpacity: 0.12, shadowRadius: 22, shadowOffset: { width: 0, height: 8 }, elevation: 14 },
  item: { flex: 1, alignItems: 'center', justifyContent: 'flex-end', minHeight: 50 },
  iconBox: { height: 28, alignItems: 'center', justifyContent: 'center' },
  lift: { position: 'absolute', alignItems: 'center', justifyContent: 'center', borderWidth: 6,
    shadowColor: '#0E1838', shadowOpacity: 0.14, shadowRadius: 12, shadowOffset: { width: 0, height: 6 }, elevation: 10 },
  lbl: { letterSpacing: 0.1 },
  badge: { position: 'absolute', right: '22%', minWidth: 18, height: 18, borderRadius: 9, paddingHorizontal: 4, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: '#fff' },
  badgeT: { color: '#fff', fontSize: 10, fontWeight: '700' },
});
