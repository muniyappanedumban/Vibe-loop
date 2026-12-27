// Toast / in-app banner / card / popup manager, app side (Promotion Centre §12). On each screen change it asks
// GET /inapp/messages?screen=&module= and shows at most one message at a time (no overlapping), honouring
// duration, dismiss and CTA. Commercial kinds never in Hush (the server filters; the app double-checks), nothing over
// calls/sign-in/payments. Older servers (404) → nothing.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { askAgain } from '../lib/askOnce';
import { MoModal } from '../lib/motion';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, Modal, AccessibilityInfo } from 'react-native';
import { T } from '../theme/tokens';
import { Btn } from './UI';
import { Icon } from './Icon';
import { call, online, useSession } from '../lib/api';
import { deviceId } from '../lib/device';
import { quiet, useRoute, inHush, openLink, claim, release } from '../lib/guard';
import { track } from '../lib/promoEvents';

type Msg = { id: string; version: number; kind: 'toast_top' | 'toast_bottom' | 'banner' | 'card' | 'popup' | 'fullscreen'; title?: string; text: string;
  colors?: { fg: string; bg: string }; icon?: string; commercial?: boolean; cta?: { label: string; deepLink?: string; url?: string } | null; durationSec?: number; dismissible?: boolean };
let dead = false;

export function InAppHost() {
  const active = useSession(s => (s.mode === 'online' ? s.activeId : null)); const route = useRoute(s => s.name); const module = useRoute(s => s.module); const overlay = useRoute(s => s.overlay);
  const killed = useConfigKill();
  const [m, setM] = useState<Msg | null>(null); const shown = useRef(new Set<string>()); const timer = useRef<any>(null);
  useEffect(() => {
    if (!active || !route || dead || !online() || killed || m || (overlay && overlay !== 'inapp')) return;
    (async () => {
      // let launch-time announcements / promos claim the screen first, then show at most one message
      await new Promise(r => setTimeout(r, 2500)); if (useRoute.getState().overlay || useRoute.getState().name !== route) return;
      if (!askAgain(`inapp:${active}:${module}:${route}`, 60_000)) return;      // the same screen within a minute: asked once
      try {
        const list = await call<Msg[]>('GET', `/inapp/messages?screen=${encodeURIComponent(route)}&module=${module === 'chat' ? 'hush' : 'glow'}&deviceId=${encodeURIComponent(await deviceId())}`);
        const next = (list ?? []).find(x => !shown.current.has(x.id + ':' + x.version) && !(x.commercial && inHush()));
        if (next && claim('inapp')) { shown.current.add(next.id + ':' + next.version); setM(next); track(next.id, next.version, 'render', { kind: 'inapp' }); AccessibilityInfo.announceForAccessibility?.(next.title ?? next.text); }
      } catch (e: any) { if (e?.status === 404) dead = true; }
    })();
  }, [active, route, module, killed, overlay]);
  // a higher-priority layer took the screen: wait, then take it back and show the pending message again
  useEffect(() => { if (m && overlay === null) claim('inapp'); }, [overlay, m?.id]);
  const visible = !!m && overlay === 'inapp';
  useEffect(() => { clearTimeout(timer.current); if (visible && m && (m.kind.startsWith('toast') || m.kind === 'banner')) timer.current = setTimeout(() => { release('inapp'); setM(null); }, Math.max(3, Math.min(20, m.durationSec ?? 5)) * 1000); return () => clearTimeout(timer.current); }, [visible]);
  if (!m || quiet() || overlay !== 'inapp' || (m.commercial && (inHush() || killed))) return null;
  const close = (ev: 'dismiss' | 'click') => { release('inapp'); track(m.id, m.version, ev, { kind: 'inapp' }); if (ev === 'click' && m.cta) openLink(m.cta.deepLink || m.cta.url); setM(null); };
  const fg = m.colors?.fg ?? '#FFFFFF'; const bg = m.colors?.bg ?? '#1B2F86';
  const body = (<>
    <View style={{ flex: 1 }}>{m.title ? <Text style={{ color: fg, fontWeight: '800', fontSize: vfs(15) }}>{m.title}</Text> : null}<Text style={{ color: fg, marginTop: m.title ? 2 : 0, lineHeight: 19 }}>{m.text}</Text>
      {m.cta ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => close('click')} accessibilityRole="link"><Text style={{ color: fg, fontWeight: '800', marginTop: 6, textDecorationLine: 'underline' }}>{m.cta.label}</Text></Pressable> : null}</View>
    {m.dismissible !== false ? <Pressable onPress={() => close('dismiss')} accessibilityRole="button" accessibilityLabel={$t("app.components.InAppHost.dismiss", "Dismiss")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Icon name="close" size={18} color={fg} /></Pressable> : null}
  </>);
  if (m.kind === 'popup' || m.kind === 'fullscreen') return (
    <MoModal visible transparent={m.kind === 'popup'} animationType="fade" onRequestClose={() => close('dismiss')}>
      <View style={{ flex: 1, backgroundColor: m.kind === 'popup' ? 'rgba(0,0,0,0.5)' : bg, justifyContent: 'center', padding: vsp(24) }}>
        <View style={{ backgroundColor: bg, borderRadius: 22, padding: vsp(20) }}>
          {m.title ? <Text style={[T.h2, { color: fg }]}>{m.title}</Text> : null}<Text style={{ color: fg, marginTop: 8, fontSize: vfs(16), lineHeight: 22 }}>{m.text}</Text>
          {m.cta ? <Btn title={m.cta.label} style={{ marginTop: 16 }} onPress={() => close('click')} /> : null}
          <Btn kind="ghost" title={$t("app.components.InAppHost.close", "Close")} style={{ marginTop: 8 }} onPress={() => close('dismiss')} />
        </View>
      </View>
    </MoModal>);
  const pos = m.kind === 'toast_bottom' ? { bottom: 110 } : { top: 56 };
  return (
    <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, ...pos }}>
      <View accessibilityRole="alert" style={{ backgroundColor: bg, borderRadius: m.kind === 'card' ? 20 : 14, padding: vsp(12), flexDirection: 'row', gap: 10, alignItems: 'flex-start', shadowColor: '#000', shadowOpacity: 0.18, shadowRadius: 12, elevation: 6 }}>{body}</View>
    </View>
  );
}
/** /app-config promotions.enabled === false (Instant Stop / emergency kill) hides commercial in-app messages at once. */
function useConfigKill() { const { useConfig } = require('../lib/config'); return useConfig((s: any) => s.cfg?.promotions?.enabled === false); }
