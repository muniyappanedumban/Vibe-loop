// Alternate app icons (EM-04-040): Classic, Night, Sunrise, six festivals (F/77) and Monsoon (the Monsoon design's teal, 7 Dec) — all the original LoopVib mark. Needs a native build with
// expo-alternate-app-icons (app.json plugin); in Expo Go, on web or on older builds the row explains instead of failing.
// Server switch: features.appIcons (off by default).
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Image, Pressable } from 'react-native';
import { C, T } from '../theme/tokens';
import { useFeature } from '../lib/config';
import { call } from '../lib/api';
import { borrowIcon, keepIcon } from '../lib/festivalIcon';
import { useFestival } from './FestivalDay';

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
/** The festivals of the states, in their colours (scripts/brand/make_logo.py). They come with the next app from the store. */
const FESTIVALS: typeof ICONS = [
  { name: 'Baisakhi', label: 'Baisakhi', img: require('../../assets/icon-baisakhi.png') },
  { name: 'Bathukamma', label: 'Bathukamma', img: require('../../assets/icon-bathukamma.png') },
  { name: 'Bihu', label: 'Bihu', img: require('../../assets/icon-bihu.png') },
  { name: 'ChapcharKut', label: 'Chapchar Kut', img: require('../../assets/icon-chapcharkut.png') },
  { name: 'Chhath', label: 'Chhath', img: require('../../assets/icon-chhath.png') },
  { name: 'DurgaPuja', label: 'Durga Puja', img: require('../../assets/icon-durgapuja.png') },
  { name: 'Easter', label: 'Easter', img: require('../../assets/icon-easter.png') },
  { name: 'GaneshChaturthi', label: 'Ganesh Chaturthi', img: require('../../assets/icon-ganeshchaturthi.png') },
  { name: 'Gangaur', label: 'Gangaur', img: require('../../assets/icon-gangaur.png') },
  { name: 'GudiPadwa', label: 'Gudi Padwa', img: require('../../assets/icon-gudipadwa.png') },
  { name: 'Gurpurab', label: 'Gurpurab', img: require('../../assets/icon-gurpurab.png') },
  { name: 'Harela', label: 'Harela', img: require('../../assets/icon-harela.png') },
  { name: 'Hornbill', label: 'Hornbill', img: require('../../assets/icon-hornbill.png') },
  { name: 'Karthigai', label: 'Karthigai', img: require('../../assets/icon-karthigai.png') },
  { name: 'Lohri', label: 'Lohri', img: require('../../assets/icon-lohri.png') },
  { name: 'Losar', label: 'Losar', img: require('../../assets/icon-losar.png') },
  { name: 'Lotus', label: 'Lotus', img: require('../../assets/icon-lotus.png') },
  { name: 'Navratri', label: 'Navratri', img: require('../../assets/icon-navratri.png') },
  { name: 'NewYear', label: 'New Year', img: require('../../assets/icon-newyear.png') },
  { name: 'Nuakhai', label: 'Nuakhai', img: require('../../assets/icon-nuakhai.png') },
  { name: 'PoilaBoishakh', label: 'Poila Boishakh', img: require('../../assets/icon-poilaboishakh.png') },
  { name: 'Puthandu', label: 'Puthandu', img: require('../../assets/icon-puthandu.png') },
  { name: 'Raja', label: 'Raja', img: require('../../assets/icon-raja.png') },
  { name: 'Rajyotsava', label: 'Rajyotsava', img: require('../../assets/icon-rajyotsava.png') },
  { name: 'Rakhi', label: 'Rakhi', img: require('../../assets/icon-rakhi.png') },
  { name: 'RathYatra', label: 'Rath Yatra', img: require('../../assets/icon-rathyatra.png') },
  { name: 'Sankranti', label: 'Sankranti', img: require('../../assets/icon-sankranti.png') },
  { name: 'Sarhul', label: 'Sarhul', img: require('../../assets/icon-sarhul.png') },
  { name: 'Teej', label: 'Teej', img: require('../../assets/icon-teej.png') },
  { name: 'Tricolour', label: 'Tricolour', img: require('../../assets/icon-tricolour.png') },
  { name: 'Ugadi', label: 'Ugadi', img: require('../../assets/icon-ugadi.png') },
  { name: 'Vishu', label: 'Vishu', img: require('../../assets/icon-vishu.png') },
  { name: 'Wangala', label: 'Wangala', img: require('../../assets/icon-wangala.png') },
];

export function AppIconPicker() {
  const on = useFeature('appIcons');
  const looks = useFeature('festivalLooks'), fest = useFestival(); const day = fest ? [...ICONS, ...FESTIVALS].find(i => i.name && i.name === fest.icon) : undefined;
  const supported = !!mod?.supportsAlternateIcons;
  const [cur, setCur] = useState<string | null>(() => { try { return mod?.getAppIconName?.() ?? null; } catch { return null; } });
  const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const pick = async (n: string | null) => { setErr(null); try { await mod.setAlternateAppIcon(n); setCur(n); void keepIcon(); } catch (e: any) { setErr(FESTIVALS.some(i => i.name === n) ? $t("app.components.AppIconPicker.next_app", "This icon comes with the next app from the store.") : e?.message ?? 'Could not change the icon'); } };
  const today = async () => { if (!day || !fest) return; const was = cur; await pick(day.name); try { if (mod.getAppIconName?.() !== day.name) return; } catch { return; } await borrowIcon({ icon: day.name!, was: was === day.name ? null : was, until: fest.endAt }); call('POST', '/me/festivals/used', { id: fest.id, what: 'icon' }).catch(() => {}); };
  return (
    <View style={{ marginVertical: 8 }}>
      <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.components.AppIconPicker.app_icon", "App icon")}</Text>
      {!supported ? <Text style={T.small}>{$t("app.components.AppIconPicker.changing_the_icon_needs_the_latest_app_f", "Changing the icon needs the latest app from the store.")}</Text> :
        <>{day && cur !== day.name ? <Pressable onPress={() => void today()} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44, marginBottom: 10 }}><Image source={day.img} style={{ width: 44, height: 44, borderRadius: 12 }} />
          <Text style={[T.small, { flex: 1 }]}>{$t("app.components.AppIconPicker.today", "Today's festival icon. Your own icon comes back afterwards.")}</Text></Pressable> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 14 }}>{[...ICONS, ...(looks ? FESTIVALS : [])].map(i => <Pressable key={i.label} onPress={() => pick(i.name)} accessibilityRole="radio" accessibilityState={{ selected: cur === i.name }} accessibilityLabel={`${i.label} icon`} style={{ alignItems: 'center' }}>
          <Image source={i.img} style={{ width: 56, height: 56, borderRadius: 14, borderWidth: cur === i.name ? 3 : 0, borderColor: C.violet }} />
          <Text style={T.small}>{i.label}</Text></Pressable>)}</View></>}
      {err ? <Text style={T.small}>{err}</Text> : null}
    </View>
  );
}
