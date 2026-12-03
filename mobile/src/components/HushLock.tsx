// Lock Hush: one gate for the Hush tabs, every Hush screen a notification or link can open, and Hush messages shown in Glow. Rules: lib/hushLockRules.ts.
// Unlocked once, it stays open until the last of them is left.
import React, { useEffect } from 'react';
import { ActivityIndicator, View } from 'react-native';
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
function Inner({ children }: { children: React.ReactNode }) {
  const id = useSession(s => s.activeId), st = useLock(), set = useHushPrefs(s => (s.loaded ? s.prefs.chatLock : null));
  useEffect(() => { if (id) read(id); }, [id]);
  useEffect(() => { held++; return () => { held--; setTimeout(() => { if (!held) useLock.setState({ unlocked: false }); }, 0); }; }, []);
  const state = !id ? 'open' : lockState(st.of === id ? { ...st, set } : { ...NEW, set });
  useEffect(() => { if (id && staysOpen(set) && !useLock.getState().unlocked && useLock.getState().of === id) useLock.setState({ unlocked: true }); }, [id, set, st.of]);   // switching the lock on doesn't lock the person out of the screen they are on
  if (state === 'wait') return <View style={{ flex: 1, backgroundColor: CC.bg, justifyContent: 'center' }}><ActivityIndicator color={CC.teal} /></View>;
  return state === 'ask' ? <LockGate title="Hush" onOpen={() => useLock.setState({ unlocked: true })} /> : <>{children}</>;
}
/** screen: a stack screen's name, asked by its rule. Without it the children are always Hush. */
export function HushLock({ screen, params, children }: { screen?: string; params?: unknown; children: React.ReactNode }) {
  return screen === undefined || lockCovers(screen, params) ? <Inner>{children}</Inner> : <>{children}</>;
}
