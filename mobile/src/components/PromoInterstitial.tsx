// Full-screen promotion at launch (Promotion Centre §04 #6, §06), app side. One per app session at most, shown only
// after Home is on screen. Skippable after skipAfterSec with a visible countdown; non-skippable only if the server
// enables it (owner: ≤6 s, ≤2/day — server-enforced) and the app still caps it at 6 s. Never: in Hush, for teens,
// over calls/sign-in/payments/security screens, or when the kill switch is on. Always labelled.
import { sayWith } from '../lib/sayWith';
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useEffect, useRef, useState } from 'react';
import { Modal, Platform, View, Text, Pressable, Image } from 'react-native';
import { Btn } from './UI';
import { VideoClip } from './VideoClip';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { deviceId } from '../lib/device';
import { quiet, useRoute, inHush, openLink, claim, release } from '../lib/guard';
import { track } from '../lib/promoEvents';

type Item = { id: string; version: number; brand?: { name: string; logo?: string | null; verified?: boolean }; label?: string; labelText?: string; format: string;
  media?: { url: string; kind: 'image' | 'video' } | null; title?: string; text?: string; cta?: { label: string; deepLink?: string; url?: string } | null;
  skippable?: boolean; skipAfterSec?: number; maxSec?: number };
const NONSKIP_MAX = 6;
let doneThisSession = false; let dead = false;

export function PromoInterstitial() {
  const route = useRoute(s => s.name); const overlay = useRoute(s => s.overlay); const active = useSession(s => (s.mode === 'online' ? s.activeId : null));
  const promos = useConfig(s => (s.cfg as any).promotions); const teen = useTeen();
  const [it, setIt] = useState<Item | null>(null); const [left, setLeft] = useState(0); const t = useRef<any>(null);
  useEffect(() => {
    if (overlay || doneThisSession || dead || !active || route !== 'Home' || !online() || promos?.enabled === false || promos?.formats?.fullscreen === false || teen || inHush()) return;
    doneThisSession = true;
    (async () => {
      await new Promise(r => setTimeout(r, 2500)); if (useRoute.getState().overlay) { doneThisSession = false; return; }  // announcements first
      try {
        const r = await call<{ item?: Item }>('GET', `/promos/slot?surface=launch&platform=${Platform.OS}&deviceId=${encodeURIComponent(await deviceId())}`);
        const x = r?.item; if (!x || quiet()) return;
        const nonSkip = x.skippable === false && promos?.nonSkippable === true;
        if (x.skippable === false && !nonSkip) return;  // server asked for non-skippable but it's switched off: don't show
        if (!claim('promo')) { doneThisSession = false; return; }
        setIt({ ...x, skippable: !nonSkip }); setLeft(nonSkip ? Math.min(NONSKIP_MAX, x.maxSec ?? NONSKIP_MAX) : Math.max(0, x.skipAfterSec ?? 5));
        track(x.id, x.version, 'render', { surface: 'launch' });
      } catch (e: any) { if (e?.status === 404) dead = true; }
    })();
  }, [route, active, overlay]);
  useEffect(() => { clearInterval(t.current); if (it) t.current = setInterval(() => setLeft(l => Math.max(0, l - 1)), 1000); return () => clearInterval(t.current); }, [it]);
  // EM-16-052 watch time: one 'w5' per 5 s a video stays on screen (the server caps it per person per day).
  useEffect(() => {
    if (!it || it.media?.kind !== 'video') return;
    const w = setInterval(() => track(it.id, it.version, 'w5'), 5000);
    return () => clearInterval(w);
  }, [it]);
  useEffect(() => { if (it && !it.skippable && left === 0) { track(it.id, it.version, 'complete'); release('promo'); setIt(null); } }, [left]);
  if (!it || quiet() || inHush() || overlay !== 'promo') return null;  // yields to a higher-priority layer (announcement/consent)
  const close = (ev: 'skip' | 'close' | 'click') => { track(it.id, it.version, ev); release('promo'); if (ev === 'click' && it.cta) openLink(it.cta.deepLink || it.cta.url); setIt(null); };
  const media = it.media?.url ? (it.media.url.startsWith('/') ? useSession.getState().apiUrl + it.media.url : it.media.url) : null;
  const label = it.labelText ?? it.label ?? 'Sponsored';
  return (
    <MoModal visible animationType="fade" onRequestClose={() => { if (it.skippable && left === 0) close('close'); }}>
      <View style={{ flex: 1, backgroundColor: '#000' }}>
        {media ? (it.media!.kind === 'video' ? <VideoClip uri={media} h={9999} sound ctlTop={100} active /> : <Image source={{ uri: media }} style={{ flex: 1 }} resizeMode="cover" />) : null}
        <View style={{ position: 'absolute', top: topEdge(52), left: 16, right: 16, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <View style={{ backgroundColor: 'rgba(255,255,255,0.9)', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(4) }}><Text style={{ fontSize: vfs(11), fontWeight: '800', color: '#111' }}>{label.toUpperCase()}{it.brand?.name && !label.toLowerCase().includes(it.brand.name.toLowerCase()) ? ` · ${it.brand.name}` : ''}</Text></View>
          <View style={{ flex: 1 }} />
          {it.skippable ? (left > 0
            ? <View accessibilityLiveRegion="polite" style={pill}><Text style={pillT}>{sayWith($t('app.components.PromoInterstitial.skip_in', "Skip in {x}"), left)}</Text></View>
            : <Pressable onPress={() => close('skip')} accessibilityRole="button" accessibilityLabel={$t("app.components.PromoInterstitial.skip_ad", "Skip ad")} style={pill}><Text style={pillT}>{$t("app.components.PromoInterstitial.skip", "Skip ›")}</Text></Pressable>)
            : <View accessibilityLiveRegion="polite" style={pill}><Text style={pillT}>{$t("app.components.PromoInterstitial.ad", "Ad ·")} {left}s</Text></View>}
        </View>
        <View style={{ position: 'absolute', left: 16, right: 16, bottom: 48 }}>
          {it.title ? <Text style={{ color: '#fff', fontSize: vfs(24), fontWeight: '800' }}>{it.title}</Text> : null}
          {it.text ? <Text style={{ color: 'rgba(255,255,255,0.85)', marginTop: 6, fontSize: vfs(15) }}>{it.text}</Text> : null}
          {it.cta ? <Btn title={it.cta.label} style={{ marginTop: 14 }} onPress={() => close('click')} /> : null}
        </View>
      </View>
    </MoModal>
  );
}
const pill = { backgroundColor: 'rgba(0,0,0,0.6)', borderRadius: 999, paddingHorizontal: vsp(12), paddingVertical: vsp(6) } as const;
const pillT = { color: '#fff', fontWeight: '700' } as const;
function useTeen() { const { useChat } = require('../chat/useChat'); return useChat((s: any) => !!s.profile?.teen); }
