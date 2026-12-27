// Location picker (v7 Google Maps): search places, "use my area" (approximate), map preview, remove.
// Privacy (v6 §12): nothing is read until the user taps; your own position is rounded to ~1 km (2 decimals) and only the
// area name is shown; a searched public place (a park, a café) keeps its real coordinates. The Maps key never leaves the
// server — search/preview go through /places/*. Without a key the server falls back to places already used on LoopVib
// and previews 404, so MapPreview shows a plain location card instead of a map.
import { useNavigation } from '@react-navigation/native';
import { linkInk } from '../lib/linkInk';
import { useVibeMapEverywhere } from './OnMap';
import { t as $t } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import { MoModal } from '../lib/motion';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, Modal, Image, ActivityIndicator, ScrollView, Linking } from 'react-native';
import * as Location from 'expo-location';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Field, Tag } from './UI';
import { Icon } from './Icon';
import { KeepPlace, MyPlaceChips, PinMove, usePlaceTools } from './PlaceTools';
import { call, online, useSession, ApiError } from '../lib/api';
import { areaName } from '../lib/smallRules';

export type PickedPlace = { place: string; lat: number | null; lng: number | null; approximate: boolean };
type Hit = { name: string; address: string; lat: number | null; lng: number | null; placeId: string | null; source: 'google' | 'vibeloop' };

const coarse = (v: number) => Math.round(v * 100) / 100;
const previews = new Map<string, string | null>();   // "lat,lng,zoom" → data URI (null = no map available)

