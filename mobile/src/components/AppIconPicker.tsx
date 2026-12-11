// Alternate app icons (EM-04-040): Classic, Night, Sunrise, six festivals (F/77) and Monsoon (the Monsoon design's teal, 7 Dec) — all the original VibeLoop mark. Needs a native build with
// expo-alternate-app-icons (app.json plugin); in Expo Go, on web or on older builds the row explains instead of failing.
// Server switch: features.appIcons (off by default).
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Image, Pressable } from 'react-native';
import { C, T } from '../theme/tokens';
import { useFeature } from '../lib/config';

let mod: any = null;
try { mod = require('expo-alternate-app-icons'); } catch { mod = null; }
const ICONS: { name: string | null; label: string; img: any }[] = [
  { name: null, label: 'Classic', img: require('../../assets/icon.png') },
  { name: 'Night', label: 'Night', img: require('../../assets/icon-night.png') },
  { name: 'Sunrise', label: 'Sunrise', img: require('../../assets/icon-sunrise.png') },
  { name: 'Pongal', label: 'Pongal', img: require('../../assets/icon-pongal.png') },
  { name: 'Holi', label: 'Holi', img: require('../../assets/icon-holi.png') },
  { name: 'Eid', label: 'Eid', img: require('../../assets/icon-eid.png') },
  { name: 'Onam', label: 'Onam', img: require('../../assets/icon-onam.png') },
  { name: 'Diwali', label: 'Diwali', img: require('../../assets/icon-diwali.png') },
  { name: 'Christmas', label: 'Christmas', img: require('../../assets/icon-christmas.png') },
  { name: 'Monsoon', label: 'Monsoon', img: require('../../assets/icon-monsoon.png') },
];

export function AppIconPicker() {
  const on = useFeature('appIcons');
  const supported = !!mod?.supportsAlternateIcons;
  const [cur, setCur] = useState<string | null>(() => { try { return mod?.getAppIconName?.() ?? null; } catch { return null; } });
  const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const pick = async (n: string | null) => { setErr(null); try { await mod.setAlternateAppIcon(n); setCur(n); } catch (e: any) { setErr(e?.message ?? 'Could not change the icon'); } };
  return (
    <View style={{ marginVertical: 8 }}>
      <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.components.AppIconPicker.app_icon", "App icon")}</Text>
      {!supported ? <Text style={T.small}>{$t("app.components.AppIconPicker.changing_the_icon_needs_the_latest_app_f", "Changing the icon needs the latest app from the store.")}</Text> :
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 14 }}>{ICONS.map(i => <Pressable key={i.label} onPress={() => pick(i.name)} accessibilityRole="radio" accessibilityState={{ selected: cur === i.name }} accessibilityLabel={`${i.label} icon`} style={{ alignItems: 'center' }}>
          <Image source={i.img} style={{ width: 56, height: 56, borderRadius: 14, borderWidth: cur === i.name ? 3 : 0, borderColor: C.violet }} />
          <Text style={T.small}>{i.label}</Text></Pressable>)}</View>}
      {err ? <Text style={T.small}>{err}</Text> : null}
    </View>
  );
}
