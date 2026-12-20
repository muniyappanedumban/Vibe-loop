// CAT10K M054.A05 contextual tips: a one-time hint next to the thing it explains. "Got it" hides it for good (this phone).
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { Icon } from './Icon';
import { useSkyline } from '../theme/skylineHooks';

export function Tip({ id, text, app = 'glow', dark }: { id: string; text: string; app?: 'glow' | 'hush'; dark?: boolean }) {
  const sky = useSkyline(app); const k = sky?.c;   // Skyline ON: the module's own surface + ink (the fixed light lilac stayed light in dark and glass)
  const key = `vl.tip.${id}`; const [show, setShow] = useState(false);
  useEffect(() => { if (catalogOn(itemId(54, 5, 1), app)) AsyncStorage.getItem(key).then(v => setShow(!v)).catch(() => {}); }, [key]);
  if (!show) return null;
  return (
    <View accessibilityRole="text" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(10), borderRadius: 12, marginBottom: 8, backgroundColor: k ? k.surface2 : dark ? '#173B66' : '#EFE9FF' }}>
      <Icon name="bulb" size={18} color={k ? k.accent : dark ? '#fff' : '#6C3BFF'} /><Text style={{ flex: 1, color: k ? k.ink : dark ? '#fff' : '#2A1F5C', fontSize: vfs(13) }}>{text}</Text>
      <Pressable onPress={() => { setShow(false); AsyncStorage.setItem(key, '1').catch(() => {}); }} accessibilityRole="button" hitSlop={8}><Text style={{ fontWeight: '700', color: k ? k.accent : dark ? '#fff' : '#6C3BFF' }}>Got it</Text></Pressable>
    </View>
  );
}
