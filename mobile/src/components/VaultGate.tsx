// The one vault gate. Gate.tsx puts it around every stack screen; anything that shows a chat without navigating (a split view, a tab) wraps itself in it.
// Before the PIN the screen is not mounted, so nothing is loaded or marked read. If the vault locks later (picker, camera, leaving the app) the screen
// is covered, not unmounted: a draft, a recording or a picked file is kept, and it comes back after the PIN. Nothing under the cover can be seen,
// touched or read aloud; pop-ups and players close themselves through useCovered().
import React, { createContext, useContext, useEffect, useRef } from 'react';
import { BackHandler, Keyboard, View, StyleSheet } from 'react-native';
import { CC } from '../chat/theme';
import { chat as chatApi, useChat } from '../chat/useChat';
import { VaultPad, VaultWait, useVaultView } from '../chat/vault';
import { gateFor, vaultChatIn } from '../lib/vaultRules';
import { MissingParam } from './RouteGuard';

const Covered = createContext(false);
/** True while this screen is covered by the vault pad. */
export const useCovered = () => useContext(Covered);
export const chatOfMessage = (id: string): string | undefined => { const all = useChat.getState().msgs; for (const c of Object.keys(all)) if (all[c]?.some(m => m.id === id)) return c; return undefined; };

const isChat = (id: string) => useChat.getState().convs.some(c => c.id === id);

export function VaultGate({ screen, params, navigation, children }: { screen: string; params?: unknown; navigation?: any; children: React.ReactNode }) {
  const v = useVaultView(); const state = gateFor({ ...v, screen, params, chatOfMessage, isChat }); const chat = vaultChatIn(params, v.ids, chatOfMessage);
  const shownFor = useRef<string | null | undefined>(undefined);   // which chat has been shown; another one starts unmounted
  if (state === 'show') shownFor.current = chat;
  const mounted = state === 'show' || (shownFor.current !== undefined && shownFor.current === chat); const covered = state !== 'show';
  useEffect(() => { if (covered) Keyboard.dismiss(); }, [covered]);
  const was = useRef(false);   // back from under the cover: what arrived meanwhile was neither loaded nor marked read
  useEffect(() => { if (was.current && !covered && chat && screen === 'ChatRoom') chatApi.openConv(chat).then(() => chatApi.markRead(chat)).catch(() => {}); was.current = covered; }, [covered, chat, screen]);
  // An RN Modal would sit above the cover and Android's back key belongs to the pad while it is up.
  useEffect(() => { if (!covered) return; const s = BackHandler.addEventListener('hardwareBackPress', () => { if (navigation?.isFocused?.() === false) return false; navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'); return true; }); return () => s.remove(); }, [covered, navigation]);
  // One structure, covered or not: a different one would make React unmount the screen.
  return (
    <View style={[st.fill, { backgroundColor: CC.bg }]}>
      <View style={[st.fill, covered && { opacity: 0 }]} pointerEvents={covered ? 'none' : 'auto'} accessibilityElementsHidden={covered} importantForAccessibility={covered ? 'no-hide-descendants' : 'auto'} aria-hidden={covered}>
        <Covered.Provider value={covered}>{mounted ? <React.Fragment key={chat ?? ''}>{children}</React.Fragment> : null}</Covered.Provider>
      </View>
      {covered ? <View style={[StyleSheet.absoluteFill, { backgroundColor: CC.bg }]}>
        {state === 'pad' ? <VaultPad navigation={navigation} /> : state === 'gone' ? <MissingParam navigation={navigation} what="Chat" /> : <VaultWait navigation={navigation} />}
      </View> : null}
    </View>
  );
}
const st = StyleSheet.create({ fill: { flex: 1 } });
