// Round D home switcher (owner 19 Dec): hold the Glow/Hush switch and a sheet rises with every side, each on its own colour
// with the Sun ring. A side shows only while its switch is on (Shop: shop, Lift: lift); nothing new is opened by this sheet.
import { useLowEdge } from '../lib/lowEdge';
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { BrandRing } from './BrandMark';
import { useConfig, useShownLang, t as $t } from '../lib/config';
import { inLang, openNow, type RulesCfg } from '../lib/moduleRules';
import { Fx, useMotion, MoModal } from '../lib/motion';
import { liveSheet } from '../theme/liveSheet';
import { C } from '../theme/tokens';

export type Side = { key: string; name: string; line: string; c: [string, string]; route?: string; needs?: string };
export const SIDES: Side[] = [
  { key: 'social', name: 'Glow', line: 'Posts, clips, stories', c: ['#FF6A4D', '#6A4DFF'] },
  { key: 'chat', name: 'Hush', line: 'Quiet chats and calls', c: ['#6A4DFF', '#22145E'] },
  { key: 'shop', name: 'Shop', line: 'Order from shops near you', c: ['#FFB21E', '#FF6A4D'], route: 'ShopHome', needs: 'shop' },
  { key: 'lift', name: 'Lift', line: 'Rides you share', c: ['#0E1838', '#1638B8'], route: 'LiftGo', needs: 'lift' },
  { key: 'ads', name: 'Ads Manager', line: 'Reach people near you', c: ['#FFB21E', '#0E1838'], route: 'Business', needs: 'adsManagerApp' },
];
/** The sides a person can open now: a side whose switch is off is left out. */
export const sidesOpen = (feats: Record<string, unknown>, rules?: RulesCfg, lang = 'en') => SIDES.filter(s => (!s.needs || feats[s.needs] === true) && openNow(rules?.items?.[s.key]?.hours)).map(s => { const n = inLang(rules?.items?.[s.key]?.name, lang); return n ? { ...s, name: n } : s; });      // moduleRules: the admin's name and open hours

export function ModuleSheet({ open, here, onClose, onPick }: { open: boolean; here: string; onClose: () => void; onPick: (s: Side) => void }) {
  const low = useLowEdge(24); const feats = useConfig(x => (x.cfg.features ?? {}) as Record<string, unknown>); const rules = useConfig(x => (x.cfg as any).moduleRules as RulesCfg | undefined); const lang = useShownLang(); const mo = useMotion('both.glow_hush_switch');
  return <MoModal visible={open} transparent animationType={mo ? 'slide' : 'none'} onRequestClose={onClose}>
    <Pressable style={st.dim} onPress={onClose} accessibilityLabel={$t('app.components.ModuleSheet.close', 'Close')} />
    <View style={[st.sheet, { bottom: low }]} accessibilityRole="menu">
      <Text style={st.title}>{$t('app.components.ModuleSheet.title', 'Switch to')}</Text>
      {sidesOpen(feats, rules, lang).map(s => <Fx key={s.key} on={mo} kind="rise"><Pressable onPress={() => onPick(s)} accessibilityRole="menuitem" accessibilityState={{ selected: s.key === here }} style={st.row}>
        <LinearGradient colors={s.c} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={st.tile}><BrandRing size={26} /></LinearGradient>
        <View style={{ flex: 1 }}><Text style={st.name}>{$t(`app.splash.${s.key === 'social' ? 'glow' : s.key === 'chat' ? 'hush' : s.key}`, s.name)}</Text><Text style={st.line}>{$t(`app.splash.${s.key === 'social' ? 'glow' : s.key === 'chat' ? 'hush' : s.key}_line`, s.line)}</Text></View>
        {s.key === here ? <View style={st.here}><Text style={st.hereT}>{$t('app.components.ModuleSheet.here', 'Here')}</Text></View> : null}
      </Pressable></Fx>)}
    </View>
  </MoModal>;
}
const st = liveSheet(() => StyleSheet.create({
  dim: { flex: 1, backgroundColor: 'rgba(11,16,34,0.6)' },
  sheet: { position: 'absolute', left: 12, right: 12, bottom: 24, backgroundColor: C.surface, borderRadius: 28, padding: vsp(18), maxWidth: 480, alignSelf: 'center', width: '94%' },
  title: { fontSize: vfs(17), fontWeight: '800', color: C.ink, marginBottom: 8 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(8), minHeight: 56 },
  tile: { width: 44, height: 44, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
  name: { fontSize: vfs(15), fontWeight: '800', color: C.ink }, line: { fontSize: vfs(12), color: C.inkSoft },
  here: { backgroundColor: '#2F6BFF', borderRadius: 10, paddingHorizontal: vsp(8), paddingVertical: vsp(3) }, hereT: { color: '#fff', fontSize: vfs(11), fontWeight: '800' },
}));
