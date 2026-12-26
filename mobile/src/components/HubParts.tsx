// R72 slice 3 (vibeloop7): Kiosk product and Help Hub parts, each behind its own admin switch (features.<name> === true, OFF).
// productWishlist: a heart on a product, kept on this phone (no server list, nobody else sees it).
// productZoom: tap the product picture for a full-screen view with pinch zoom (the chat viewer's ZoomImage).
// blogReadProgress: a thin line at the top of a post or news page showing how far you have read.
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useRef, useState } from 'react';
import { View, Pressable, Animated, StyleSheet, Text, Image, TextInput, ScrollView, Dimensions } from 'react-native';
import { call } from '../lib/api';
import { mediaUri } from '../lib/mediaUri';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { MoModal } from '../lib/motion';
import { Mo } from '../lib/motionKit';
import { ZoomImage } from '../chat/media';
import { Icon } from './Icon';
import { LoadState } from './UI';
import { C } from '../theme/tokens';

import { ownKey } from '../lib/ownPhoneKeys';
import { useSession } from '../lib/api';
const WISH = () => ownKey('vl.kiosk.wishlist');
export function ProductHeart({ id }: { id: string }) {
  const on = useSwitch('productWishlist'); const acct = useSession(x => x.activeId); const [list, setList] = useState<string[]>([]); const [n, setN] = useState(0);
  useEffect(() => { setList([]); if (on) AsyncStorage.getItem(WISH()).then(v => v && setList(JSON.parse(v))).catch(() => {}); }, [on, acct]);
  if (!on || !id) return null;
  const has = list.includes(id);
  const toggle = () => { const next = has ? list.filter(x => x !== id) : [id, ...list].slice(0, 300); setList(next); setN(x => x + 1); AsyncStorage.setItem(WISH(), JSON.stringify(next)).catch(() => {}); };
  return <Pressable onPress={toggle} hitSlop={10} accessibilityRole="button" accessibilityState={{ checked: has }} accessibilityLabel={has ? $t("app.components.HubParts.remove_wishlist", "Remove from wishlist") : $t("app.components.HubParts.add_wishlist", "Add to wishlist")} style={s.heart}>
    <Mo motionKey="glow.r72_kiosk_shop_paid_files_wishlist_heart_fill" trigger={n}><Icon name="heart" size={20} color={has ? C.danger : C.inkSoft} /></Mo>
    <Text style={{ flexShrink: 1, fontSize: vfs(12), fontWeight: '700', color: has ? C.danger : C.inkSoft }}>{has ? $t("app.components.HubParts.wishlisted", "In your wishlist") : $t("app.components.HubParts.wishlist", "Wishlist")}</Text></Pressable>;
}

function Look360({ uri, ratio }: { uri: string; ratio: number }) {
  const h = Dimensions.get('window').height * 0.6, w = h * ratio; const ref = useRef<any>(null);
  useEffect(() => { setTimeout(() => ref.current?.scrollTo({ x: w, animated: false }), 0); }, [w]);
  const wrap = (x: number) => { if (x < w * 0.5 || x > w * 1.5) ref.current?.scrollTo({ x: ((x % w) + w) % w + (x < w ? w : 0), animated: false }); };
  return <ScrollView ref={ref} horizontal style={{ direction: 'ltr' }} showsHorizontalScrollIndicator={false} onMomentumScrollEnd={e => wrap(e.nativeEvent.contentOffset.x)} onScrollEndDrag={e => wrap(e.nativeEvent.contentOffset.x)}>
    {[0, 1, 2].map(i => <Image key={i} source={{ uri }} style={{ width: w, height: h }} accessibilityIgnoresInvertColors />)}
  </ScrollView>;
}

