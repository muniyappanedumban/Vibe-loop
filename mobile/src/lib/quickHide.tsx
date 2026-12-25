// Hide at once (features.quickHide, OFF, and each person's own choice on this phone): two fingers, three quick taps anywhere. The page is left for the home page, the hidden
// vault locks, and the app is covered until it is opened again with the app lock, or the phone's own unlock when it has one. Nothing is deleted and nothing is sent.
import { t as $t } from './config';
import React, { useRef, useState } from 'react';
import { GestureResponderEvent, Platform, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { Btn, ToggleRow } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { deviceCanLock, useAppLock } from './appLock';
import { t as $t, useSwitch } from './config';
import { tap } from './quickHideRules';

const KEY = 'vl.quickHide';
const useHide = create<{ on: boolean; covered: boolean }>(() => ({ on: false, covered: false }));
AsyncStorage.getItem(KEY).then(v => useHide.setState({ on: v === '1' })).catch(() => {});
let home = () => {};
export function hideNow() {
  try { require('../chat/vault').useVault.getState().lock(); } catch { /* not loaded: nothing open */ }
  if (useAppLock.getState().on && Platform.OS !== 'web') useAppLock.setState({ locked: true }); else useHide.setState({ covered: true });
  home();
}
/** Round the whole app: it only watches the fingers, every touch still goes where it went. */
export function QuickHide({ children, goHome }: { children: React.ReactNode; goHome: () => void }) {
  const on = useSwitch('quickHide'), mine = useHide(s => s.on); const times = useRef<number[]>([]); home = goHome;
  const seen = (e: GestureResponderEvent) => { if (!on || !mine || e.nativeEvent.touches.length !== 2) return; const r = tap(times.current, Date.now()); times.current = r.times; if (r.hide) hideNow(); };
  return <View style={{ flex: 1 }} onTouchStart={seen}>{children}</View>;
}
export function QuickHideCover() {
  const covered = useHide(s => s.covered); const [no, setNo] = useState(''); if (!covered) return null;
  const open = async () => { if ((await deviceCanLock()) && !(await useAppLock.getState().unlock().catch(() => false))) return setNo($t('app.quickHide.no', 'Not unlocked')); setNo(''); useHide.setState({ covered: false }); };
  return <View accessibilityViewIsModal style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center', gap: S.md, padding: S.lg }}>
    <Text style={T.h2} accessibilityRole="header">{$t("app.lib.quickHide.loopvib", "LoopVib")}</Text><Btn title={$t('app.quickHide.open', 'Open')} onPress={open} />{no ? <Text style={T.small} accessibilityLiveRegion="polite">{no}</Text> : null}</View>;
}
/** In Security: the person's own on and off, and a button for who can't do the taps. */
export function QuickHideRow() {
  const on = useSwitch('quickHide'), mine = useHide(s => s.on); if (!on) return null;
  return <><ToggleRow label={$t('app.quickHide.title', 'Hide at once')} value={mine} onChange={v => { useHide.setState({ on: v }); AsyncStorage.setItem(KEY, v ? '1' : '0').catch(() => {}); }} /><Text style={T.small}>{$t('app.quickHide.sub', 'Tap three times quickly with two fingers. The app covers itself and locks.')}</Text>
    {mine ? <Btn small kind="ghost" icon="lock" title={$t('app.quickHide.now', 'Hide now')} onPress={hideNow} /> : null}</>;
}
