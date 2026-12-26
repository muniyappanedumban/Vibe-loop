// Lock Hush: one gate for the Hush tabs, every Hush screen a notification or link can open, and Hush messages shown in Glow. Rules: lib/hushLockRules.ts.
// Unlocked once, it stays open until the last of them is left.
import React, { useEffect } from 'react';
import { ActivityIndicator, Platform, View } from 'react-native';
import * as LocalAuthentication from 'expo-local-authentication';
import { t as $t } from '../lib/config';
import { CBtn } from '../chat/ui';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { LockGate } from '../chat/screens/Chats';
import { useHushPrefs } from '../chat/hushPrefs';
import { CC } from '../chat/theme';
import { onForgetAccount, useSession } from '../lib/api';
import { onLeave } from '../lib/accountScope';
import { lockCovers, lockState, staysOpen } from '../lib/hushLockRules';

const KEY = (id: string) => `vl.hushLock.${id}`;
type S = { of: string | null; saved: boolean | null | undefined; tried: boolean; unlocked: boolean };
const NEW: S = { of: null, saved: undefined, tried: false, unlocked: false };
const useLock = create<S>()(() => NEW);
onLeave(() => useLock.setState(NEW)); onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
useHushPrefs.subscribe(s => { const id = useSession.getState().activeId; if (s.loaded && id) AsyncStorage.setItem(KEY(id), s.prefs.chatLock ? '1' : '0').catch(() => {}); });
function read(id: string) {
  if (useLock.getState().of === id) return;
  useLock.setState({ ...NEW, of: id }); const mine = () => useLock.getState().of === id;
  AsyncStorage.getItem(KEY(id)).catch(() => null).then(v => { if (mine()) useLock.setState({ saved: v === null ? null : v !== '0' }); });
  useHushPrefs.getState().load().finally(() => { if (mine()) useLock.setState({ tried: true }); });
}
let held = 0;
/** The phone's own unlock; a phone without one can't enforce the lock (the same rule as LockGate). */
async function unlock() {
  const can = Platform.OS !== 'web' && (await LocalAuthentication.hasHardwareAsync()) && (await LocalAuthentication.isEnrolledAsync());
  if (!can || (await LocalAuthentication.authenticateAsync({ promptMessage: 'Unlock Hush' })).success) useLock.setState({ unlocked: true });
}
function Inner({ children, inline }: { inline?: boolean; children: React.ReactNode }) {
  const id = useSession(s => s.activeId), st = useLock(), set = useHushPrefs(s => (s.loaded ? s.prefs.chatLock : null));
  useEffect(() => { if (id) read(id); }, [id]);
  useEffect(() => { held++; return () => { held--; setTimeout(() => { if (!held) useLock.setState({ unlocked: false }); }, 0); }; }, []);
  const state = !id ? 'open' : lockState(st.of === id ? { ...st, set } : { ...NEW, set });
  useEffect(() => { if (id && staysOpen(set) && !useLock.getState().unlocked && useLock.getState().of === id) useLock.setState({ unlocked: true }); }, [id, set, st.of]);   // switching the lock on doesn't lock the person out of the screen they are on
  if (inline && state !== 'open') return <CBtn small kind="ghost" icon="lock" disabled={state === 'wait'} title={$t("app.components.HushLock.unlock_hush_to_see_your_chats", "Unlock Hush to see your chats")} onPress={() => { unlock().catch(() => {}); }} />;
  if (state === 'wait') return <View style={{ flex: 1, backgroundColor: CC.bg, justifyContent: 'center' }}><ActivityIndicator color={CC.teal} /></View>;
  return state === 'ask' ? <LockGate title={$t("app.components.HushLock.hush", "Hush")} onOpen={() => useLock.setState({ unlocked: true })} /> : <>{children}</>;
}
/** A list of chats inside a Glow page: a button stands in its place until Hush is unlocked. */
export const HushLockInline = ({ children }: { children: React.ReactNode }) => <Inner inline>{children}</Inner>;
/** Hush may be used from Glow without asking. Not known counts as locked. */
export async function hushIsOpen(): Promise<boolean> {
  const id = useSession.getState().activeId; if (!id) return false;
  read(id); if (!useHushPrefs.getState().loaded) await useHushPrefs.getState().load().catch(() => {});
  const st = useLock.getState(), p = useHushPrefs.getState();
  return useSession.getState().activeId === id && st.of === id && lockState({ ...st, set: p.loaded ? p.prefs.chatLock : null }) === 'open';
}
/** screen: a stack screen's name, asked by its rule. Without it the children are always Hush. */
export function HushLock({ screen, params, children }: { screen?: string; params?: unknown; children: React.ReactNode }) {
  return screen === undefined || lockCovers(screen, params) ? <Inner>{children}</Inner> : <>{children}</>;
}