export function ZoomablePicture({ uri, children }: { uri: string | null | undefined; children: React.ReactNode }) {
  const zoomOn = useSwitch('productZoom'), pano = useSwitch('photo360'); const [open, setOpen] = useState(false); const [wide, setWide] = useState(0);
  /* photo360 (vl9 22 Dec, OFF): a 2:1 panorama opens as a look-around view, dragged sideways, going round without an end */
  useEffect(() => { if (pano && uri) Image.getSize(uri, (w, h) => setWide(h && w / h >= 1.9 ? w / h : 0), () => setWide(0)); }, [pano, uri]);
  const on = (zoomOn || (pano && wide > 0)) && !!uri;
  if (!on) return <>{children}</>;
  if (pano && wide) return <>
    <Pressable onPress={() => setOpen(true)} accessibilityRole="imagebutton" accessibilityLabel={$t("app.components.HubParts.open_360", "Open the 360 view, drag to look around")}>{children}</Pressable>
    {open ? <MoModal visible transparent={false} animationType="fade" onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, backgroundColor: '#000', justifyContent: 'center' }}><Look360 uri={uri!} ratio={wide} />
        <Pressable onPress={() => setOpen(false)} accessibilityRole="button" accessibilityLabel={$t("app.components.HubParts.close", "Close")} style={s.close}><Icon name="close" size={22} color="#fff" /></Pressable></View>
    </MoModal> : null}
  </>;
  return <>
    <Pressable onPress={() => setOpen(true)} accessibilityRole="imagebutton" accessibilityLabel={$t("app.components.HubParts.open_picture", "Open the picture, pinch to zoom")}>{children}</Pressable>
    {open ? <MoModal visible transparent={false} animationType="fade" onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, backgroundColor: '#000' }}>
        <Mo motionKey="glow.r72_kiosk_shop_paid_files_product_image_zoom" style={{ flex: 1 }}><ZoomImage uri={uri!} /></Mo>
        <Pressable onPress={() => setOpen(false)} accessibilityRole="button" accessibilityLabel={$t("app.components.HubParts.close", "Close")} style={s.close}><Icon name="close" size={22} color="#fff" /></Pressable>
      </View>
    </MoModal> : null}
  </>;
}

/** Wraps a page: gives the Screen an onScrollY and draws the progress line above it. Off: the page unchanged. */
export function useReadProgress(on: boolean) {
  const v = useRef(new Animated.Value(0)).current;
  const onScrollY = on ? (y: number, viewH: number, contentH: number) => { const room = contentH - viewH; v.setValue(room > 0 ? Math.max(0, Math.min(1, y / room)) : 1); } : undefined;
  const bar = on ? <View pointerEvents="none" style={s.track}><Mo motionKey="glow.r72_glow_extras_blog_read_progress" style={{ flex: 1 }}><Animated.View style={[s.fill, { width: v.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }]} /></Mo></View> : null;
  return { onScrollY, bar };
}

