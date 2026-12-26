import { vfs, vsp } from '../theme/tokens';
import { Ev, Leaving, useLeave } from '../lib/motionEvent';
// LoopVib's own brand promotions — targeted server-side (global / country / zone / state, time window, placement).
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { sharedGet } from '../lib/sharedGet';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Dimensions, View, Text, Pressable, Image, Platform, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { VideoClip } from './VideoClip';
import { deviceId } from '../lib/device';
import { useRoute, inHush, openLink } from '../lib/guard';
import { track } from '../lib/promoEvents';
import { framesOf, linkOf, lookOf, placeOn, screenKind, STRIPS, subsEdit, type Cta } from '../lib/promoLook';
import { ownAppsAsked } from '../lib/ownApps';
import { watchVisit } from '../lib/tapVisit';
import { PromoLook } from './PromoLooks';

// Badge text: the server's labelText may already carry the brand ("Sponsored · Acme"), so add it only when it's absent.
export const badgeText = (label?: string | null, brand?: string | null) => {
  const l = label ?? 'From LoopVib';
  return l.toUpperCase() + (brand && !l.toLowerCase().includes(brand.toLowerCase()) ? ` · ${brand}` : '');
};
type Promo = { id: string; version?: number; title: string; body: string; kind: string; mediaUrl?: string | null; url?: string | null; deepLink?: string | null; cta?: string | null; label?: string; brand?: string | null; format?: string; media?: any; frames?: any[]; product?: any; ctaAll?: Cta; note?: string | null; subs?: unknown };
const phone = { on: (f: (s: string) => void) => { const s = AppState.addEventListener('change', f); return () => s.remove(); }, now: Date.now, wait: (f: () => void, ms: number) => { const t = setTimeout(f, ms); return () => clearTimeout(t); } };
const ownApps = () => { const u = `/apps/family?platform=${Platform.OS}`; return sharedGet(`family:promo:${useSession.getState().activeId}`, () => call<any>('GET', u), 600_000).then(d => ownAppsAsked(d?.items ?? [])).catch(() => ''); };
const SURFACE: Record<string, string> = { home_banner: 'home', feed: 'feed', explore: 'explore', splash: 'launch' };
export function PromoSlot({ placement, dark }: { placement: 'home_banner' | 'feed' | 'chat_list' | 'explore' | 'splash' | 'search' | 'notifications' | 'header' | 'bottombar' | 'raji' | 'webapp' | 'profile' | 'business'; dark?: boolean }) {
  const on = useConfig(s => s.cfg.features.promos !== false); const [p, setP] = useState<Promo | null>(null); const [hidden, setHidden] = useState(false); const end = useLeave('both.moment_onetap_70');
  const killed = useConfig(s => (s.cfg as any).promotions?.enabled === false); const route = useRoute(st => st.module);
  const here = useConfig(s => placeOn((s.cfg as any).promotions, SURFACE[placement] ?? placement)); const never = useConfig(s => (s.cfg as any).promotions?.notInterested === true); const [at, setAt] = useState(0); const far = useRef(0);
  const check = useConfig(s => (s.cfg as any).promotions?.appCheck === true) && Platform.OS !== 'web', results = useConfig(s => (s.cfg as any).promotions?.tapResults === true);
  useEffect(() => {
    if (!on || killed || !here || !online() || inHush()) return;
    (async () => {
      // Promotion Centre slot (vibeloop3): unified own-brand + partner promos with brand, version and events. Falls back to
      // the older /promos list when the server doesn't have it yet.
      try {
        const url = `/promos/slot?surface=${SURFACE[placement] ?? placement}&platform=${Platform.OS}&device=${screenKind(Platform.OS, Math.min(Dimensions.get('window').width, Dimensions.get('window').height), Dimensions.get('window').width)}&deviceId=${encodeURIComponent(await deviceId())}${check ? await ownApps() : ''}`; const r = await sharedGet(url, () => call<any>('GET', url), 3000);   // banner + in-feed slot: one ask
        const x = r?.item; if (!x) { setP(null); return; } setAt(0); far.current = 0;
        setP({ id: x.id, version: x.version, title: x.title ?? x.headline ?? '', body: x.text ?? x.caption ?? '', kind: x.media?.kind === 'video' ? 'video' : x.media ? 'image' : 'card', mediaUrl: x.media?.url ?? null,
               url: x.cta?.url ?? null, deepLink: x.cta?.deepLink ?? null, cta: x.cta?.label ?? null, label: x.labelText ?? x.label ?? 'From LoopVib', brand: x.brand?.name ?? null, format: x.format, media: x.media, frames: framesOf(x), product: x.product, ctaAll: x.cta, note: typeof x.note === 'string' ? x.note : null, subs: x.subs });
        track(x.id, x.version, 'render', { surface: SURFACE[placement] ?? placement });
      } catch (e: any) {
        if (e?.status !== 404 || !(placement in SURFACE || placement === 'chat_list')) return;
        call<Promo[]>('GET', `/promos?placement=${placement}`).then(r => setP(r[0] ?? null)).catch(() => {});
      }
    })();
  }, [on, placement, killed, route, here, check]);
  if (!on || killed || !here || !p || hidden || inHush()) return null;
  const L = lookOf(p.format, p.media, (p.frames ?? []) as any); const link = linkOf(L.frames[at], p.ctaAll ?? { label: p.cta, url: p.url, deepLink: p.deepLink }, p.product, Platform.OS);
  const tap = () => { if (p.version != null) track(p.id, p.version, 'click'); openLink(link?.to); if (results && p.version != null) watchVisit(link?.to, phone, () => { void track(p.id, p.version, 'visit'); }); };
  const go = (i: number) => { if (i === at) return; if (L.look === 'carousel' && i > far.current && p.version != null) { far.current = i; track(p.id, p.version, 'swipe'); } setAt(i); };      // one count for each new page reached, not for going back
  const hide = () => end.leave('promo', () => { if (p.version != null) track(p.id, p.version, 'hide'); setHidden(true); });
  const hideT = never ? $t('app.components.PromoSlot.not_interested', 'Not interested') : $t("app.components.PromoSlot.hide", "Hide");
  if (STRIPS.includes(placement)) return <View style={[s.strip, placement !== 'bottombar' && { marginBottom: 10 }]}>
    <Pressable onPress={tap} disabled={!link} accessibilityRole={link ? 'link' : undefined} style={{ flex: 1, minHeight: 44, justifyContent: 'center' }}><Text numberOfLines={1} style={s.badgeT}>{badgeText(p.label, p.brand)}</Text><Text numberOfLines={1} style={{ color: '#FFFFFF', fontWeight: '700', fontSize: vfs(14) }}>{p.title}</Text></Pressable>
    <Pressable onPress={hide} accessibilityRole="button" accessibilityLabel={$t("app.components.PromoSlot.hide_promo", "Hide promo")} style={[s.hide, { marginVertical: 0 }]}><Text style={{ color: '#FFFFFF', fontWeight: '700', fontSize: vfs(12) }}>{hideT}</Text></Pressable></View>;
  const media = L.look === 'card' && p.mediaUrl ? (p.mediaUrl.startsWith('/') ? useSession.getState().apiUrl + p.mediaUrl : p.mediaUrl) : null;
  return (
    <Leaving going={end.going.has('promo')}><Ev motionKey="glow.promo_banner" kind="slide"><View style={s.wrap}>
      <LinearGradient colors={['#22389F', '#0E1838']} style={s.card}>
        {media && p.kind === 'video' ? <View style={{ height: 180, borderRadius: 14, overflow: 'hidden', marginBottom: 10 }}><VideoClip uri={media} h={180} localSound edit={subsEdit(p.subs)} /></View> : media ? <Image source={{ uri: media }} style={{ height: 150, borderRadius: 14, marginBottom: 10 }} /> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={s.badge}><Text style={s.badgeT}>{badgeText(p.label, p.brand)}</Text></View><View style={{ flex: 1 }} /><Pressable onPress={hide} accessibilityRole="button" accessibilityLabel={$t("app.components.PromoSlot.hide_promo", "Hide promo")} hitSlop={10} style={s.hide}><Text style={{ color: 'rgba(255,255,255,.85)', fontWeight: '700' }}>{hideT}</Text></Pressable></View>
        {L.look !== 'card' ? <Ev motionKey="both.moment_onetap_69" kind="pop" when={L.look === 'story'}><Ev motionKey="both.moment_onetap_68" kind="slide" when={L.look !== 'carousel'} trigger={at}><PromoLook look={L.look} frames={L.frames} at={at} setAt={go} subs={p.subs} /></Ev></Ev> : null}
        <Text style={s.title}>{p.title}</Text>
        {p.body ? <Text style={s.body}>{p.body}</Text> : null}
        {link ? <Pressable hitSlop={{ top: 3, bottom: 3, left: 12, right: 12 }} onPress={tap} style={s.cta} accessibilityRole="link"><Text style={{ fontWeight: '700', color: '#0E1838' }}>{link.label || 'Open'}</Text></Pressable> : null}
        {p.note ? <Text style={{ color: 'rgba(255,255,255,.85)', fontSize: vfs(12), marginTop: 8 }}>{p.note}</Text> : null}
      </LinearGradient>
    </View></Ev></Leaving>
  );
}
const s = liveSheet(() => StyleSheet.create({
  hide: { minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center', marginVertical: -12 },
  strip: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: '#22389F', borderRadius: 14, paddingLeft: vsp(14), paddingRight: vsp(8), paddingVertical: vsp(4) },
  wrap: { marginBottom: 14 }, card: { borderRadius: 20, padding: vsp(16) },
  badge: { backgroundColor: 'rgba(255,255,255,0.18)', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(4) }, badgeT: { fontSize: vfs(10), fontWeight: '700', color: '#FFFFFF', letterSpacing: 0.8 },
  title: { color: '#fff', fontWeight: '700', fontSize: vfs(18), marginTop: 10, letterSpacing: -0.3 }, body: { color: 'rgba(255,255,255,.75)', fontWeight: '600', marginTop: 4, lineHeight: 19 },
  cta: { alignSelf: 'flex-start', backgroundColor: '#FFFFFF', borderRadius: 14, paddingHorizontal: vsp(18), paddingVertical: vsp(10), marginTop: 12 },
}));
