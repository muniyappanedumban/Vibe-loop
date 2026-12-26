// Vibe Tap (EM-14-008): up to 5 quick-action shortcuts on Home, chosen by you (Settings → Quick taps). Saved in your
// account settings (PUT /settings quickTaps), so they follow you to other devices. Only routes from this list are allowed.
import { recallDoor } from '../lib/oneDoor';
import { sayWith } from '../lib/sayWith';
import { vsp, TAP44 } from '../theme/tokens';
import { pageOpen } from '../lib/openDoor';
import { pageSideOpen } from '../lib/sides';
import { t as $t, useConfig } from '../lib/config';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Card, Chip } from './UI';
import { Icon } from './Icon';
import { useSkyline } from '../theme/skylineHooks';
import { Lx, skyName } from '../lib/lexicon';
import { useStore } from '../store/useStore';

export const TAPS: { key: string; label: string; icon: any; route: string; params?: any }[] = [
  { key: 'drop', label: 'New post', icon: 'image', route: 'NewPost' },
  { key: 'blink', label: 'New Blink', icon: 'spark', route: 'NewPost', params: { mode: 'story' } },
  { key: 'photo', label: 'Quick photo', icon: 'camera', route: 'NewPost', params: { camera: true } },
  { key: 'voice', label: 'Quick voice', icon: 'mic', route: 'Audio' },
  { key: 'search', label: 'Seek', icon: 'search', route: 'Search' },
  { key: 'saved', label: 'Save Stack', icon: 'bookmark', route: 'Saved' },
  { key: 'recall', label: 'Recall', icon: 'clock', route: 'Recall' },
  { key: 'studio', label: 'Studio', icon: 'palette', route: 'StudioHub' },
  { key: 'live', label: 'Live', icon: 'live', route: 'Live' },
  { key: 'kiosk', label: 'Kiosk', icon: 'shop', route: 'Stash' },
  { key: 'prefs', label: 'Stream prefs', icon: 'spark', route: 'FeedPrefs' },
  { key: 'insights', label: 'Insights', icon: 'chart', route: 'CreatorInsights' },
  // roadmap M94 quick shortcuts: a note (Notes & plans, only while it is on) and the privacy settings in one tap
  { key: 'note', label: 'Quick note', icon: 'calendar', route: 'MyPlans' },
  { key: 'privacy', label: 'Privacy', icon: 'shield', route: 'Settings', params: { section: 'privacy' } },
];
const DEFAULT = ['drop', 'search', 'saved', 'studio'];
const MAX = 5;
/** A shortcut is offered, and takes one of the five places, only while its page is open to this person (Live and Kiosk could be picked while switched off and never showed; Z2: the shop only where buying is open). */
const useOpenTap = () => { const cfg = useConfig(c => c.cfg); return (t: { key: string; route: string }) => (t.key !== 'note' || (cfg.features as any).myPlans === true) && pageOpen(cfg as any, t.route); };
export const useQuickTaps = () => { const v = useStore(s => (s.settings as any).quickTaps) as string[] | undefined; const open = useOpenTap();
  return (Array.isArray(v) ? v : DEFAULT).filter(k => TAPS.some(t => t.key === k && open(t))).slice(0, MAX); };   // a note needs Notes & plans on

export function QuickTapBar({ navigation }: { navigation: any }) {
  const sky = useConfig(c => (c.cfg.features as any).skyline === true); const glass = useSkyline('glow')?.glass; const keys = useQuickTaps(); if (!keys.length) return null;
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingBottom: S.sm }} accessibilityLabel={$t("app.components.QuickTaps.quick_taps", "Quick taps")}>
      {keys.map(k => { const t = TAPS.find(x => x.key === k)!; return (
        <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} key={k} onPress={() => (t.key === 'recall' ? navigation.navigate(...recallDoor(useConfig.getState().cfg.features)) : navigation.navigate(t.route, t.params))} accessibilityRole="button" accessibilityLabel={sky ? skyName(t.label) : t.label}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: vsp(12), paddingVertical: vsp(8), borderRadius: 999, backgroundColor: glass ? glass.fill : C.surface, borderWidth: 1, borderColor: glass ? glass.line : C.line }}>
          <Icon name={t.icon} size={15} color={C.violet} /><Text style={[T.small, { color: C.ink, fontWeight: '600' }]}><Lx s={t.label} /></Text>{/* APK 215: a label drawn as bare text skipped the plain-names list (Seek, Save Stack) */}
        </Pressable>); })}
      <Pressable onPress={() => navigation.navigate('SettingsHub')} accessibilityRole="button" accessibilityLabel={$t("app.components.QuickTaps.edit_quick_taps", "Edit quick taps")} hitSlop={6} style={[TAP44, { paddingHorizontal: vsp(12), paddingVertical: vsp(8) }]}><Icon name="more" size={18} color={C.inkSoft} /></Pressable>
    </View>
  );
}

export function QuickTapEditor() {
  const keys = useQuickTaps(); const setSetting = useStore(s => s.setSetting); const open = useOpenTap();
  const toggle = (k: string) => { const next = keys.includes(k) ? keys.filter(x => x !== k) : keys.length >= MAX ? keys : [...keys, k]; setSetting('quickTaps' as any, next as any); };
  if (!pageSideOpen('glow')) return null;      // quick taps sit on Glow's Home
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t("app.components.QuickTaps.quick_taps", "Quick taps")}</Text>
      <Text style={[T.small, { marginTop: 2, marginBottom: 10 }]}>{sayWith($t('app.components.QuickTaps.up_to_x', "Up to {x} shortcuts on your Home. Tap to add or remove; they show in the order you pick."), MAX)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{TAPS.filter(open).map(t => <Chip key={t.key} label={t.label} active={keys.includes(t.key)} onPress={() => toggle(t.key)} />)}</View>
    </Card>
  );
}