const s = liveSheet(() => StyleSheet.create({
  input: { flex: 1, borderWidth: 1, borderColor: C.line, borderRadius: 10, paddingHorizontal: vsp(10), height: 38, paddingVertical: 0, color: C.ink },
  add: { backgroundColor: C.violet, borderRadius: 10, paddingHorizontal: vsp(14), height: 38, alignItems: 'center', justifyContent: 'center' },
  ring: { width: 34, height: 34, borderRadius: 17, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  swatch: { width: 26, height: 26, borderRadius: 13, borderWidth: 1, borderColor: 'rgba(0,0,0,0.15)' },
  heart: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', marginTop: 10 },
  close: { position: 'absolute', top: topEdge(50), right: 16, width: 40, height: 40, borderRadius: 20, backgroundColor: 'rgba(0,0,0,0.5)', alignItems: 'center', justifyContent: 'center' },
  track: { position: 'absolute', top: 0, left: 0, right: 0, height: 3, backgroundColor: 'transparent' },
  fill: { height: 3, backgroundColor: C.violet },
}));

/** productVariants: the product's colour versions as swatches; picking one shows its picture when the seller added one. Looks only:
 *  the price, the file and the order are the product's own (see backend product_variants.py). */
export function ProductSwatches({ id, mine, onPick }: { id: string; mine?: boolean; /** the chosen colour, sent with the order (the server sets its price) */ onPick?: (v: { id: string; name: string; price?: number | null; stock?: number | null } | null) => void }) {
  const [name, setName] = useState(''); const [hex, setHex] = useState('#'); const [err, setErr] = useState<string | null>(null);
  const on = useSwitch('productVariants'); const [vs, setVs] = useState<{ id: string; name: string; hex: string; previewUrl?: string | null; price?: number | null; stock?: number | null; fileUrl?: string | null }[] | null>(null); const [pick, setPick] = useState<string | null>(null); const [bad, setBad] = useState<string | null>(null), [again, setAgain] = useState(0);
  // null = not read yet. The seller saves the whole list at once, and a buyer's colour sets the price, so an error is said and never shown as "no colours".
  useEffect(() => { let live = true; setVs(null); setBad(null); setPick(null); onPick?.(null); if (on && id) call<any>('GET', `/store/products/${id}/variants`).then(r => { if (live) setVs(r.variants ?? []); }).catch((e: any) => { if (live) e?.status === 403 || e?.status === 404 ? setVs([]) : setBad(e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); return () => { live = false; }; }, [on, id, again]);
  if (on && !vs && bad) return <LoadState err={bad} onRetry={() => setAgain(n => n + 1)} />;
  if (!on || !vs || (!vs.length && !mine)) return null;
  const cur = vs.find(v => v.id === pick);
  const save = (next: NonNullable<typeof vs>) => call<any>('PUT', `/store/products/${id}/variants`, { variants: next.map(v => ({ id: v.id, name: v.name, hex: v.hex, previewUrl: v.previewUrl ?? null, price: v.price ?? null, stock: v.stock ?? null, fileUrl: v.fileUrl ?? null })) }).then(r => { setVs(r.variants); setErr(null); }).catch((e: any) => setErr(e?.message ?? 'Not saved'));
  const editor = mine ? <View style={{ marginTop: 8, gap: 6 }}>
    <View style={{ flexDirection: 'row', gap: 6, alignItems: 'center' }}>
      <TextInput value={name} onChangeText={setName} placeholder={$t("app.components.HubParts.colour_name", "Colour name")} maxLength={30} style={s.input} />
      <TextInput value={hex} onChangeText={setHex} placeholder="#RRGGBB" maxLength={7} autoCapitalize="characters" style={[s.input, { width: 90, flex: 0 }]} />
      <Pressable hitSlop={{ top: 3, bottom: 3, left: 4, right: 4 }} onPress={() => { if (!name.trim() || !/^#[0-9a-fA-F]{6}$/.test(hex)) return setErr($t("app.components.HubParts.colour_bad", "Give a name and a colour like #FFC23D")); save([...vs, { id: '', name: name.trim(), hex }].map(v => (v.id ? v : { ...v, id: undefined as any }))); setName(''); setHex('#'); }} accessibilityRole="button" style={s.add}><Text style={{ color: '#fff', fontWeight: '700' }}>{$t("app.components.HubParts.add_colour", "Add")}</Text></Pressable>
    </View>
    {cur ? <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={() => { save(vs.filter(v => v.id !== cur.id)); setPick(null); }} accessibilityRole="button"><Text style={{ color: C.danger, fontWeight: '700', fontSize: vfs(12) }}>{$t("app.components.HubParts.remove_colour", "Remove {name}").replace('{name}', cur.name)}</Text></Pressable> : null}
    {err ? <Text accessibilityRole="alert" style={{ color: C.danger, fontSize: vfs(12) }}>{err}</Text> : null}
  </View> : null;
  return <View style={{ marginTop: 10 }}>
    <Text style={{ fontSize: vfs(12), fontWeight: '700', color: C.inkSoft }}>{cur ? `${cur.name}${cur.stock === 0 ? ' · ' + $t("app.components.HubParts.sold_out", "sold out") : ''}` : $t("app.components.HubParts.colours", "Colours")}</Text>
    <View style={{ flexDirection: 'row', gap: 10, marginTop: 6, flexWrap: 'wrap' }}>
      {vs.map(v => <Pressable key={v.id} onPress={() => { setPick(v.id); onPick?.(v); }} accessibilityRole="radio" accessibilityState={{ selected: pick === v.id }} accessibilityLabel={v.name} hitSlop={4}>
        {pick === v.id ? <Mo motionKey="glow.r72_kiosk_shop_paid_files_variant_swatch_ring" now trigger={pick} key={pick}><View style={[s.ring, { borderColor: C.ink }]}><View style={[s.swatch, { backgroundColor: v.hex }]} /></View></Mo>
          : <View style={[s.ring, { borderColor: 'transparent' }]}><View style={[s.swatch, { backgroundColor: v.hex }]} /></View>}
      </Pressable>)}
    </View>
    {editor}
    {cur?.previewUrl ? <Image source={{ uri: mediaUri(cur.previewUrl)! }} style={{ width: '100%', height: 180, borderRadius: 14, marginTop: 8 }} accessibilityLabel={cur.name} /> : null}
  </View>;
}
