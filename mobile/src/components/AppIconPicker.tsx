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
/** The festivals of the states: LoopVib's mark on each one's own scene (scripts/brand/make_logo.py). They come with the next app from the store. */
const FESTIVALS: typeof ICONS = [
  { name: 'Baisakhi', label: 'Baisakhi', img: require('../../assets/festival/baisakhi-small.png') },
  { name: 'Bathukamma', label: 'Bathukamma', img: require('../../assets/festival/bathukamma-small.png') },
  { name: 'Bihu', label: 'Bihu', img: require('../../assets/festival/bihu-small.png') },
  { name: 'ChapcharKut', label: 'Chapchar Kut', img: require('../../assets/festival/chapcharkut-small.png') },
  { name: 'Chhath', label: 'Chhath', img: require('../../assets/festival/chhath-small.png') },
  { name: 'DurgaPuja', label: 'Durga Puja', img: require('../../assets/festival/durgapuja-small.png') },
  { name: 'Easter', label: 'Easter', img: require('../../assets/festival/easter-small.png') },
  { name: 'GaneshChaturthi', label: 'Ganesh Chaturthi', img: require('../../assets/festival/ganeshchaturthi-small.png') },
  { name: 'Gangaur', label: 'Gangaur', img: require('../../assets/festival/gangaur-small.png') },
  { name: 'GudiPadwa', label: 'Gudi Padwa', img: require('../../assets/festival/gudipadwa-small.png') },
  { name: 'Gurpurab', label: 'Gurpurab', img: require('../../assets/festival/gurpurab-small.png') },
  { name: 'Harela', label: 'Harela', img: require('../../assets/festival/harela-small.png') },
  { name: 'Hornbill', label: 'Hornbill', img: require('../../assets/festival/hornbill-small.png') },
  { name: 'Karthigai', label: 'Karthigai', img: require('../../assets/festival/karthigai-small.png') },
  { name: 'Lohri', label: 'Lohri', img: require('../../assets/festival/lohri-small.png') },
  { name: 'Losar', label: 'Losar', img: require('../../assets/festival/losar-small.png') },
  { name: 'Lotus', label: 'Lotus', img: require('../../assets/festival/lotus-small.png') },
  { name: 'Navratri', label: 'Navratri', img: require('../../assets/festival/navratri-small.png') },
  { name: 'NewYear', label: 'New Year', img: require('../../assets/festival/newyear-small.png') },
  { name: 'Nuakhai', label: 'Nuakhai', img: require('../../assets/festival/nuakhai-small.png') },
  { name: 'PoilaBoishakh', label: 'Poila Boishakh', img: require('../../assets/festival/poilaboishakh-small.png') },
  { name: 'Puthandu', label: 'Puthandu', img: require('../../assets/festival/puthandu-small.png') },
  { name: 'Raja', label: 'Raja', img: require('../../assets/festival/raja-small.png') },
  { name: 'Rajyotsava', label: 'Rajyotsava', img: require('../../assets/festival/rajyotsava-small.png') },
  { name: 'Rakhi', label: 'Rakhi', img: require('../../assets/festival/rakhi-small.png') },
  { name: 'RathYatra', label: 'Rath Yatra', img: require('../../assets/festival/rathyatra-small.png') },
  { name: 'Sankranti', label: 'Sankranti', img: require('../../assets/festival/sankranti-small.png') },
  { name: 'Sarhul', label: 'Sarhul', img: require('../../assets/festival/sarhul-small.png') },
  { name: 'Teej', label: 'Teej', img: require('../../assets/festival/teej-small.png') },
  { name: 'Nationalday', label: 'National day', img: require('../../assets/festival/nationalday-small.png') },
  { name: 'Ugadi', label: 'Ugadi', img: require('../../assets/festival/ugadi-small.png') },
  { name: 'Vishu', label: 'Vishu', img: require('../../assets/festival/vishu-small.png') },
  { name: 'Wangala', label: 'Wangala', img: require('../../assets/festival/wangala-small.png') },
];

export function AppIconPicker() {
  const on = useFeature('appIcons');
  const looks = useFeature('festivalLooks'), fest = useFestival(); const day = fest ? [...ICONS, ...FESTIVALS].find(i => i.name && i.name === fest.icon) : undefined;
  const supported = !!mod?.supportsAlternateIcons;
  const [cur, setCur] = useState<string | null>(() => { try { return mod?.getAppIconName?.() ?? null; } catch { return null; } });
  const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const pick = async (n: string | null) => { setErr(null); try { await mod.setAlternateAppIcon(n); setCur(n); void keepIcon(); } catch (e: any) { setErr(FESTIVALS.some(i => i.name === n) ? $t("app.components.AppIconPicker.next_app", "This icon comes with the next app from the store.") : e?.message ?? 'Could not change the icon'); } };
  const today = async () => { if (!day || !fest) return; setErr(null); try { await borrowIcon(day.name!, fest.until ?? fest.endAt, mod); setCur(day.name!); } catch { setErr($t("app.components.AppIconPicker.next_app", "This icon comes with the next app from the store.")); return; } call('POST', '/me/festivals/used', { id: fest.id, what: 'icon' }).catch(() => {}); };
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