/** Map image for a place, fetched through the server (auth header + key stay off the device). Falls back to a card. */
export function MapPreview({ lat, lng, name, h = 150, zoom = 14 }: { lat: number | null; lng: number | null; name: string; h?: number; zoom?: number }) {
  const k = lat == null || lng == null ? '' : `${coarse(lat)},${coarse(lng)},${zoom}`;
  const [uri, setUri] = useState<string | null | undefined>(k ? previews.get(k) : null);
  useEffect(() => {
    if (!k || previews.has(k) || !online()) { setUri(k ? previews.get(k) ?? null : null); return; }
    let live = true; const { apiUrl, token } = useSession.getState();
    fetch(`${apiUrl}/places/preview?lat=${coarse(lat!)}&lng=${coarse(lng!)}&zoom=${zoom}`, { headers: token ? { authorization: `Bearer ${token}` } : {} })
      .then(async r => { if (!r.ok) return null; const b = await r.blob(); return await new Promise<string>((ok, no) => { const f = new FileReader(); f.onload = () => ok(String(f.result)); f.onerror = no; f.readAsDataURL(b); }); })
      .catch(() => null).then(d => { previews.set(k, d); if (live) setUri(d); });
    return () => { live = false; };
  }, [k]);
  const inApp = useVibeMapEverywhere('glow'), nav = useNavigation<any>();
  const open = () => lat != null && lng != null && (inApp ? nav.navigate('CityMap', { side: 'glow', lat, lng, zoom: 16 }) : Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${lat},${lng}`));
  return (
    <Pressable onPress={open} accessibilityRole="link" accessibilityLabel={`${name} — open in maps`} style={{ borderRadius: R.lg, overflow: 'hidden', backgroundColor: C.violetSoft }}>
      {uri ? <Image source={{ uri }} style={{ width: '100%', height: h }} resizeMode="cover" accessibilityIgnoresInvertColors />
        : uri === undefined ? <View style={{ height: h, alignItems: 'center', justifyContent: 'center' }}><ActivityIndicator color={C.violet} /></View>
        : <View style={{ height: Math.min(h, 84), flexDirection: 'row', alignItems: 'center', paddingHorizontal: S.lg, gap: S.md }}>
            <View style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' }}><Icon name="pin" size={20} color={C.violet} /></View>
            <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{name}</Text><Text style={T.small}>{lat != null ? inApp ? $t("app.components.OnMap.see", "See on VibeMap") : 'Tap to open in your maps app' : 'Location name only'}</Text></View>
          </View>}
    </Pressable>
  );
}

/** exact: the page needs the very spot (a ride, an address, a place sent in a chat): my own places and the movable pin are offered. A post never gets it. */
export function LocationPicker({ visible, onClose, onPick, current, exact }: { exact?: boolean; visible: boolean; onClose: () => void; onPick: (p: PickedPlace | null) => void; current?: PickedPlace | null }) {
  const [q, setQ] = useState(''); const [hits, setHits] = useState<Hit[]>([]); const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(''); const [area, setArea] = useState<{ lat: number; lng: number } | null>(null);
  const [sel, setSel] = useState<PickedPlace | null>(current ?? null); const [off, setOff] = useState(false); const [unnamed, setUnnamed] = useState(false);   // "use my area" found the spot but no name: the typed name belongs to that spot
  const seq = useRef(0); const tools = usePlaceTools(visible && exact === true);
  useEffect(() => { if (visible) { setSel(current ?? null); setNote(''); setUnnamed(false); } }, [visible]);

  useEffect(() => {   // debounced search (server: our own places first; Google only when the admin switched it on, and then a name without a position)
    const term = q.trim(); if (term.length < 2 || !online()) { setHits([]); return; }
    const my = ++seq.current;
    const t = setTimeout(() => {
      setBusy(true);
      call<{ items: Hit[]; provider: string; degraded?: boolean }>('GET', `/places/search?names=1&q=${encodeURIComponent(term)}${area ? `&lat=${area.lat}&lng=${area.lng}` : ''}`)
        .then(d => { if (my !== seq.current) return; setHits(d.items); setNote(d.degraded ? 'Map search is unavailable right now — showing places used on LoopVib.' : d.provider === 'vibeloop' && !d.items.length ? 'No match yet — you can still use the typed name.' : ''); })
        .catch((e: ApiError) => { if (my !== seq.current) return; if (e.status === 403) setOff(true); setHits([]); setNote(e.status === 403 ? '' : e.message); })
        .finally(() => my === seq.current && setBusy(false));
    }, 350);
    return () => clearTimeout(t);
  }, [q, area]);

  const useMyArea = async () => {   // asks for the OS permission only now, on tap
    setBusy(true); setNote(''); setUnnamed(false);
    try {
      const p = await askPlace(Location);
      if (!p.granted) { setNote('Location permission is off. Search for a place instead — nothing else needs it.'); return; }
      const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      const c = { lat: coarse(pos.coords.latitude), lng: coarse(pos.coords.longitude) }; setArea(c);
      let name = '';
      if (online()) { try { name = areaName((await call<{ name: string }>('GET', `/places/reverse?lat=${c.lat}&lng=${c.lng}`)).name); } catch (e: any) { if (e?.status === 403) { setOff(true); return; } } }
      if (!name) { try { const g = (await Location.reverseGeocodeAsync({ latitude: c.lat, longitude: c.lng }))[0]; name = areaName([g?.district || g?.name, g?.city || g?.subregion].filter(Boolean).join(', ')); } catch { /* no name: ask for it */ } }
      if (!name) { setUnnamed(true); setNote("We couldn't find your area's name. Type it above."); return; }   // never numbers: the server refuses them as a place
      setSel({ place: name, lat: c.lat, lng: c.lng, approximate: true });
    } catch { setNote("Couldn't get your location. Search for a place instead."); }
    finally { setBusy(false); }
  };

  const typed = q.trim();
  return (
    <MoModal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <View style={{ flex: 1, backgroundColor: 'rgba(14,24,56,0.35)', justifyContent: 'flex-end' }}>
        <View style={{ backgroundColor: C.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28, maxHeight: '92%', paddingBottom: S.md }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', padding: S.lg, paddingBottom: S.sm }}>
            <Text style={[T.h2, { flex: 1 }]}>{$t("app.components.LocationPicker.add_location", "Add location")}</Text>
            <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.components.LocationPicker.close", "Close")} hitSlop={12}><Text style={[T.h3, { color: C.violet }]}>{$t("app.components.LocationPicker.close", "Close")}</Text></Pressable>
          </View>
          <ScrollView contentContainerStyle={{ paddingHorizontal: S.lg, gap: S.md }} keyboardShouldPersistTaps="handled">
            {off ? <Text style={T.small}>{$t("app.components.LocationPicker.location_features_are_switched_off_right", "Location features are switched off right now. You can still type a place name.")}</Text> : null}
            <Field placeholder={$t("app.components.LocationPicker.search_a_place_caf_park_area", "Search a place — café, park, area…")} value={q} onChangeText={setQ} autoCorrect={false} accessibilityLabel={$t("app.components.LocationPicker.search_places", "Search places")} />
            {tools.places ? <MyPlaceChips items={tools.places.items} onErr={setNote} onPick={p => { setUnnamed(false); setSel({ place: p.name, lat: p.lat, lng: p.lng, approximate: false }); }} /> : null}
            {!off ? <Pressable onPress={useMyArea} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, backgroundColor: C.surface, borderRadius: R.lg, padding: S.md }}>
              <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="compass" size={18} color={C.violet} /></View>
              <View style={{ flex: 1 }}><Text style={T.h3}>{$t("app.components.LocationPicker.use_my_area", "Use my area")}</Text><Text style={T.small}>{$t("app.components.LocationPicker.approximate_about_1_km_your_exact_spot_i", "Approximate (about 1 km) — your exact spot is never shared.")} {$t("app.components.LocationPicker.map_service", "Your position goes to your phone maker’s map service to find the place’s name.")}</Text></View>
              {busy ? <ActivityIndicator color={C.violet} /> : null}
            </Pressable> : null}
            {note ? <Text style={[T.small, { color: C.inkSoft }]}>{note}</Text> : null}
            {hits.map(h => (
              <Pressable key={(h.placeId ?? '') + h.name} onPress={() => setSel({ place: h.name, lat: h.lat, lng: h.lng, approximate: h.source !== 'google' })} accessibilityRole="button"
                style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, backgroundColor: sel?.place === h.name ? C.violetSoft : C.surface, borderRadius: R.lg, padding: S.md }}>
                <Icon name="pin" size={18} color={C.violet} />
                <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{h.name}</Text>{h.address ? <Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{h.address}</Text> : null}</View>
                {h.source === 'google' ? <Text style={T.small}>Google Maps</Text> : null}
                {h.source === 'vibeloop' ? <Tag label={$t("app.components.LocationPicker.on_vibeloop", "ON LOOPVIB")} /> : null}
              </Pressable>))}
            {typed.length >= 2 && !hits.some(h => h.name.toLowerCase() === typed.toLowerCase()) ? (
              <Pressable onPress={() => setSel({ place: typed.slice(0, 80), lat: unnamed && area ? area.lat : null, lng: unnamed && area ? area.lng : null, approximate: true })} accessibilityRole="button" style={{ padding: S.md }}>
                <Text style={[T.body, { color: linkInk() }]}>{$t("app.components.LocationPicker.use", "Use “")}{typed.slice(0, 80)}” as the place name</Text>
              </Pressable>) : null}
            {sel ? <View style={{ gap: S.sm, marginTop: S.sm }}>
              {exact && tools.map && sel.lat != null && sel.lng != null ? <><Text style={T.h3} numberOfLines={2}>{sel.place}</Text><PinMove at={{ lat: sel.lat, lng: sel.lng }} map={tools.map} onMove={p => setSel(s => (s ? { ...s, ...p, approximate: false } : s))} /></> : <MapPreview lat={sel.lat} lng={sel.lng} name={sel.place} />}
              {tools.places && sel.lat != null && sel.lng != null && !tools.places.items.some(p => p.lat === sel.lat && p.lng === sel.lng) ? <KeepPlace name={sel.place} at={{ lat: sel.lat, lng: sel.lng }} onErr={setNote} /> : null}
              <Text style={T.small}>{sel.lat == null ? 'Only the name will be shown.' : sel.approximate ? 'Shown as an approximate area.' : exact ? $t('app.components.LocationPicker.exact', 'This exact spot is used.') : 'Public place — shown on the map.'}</Text>
            </View> : null}
          </ScrollView>
          <View style={{ flexDirection: 'row', gap: S.md, paddingHorizontal: S.lg, paddingTop: S.md }}>
            {current ? <Btn kind="ghost" title={$t("app.components.LocationPicker.remove", "Remove")} onPress={() => { onPick(null); onClose(); }} style={{ flex: 1 }} /> : null}
            <Btn title={$t("app.components.LocationPicker.done", "Done")} disabled={!sel && typed.length < 2} onPress={() => { onPick(sel ?? { place: typed.slice(0, 80), lat: unnamed && area ? area.lat : null, lng: unnamed && area ? area.lng : null, approximate: true }); onClose(); }} style={{ flex: 2 }} />
          </View>
        </View>
      </View>
    </MoModal>
  );
}
