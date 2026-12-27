// "Our apps" (sister apps) — server-driven: GET /apps/family?platform=… decides whether anything shows, where
// (home section, a top-bar icon that opens a sheet, or both), the style (cards or an icon grid), labels, logos and links.
// Tapping an app opens it when it is on the phone (Android by its name, or an app link myapp:// or intent://; lib/ownApps.ts); if that fails the
// store opens (Google Play on Android, App Store on iPhone) or the web link. Nothing renders when the server says off.
// The update note itself is vibeloop2's UpdateNote (SystemStates.tsx, #330), which reads /apps/update.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { useBtnSize } from '../lib/topFit';
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useEffect, useState } from 'react';
import { AppState, View, Text, Pressable, Image, Platform, ScrollView } from 'react-native';
import { Rise } from '../lib/motionKit';
import { Ev } from '../lib/motionEvent';
import { MomentArt } from './MomentArt';
import { tileMoment, type TileStep } from '../lib/appTileMoment';
import { T, C, R } from '../theme/tokens';
import { call, useSession } from '../lib/api';
import { Icon, IconName } from './Icon';
import { openOwnApp } from '../lib/ownApps';
import { useNavigation } from '@react-navigation/native';
import { useConfig, useSwitch } from '../lib/config';
import { onLeave, same, scope } from '../lib/accountScope';

const PLATFORM = Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web';
const CTA: Record<string, string> = { play_store: 'Get the Android app', app_store: 'Get the iPhone app', link: 'Open link' };
type Item = { id: string; name: string; tagline: string; iconUrl: string | null; link: { platform: string; url: string; kind: string; appUrl: string | null; package?: string } };
type Family = { enabled: boolean; title?: string; subtitle?: string; placement?: 'home' | 'top' | 'both'; style?: 'cards' | 'icons';
  top?: { icon: string; imageUrl: string | null; label: string }; showTagline?: boolean; openLabel?: string | null; items: Item[] };

const abs = (u: string | null | undefined) => (u ? (u.startsWith('/media/') ? useSession.getState().apiUrl + u : u) : null);
import { sharedGet } from '../lib/sharedGet';
let cache: { at: number; data: Family | null } | null = null;
onLeave(() => { cache = null; });   // the list depends on who is signed in (R114 state sweep)
function useFamily() {
  const [data, setData] = useState<Family | null>(cache?.data ?? null);
  useEffect(() => {
    if (cache && Date.now() - cache.at < 60_000) { setData(cache.data); return; }
    const who = scope(); sharedGet(`family:${who.account}:${who.n}`, () => call<Family>('GET', `/apps/family?platform=${PLATFORM}`)).then(d => { if (!same(who)) return; cache = { at: Date.now(), data: d }; setData(d); }).catch(() => setData(null));
  }, []);
  return data?.enabled && data.items.length ? data : null;
}

const openApp = (it: Item, step: (s: TileStep) => void) => { openOwnApp(it, step); };

