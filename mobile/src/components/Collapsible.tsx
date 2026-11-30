// One shared collapsible section for long screens (Glow look; pass dark for Hush). Grown from Blueprint's ExpandB.
// Header: title, optional count/summary and a chevron; 44 pt target; role button with expanded state. Height change is
// animated with LayoutAnimation unless Reduce Motion is on. Renders nothing when it has no children (empty group).
import React from 'react';
import { View, Text, Pressable, LayoutAnimation, Platform, UIManager } from 'react-native';
import { useSession } from '../lib/api';
import { isOpen } from '../lib/sectionsOpen';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { useReduceMotion } from '../lib/motion';
import { Icon } from './Icon';
import { C, T } from '../theme/tokens';
if (Platform.OS === 'android') UIManager.setLayoutAnimationEnabledExperimental?.(true);
type P = { screen: string; id: string; index: number; title: string; summary?: string | number; dark?: boolean; children?: React.ReactNode };
export function CollapsibleSection({ screen, id, index, title, summary, dark, children }: P) {
  const account = useSession(s => s.activeId); const m = useSectionsOpen(s => s.m); const set = useSectionsOpen(s => s.set);
  const rm = useReduceMotion();
  const kids = React.Children.toArray(children).filter(Boolean);
  if (!kids.length) return null;
  const open = isOpen(m, account, screen, id, index);
  const toggle = () => { if (!rm) LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut); set(screen, id, !open); };
  const ink = dark ? '#fff' : C.ink; const soft = dark ? 'rgba(255,255,255,.6)' : C.inkSoft;
  return (
    <View style={{ marginBottom: 10 }}>
      <Pressable onPress={toggle} accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityLabel={`${title}${summary != null ? `, ${summary}` : ''}`}
        style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', paddingVertical: 8, gap: 8 }}>
        <Text style={[T.h3, { flex: 1, color: ink }]} numberOfLines={1}>{title}</Text>
        {summary != null ? <Text style={[T.small, { color: soft }]}>{summary}</Text> : null}
        <View style={{ transform: [{ rotate: open ? '90deg' : '0deg' }] }}><Icon name="chevron" size={18} color={soft} /></View>
      </Pressable>
      {open ? <View>{kids}</View> : null}
    </View>
  );
}
