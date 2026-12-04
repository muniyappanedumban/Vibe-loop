// R72 slice 3 (vibeloop7): Kiosk product and Help Hub parts, each behind its own admin switch (features.<name> === true, OFF).
// productWishlist: a heart on a product, kept on this phone (no server list, nobody else sees it).
// productZoom: tap the product picture for a full-screen view with pinch zoom (the chat viewer's ZoomImage).
// blogReadProgress: a thin line at the top of a post or news page showing how far you have read.
import { t as $t, useSwitch } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Pressable, Animated, StyleSheet, Text } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { MoModal } from '../lib/motion';
import { Mo } from '../lib/motionKit';
import { ZoomImage } from '../chat/media';
import { Icon } from './Icon';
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
    <Text style={{ fontSize: 12, fontWeight: '700', color: has ? C.danger : C.inkSoft }}>{has ? $t("app.components.HubParts.wishlisted", "In your wishlist") : $t("app.components.HubParts.wishlist", "Wishlist")}</Text></Pressable>;
}

export function ZoomablePicture({ uri, children }: { uri: string | null | undefined; children: React.ReactNode }) {
  const on = useSwitch('productZoom') && !!uri; const [open, setOpen] = useState(false);
  if (!on) return <>{children}</>;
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

const s = StyleSheet.create({
  heart: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', marginTop: 10 },
  close: { position: 'absolute', top: 50, right: 16, width: 40, height: 40, borderRadius: 20, backgroundColor: 'rgba(0,0,0,0.5)', alignItems: 'center', justifyContent: 'center' },
  track: { position: 'absolute', top: 0, left: 0, right: 0, height: 3, backgroundColor: 'transparent' },
  fill: { height: 3, backgroundColor: C.violet },
});