/** Our logos are white on see-through: they need something dark behind them, in a light screen too. A picture with its own background covers it. */
function Logo({ it, size }: { it: Item; size: number }) {
  const u = abs(it.iconUrl);
  return u ? <Image source={{ uri: u }} style={{ width: size, height: size, borderRadius: size * 0.24, backgroundColor: C.night }} accessibilityIgnoresInvertColors /> :
    <View style={{ width: size, height: size, borderRadius: size * 0.24, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}>
      <Text style={{ fontWeight: '800', color: linkInk(), fontSize: size * 0.4 }}>{it.name[0]}</Text></View>;
}

function Apps({ d, inSheet, close }: { d: Family; inSheet?: boolean; close?: () => void }) {
  const nav = useNavigation<any>(), page = useSwitch('ownApps');      // each app has its own page (OwnApp) while ownApps is on
  // The tile that was pressed, and what came of it: it went to the app, the app is not here, the store opens, or the person is back.
  const [at, setAt] = useState<{ id: string; n: number; step: TileStep } | null>(null); const gone = React.useRef(false);
  const go = (it: Item) => { if (page) { close?.(); nav.navigate('OwnApp', { id: it.id }); return; } setAt(a => ({ id: it.id, n: (a?.n ?? 0) + 1, step: 'pressed' })); openApp(it, step => { gone.current = step === 'opened'; setAt(a => (a?.id === it.id ? { ...a, step } : a)); }); };
  useEffect(() => { const s = AppState.addEventListener('change', x => { if (x === 'active' && gone.current) { gone.current = false; setAt(a => (a ? { ...a, step: 'back' } : a)); } }); return () => s.remove(); }, []);
  const Tile = (it: Item, i: number, size: number) => { const here = at?.id === it.id ? at : null; const k = tileMoment(it.id, here?.step ?? 'rest');
    return <View style={{ alignItems: 'center' }}><Rise motionKey="both.moment_onetap_01" index={i}><Ev motionKey="both.moment_onetap_02" kind="pop" when={!!here} trigger={here?.n}><Logo it={it} size={size} /></Ev></Rise>{k ? <MomentArt motionKey={k} trigger={here?.n} size={28} /> : null}</View>; };
  const label = (it: Item) => d.openLabel || CTA[it.link.kind] || 'Open';
  if (d.style === 'icons') return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 14, paddingVertical: vsp(8) }}>
      {d.items.map((it, i) => <Pressable key={it.id} onPress={() => go(it)} accessibilityRole="link" accessibilityLabel={`${it.name}: ${label(it)}`} style={{ width: 72, alignItems: 'center' }}>
        {Tile(it, i, 56)}<Text style={[T.small, { marginTop: 4, textAlign: 'center' }]} numberOfLines={1}>{it.name}</Text></Pressable>)}
    </View>);
  const Wrap: any = inSheet ? View : ScrollView;
  return (
    <Wrap {...(inSheet ? { style: { gap: 10, paddingVertical: vsp(8) } } : { horizontal: true, showsHorizontalScrollIndicator: false, contentContainerStyle: { gap: 10, paddingVertical: vsp(8) } })}>
      {d.items.map((it, i) => (
        <Pressable key={it.id} onPress={() => go(it)} accessibilityRole="link" accessibilityLabel={`${it.name}: ${label(it)}`}
          style={{ width: inSheet ? undefined : 210, padding: vsp(12), borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            {Tile(it, i, 44)}
            <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{it.name}</Text>{d.showTagline !== false && it.tagline ? <Text style={T.small} numberOfLines={2}>{it.tagline}</Text> : null}</View>
          </View>
          <Text style={{ marginTop: 8, color: linkInk(), fontWeight: '700' }}>{label(it)}</Text>
        </Pressable>))}
    </Wrap>);
}

/** Missing is off here. The page itself stays reachable for one's own earlier orders. */
function OneTapLink() {
  const nav = useNavigation<any>(); const on = useConfig(s => s.cfg.features.oneTapOrders === true && s.cfg.features['glow.oneTapOrders'] === true);   // master + Glow side, as the server
  if (!on) return null;
  return <Pressable onPress={() => nav.navigate('OneTap')} accessibilityRole="button" accessibilityLabel={$t("app.components.OurApps.my_orders_and_rides", "My orders and rides")} style={{ minHeight: 44, justifyContent: 'center' }}>
    <Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.components.OurApps.my_orders_and_rides", "My orders and rides")}</Text></Pressable>;
}

/** R143: price compare, only when its own switch and the OneTap master are on. */
function CompareLink() {
  const nav = useNavigation<any>(); const on = useConfig(s => (s.cfg.features as any).oneTap === true && (s.cfg.features as any).priceCompare === true);
  if (!on) return null;
  return <Pressable onPress={() => nav.navigate('Compare')} accessibilityRole="button" accessibilityLabel={$t("app.components.OurApps.compare_prices", "Compare prices")} style={{ minHeight: 44, justifyContent: 'center' }}>
    <Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.components.OurApps.compare_prices", "Compare prices")}</Text></Pressable>;
}

/** Section in the Home feed (placement home | both). */
export function OurApps() {
  const d = useFamily();
  if (!d || d.placement === 'top') return null;
  return (
    <View style={{ marginTop: 12 }}>
      <Text style={T.h3}>{d.title}</Text>
      {d.subtitle ? <Text style={T.small}>{d.subtitle}</Text> : null}
      <Apps d={d} />
      <OneTapLink />
      <CompareLink />
    </View>);
}

/** Top-bar button (placement top | both) that opens a sheet with the apps. */
export function OurAppsTopButton({ size: size0 = 40 }: { size?: number }) {
  const size = useBtnSize(size0);
  const d = useFamily(); const [open, setOpen] = useState(false);
  if (!d || d.placement === 'home') return null;
  const img = abs(d.top?.imageUrl);
  return (<>
    <Pressable onPress={() => setOpen(true)} accessibilityRole="button" accessibilityLabel={d.top?.label || d.title || 'Our apps'}
      style={({ pressed }) => ({ width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, opacity: pressed ? 0.7 : 1, overflow: 'hidden' })}>
      {img ? <Image source={{ uri: img }} style={{ width: size - 12, height: size - 12, borderRadius: (size - 12) / 4, backgroundColor: C.night }} /> : <Icon name={(d.top?.icon || 'library') as IconName} size={20} color={C.ink} />}
    </Pressable>
    <MoModal visible={open} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
      <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' }} onPress={() => setOpen(false)} accessibilityLabel={$t("app.components.OurApps.close", "Close")} />
      <View accessibilityViewIsModal style={{ backgroundColor: C.bg, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: vsp(20), paddingBottom: vsp(36) }}>
        <Text style={T.h2 ?? T.h3}>{d.title}</Text>
        {d.subtitle ? <Text style={T.small}>{d.subtitle}</Text> : null}
        <Apps d={d} inSheet close={() => setOpen(false)} />
      </View>
    </MoModal>
  </>);
}
