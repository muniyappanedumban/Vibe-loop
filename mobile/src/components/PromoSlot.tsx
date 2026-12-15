import { Ev } from '../lib/motionEvent';
// LoopVib's own brand promotions — targeted server-side (global / country / zone / state, time window, placement).
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { sharedGet } from '../lib/sharedGet';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking, Image, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { VideoClip } from './VideoClip';
import { deviceId } from '../lib/device';
import { useRoute, inHush, openLink } from '../lib/guard';
import { track } from '../lib/promoEvents';

// Badge text: the server's labelText may already carry the brand ("Sponsored · Acme"), so add it only when it's absent.
export const badgeText = (label?: string | null, brand?: string | null) => {
  const l = label ?? 'From LoopVib';
  return l.toUpperCase() + (brand && !l.toLowerCase().includes(brand.toLowerCase()) ? ` · ${brand}` : '');
};
type Promo = { id: string; version?: number; title: string; body: string; kind: string; mediaUrl?: string | null; url?: string | null; deepLink?: string | null; cta?: string | null; label?: string; brand?: string | null };
const SURFACE: Record<string, string> = { home_banner: 'home', feed: 'feed', explore: 'explore', splash: 'launch' };
export function PromoSlot({ placement, dark }: { placement: 'home_banner' | 'feed' | 'chat_list' | 'explore' | 'splash'; dark?: boolean }) {
  const on = useConfig(s => s.cfg.features.promos !== false); const [p, setP] = useState<Promo | null>(null); const [hidden, setHidden] = useState(false);
  const killed = useConfig(s => (s.cfg as any).promotions?.enabled === false); const route = useRoute(st => st.module);
  useEffect(() => {
    if (!on || killed || !online() || inHush()) return;
    (async () => {
      // Promotion Centre slot (vibeloop3): unified own-brand + partner promos with brand, version and events. Falls back to
      // the older /promos list when the server doesn't have it yet.
      try {
        const url = `/promos/slot?surface=${SURFACE[placement] ?? placement}&deviceId=${encodeURIComponent(await deviceId())}`; const r = await sharedGet(url, () => call<any>('GET', url), 3000);   // banner + in-feed slot: one ask
        const x = r?.item; if (!x) { setP(null); return; }
        setP({ id: x.id, version: x.version, title: x.title ?? x.headline ?? '', body: x.text ?? x.caption ?? '', kind: x.media?.kind === 'video' ? 'video' : x.media ? 'image' : 'card', mediaUrl: x.media?.url ?? null,
               url: x.cta?.url ?? null, deepLink: x.cta?.deepLink ?? null, cta: x.cta?.label ?? null, label: x.labelText ?? x.label ?? 'From LoopVib', brand: x.brand?.name ?? null });
        track(x.id, x.version, 'render', { surface: SURFACE[placement] ?? placement });
      } catch (e: any) {
        if (e?.status !== 404) return;
        call<Promo[]>('GET', `/promos?placement=${placement}`).then(r => setP(r[0] ?? null)).catch(() => {});
      }
    })();
  }, [on, placement, killed, route]);
  if (!on || killed || !p || hidden || inHush()) return null;
  const tap = () => { if (p.version != null) track(p.id, p.version, 'click'); openLink(p.deepLink || p.url); };
  const hide = () => { if (p.version != null) track(p.id, p.version, 'hide'); setHidden(true); };
  const media = p.mediaUrl ? (p.mediaUrl.startsWith('/') ? useSession.getState().apiUrl + p.mediaUrl : p.mediaUrl) : null;
  return (
    <Ev motionKey="glow.promo_banner" kind="slide"><View style={s.wrap}>
      <LinearGradient colors={['#22389F', '#0E1838']} style={s.card}>
        {media && p.kind === 'video' ? <View style={{ height: 180, borderRadius: 14, overflow: 'hidden', marginBottom: 10 }}><VideoClip uri={media} h={180} /></View> : media ? <Image source={{ uri: media }} style={{ height: 150, borderRadius: 14, marginBottom: 10 }} /> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={s.badge}><Text style={s.badgeT}>{badgeText(p.label, p.brand)}</Text></View><View style={{ flex: 1 }} /><Pressable onPress={hide} accessibilityRole="button" accessibilityLabel={$t("app.components.PromoSlot.hide_promo", "Hide promo")} hitSlop={10} style={s.hide}><Text style={{ color: 'rgba(255,255,255,.85)', fontWeight: '700' }}>{$t("app.components.PromoSlot.hide", "Hide")}</Text></Pressable></View>
        <Text style={s.title}>{p.title}</Text>
        {p.body ? <Text style={s.body}>{p.body}</Text> : null}
        {p.url || p.deepLink ? <Pressable onPress={tap} style={s.cta} accessibilityRole="link"><Text style={{ fontWeight: '700', color: '#0E1838' }}>{p.cta || 'Open'}</Text></Pressable> : null}
      </LinearGradient>
    </View></Ev>
  );
}
const s = liveSheet(() => StyleSheet.create({
  hide: { minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center', marginVertical: -12 },
  wrap: { marginBottom: 14 }, card: { borderRadius: 20, padding: 16 },
  badge: { backgroundColor: 'rgba(255,255,255,0.18)', borderRadius: 8, paddingHorizontal: 8, paddingVertical: 4 }, badgeT: { fontSize: 10, fontWeight: '700', color: '#FFFFFF', letterSpacing: 0.8 },
  title: { color: '#fff', fontWeight: '700', fontSize: 18, marginTop: 10, letterSpacing: -0.3 }, body: { color: 'rgba(255,255,255,.75)', fontWeight: '600', marginTop: 4, lineHeight: 19 },
  cta: { alignSelf: 'flex-start', backgroundColor: '#FFFFFF', borderRadius: 14, paddingHorizontal: 18, paddingVertical: 10, marginTop: 12 },
}));
