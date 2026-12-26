// CAT10K M054.A05 contextual tips: a one-time hint next to the thing it explains. "Got it" hides it for good (this phone).
import { inkOn } from '../lib/contrast';
import { C, vfs, vsp } from '../theme/tokens';
import { readOn } from '../lib/contrast';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { catalogOn, itemId } from '../lib/catalog10k';
import { Icon } from './Icon';
import { useSkyline } from '../theme/skylineHooks';
import { useFirstTime } from '../lib/firstTime';
import { t as $t, useSwitch } from '../lib/config';

export function Tip({ id, text, app = 'glow', dark }: { id: string; text: string; app?: 'glow' | 'hush'; dark?: boolean }) {
  const sky = useSkyline(app); const k = sky?.c;   // Skyline ON: the module's own surface + ink (the fixed light lilac stayed light in dark and glass)
  const key = `vl.tip.${id}`; const [show, setShow] = useState(false);
  useEffect(() => { if (catalogOn(itemId(54, 5, 1), app)) AsyncStorage.getItem(key).then(v => setShow(!v)).catch(() => {}); }, [key]);
  if (!show) return null;
  return (
    <View accessibilityRole="text" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(10), borderRadius: 12, marginBottom: 8, backgroundColor: k ? k.surface2 : dark ? '#173B66' : '#EFE9FF' }}>
      <Icon name="bulb" size={18} color={k ? k.accent : dark ? '#fff' : '#6C3BFF'} /><Text style={{ flex: 1, color: k ? k.ink : dark ? '#fff' : '#2A1F5C', fontSize: vfs(13) }}>{text}</Text>
      <Pressable onPress={() => { setShow(false); AsyncStorage.setItem(key, '1').catch(() => {}); }} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={{ fontWeight: '700', color: k ? readOn(k.accent, k.surface2) : dark ? '#fff' : '#6C3BFF' }}>{$t("app.components.Tip.got_it", "Got it")}</Text></Pressable>
    </View>
  );
}

/** UX lane 1: the small NEW pill (also for the What's new row while something there is unseen). */
export function NewPill({ style }: { style?: any }) {
  return <View accessible accessibilityLabel={$t('app.components.Tip.new_label', 'New')} style={[{ backgroundColor: C.pink, borderRadius: 8, paddingHorizontal: 6, paddingVertical: 1, alignSelf: 'center' }, style]}>
    <Text style={{ color: inkOn(C.pink), fontSize: vfs(10), fontWeight: '800', letterSpacing: 0.4 }}>{$t('app.components.Tip.new', 'NEW')}</Text></View>;
}
/** UX lane 1 (newMark, OFF): a NEW mark beside a new part, shown the first time the person sees it on this phone, then never again. */
export function NewMark({ id, show = true, style }: { id: string; show?: boolean; style?: any }) {
  const on = useSwitch('newMark'); const first = useFirstTime(`new.${id}`, on && show);
  return first ? <NewPill style={style} /> : null;
}
