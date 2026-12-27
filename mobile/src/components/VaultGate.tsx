// The one vault gate. Gate.tsx puts it around every stack screen; anything that shows a chat without navigating (a split view, a tab) wraps itself in it.
// Before the PIN the screen is not mounted, so nothing is loaded or marked read. If the vault locks later (picker, camera, leaving the app) the screen
// is covered, not unmounted: a draft, a recording or a picked file is kept, and it comes back after the PIN. Nothing under the cover can be seen,
// touched or read aloud; pop-ups and players close themselves through useCovered().
import React, { createContext, useContext, useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { BackHandler, Keyboard, Platform, View, StyleSheet } from 'react-native';
import { CC } from '../chat/theme';
import { chat as chatApi, useChat } from '../chat/useChat';
import { VaultPad, VaultWait, useVault, useVaultView } from '../chat/vault';
import { useConfig, useSwitch } from '../lib/config';
import { inCall } from '../lib/guard';
import { useSession } from '../lib/api';
import { inTextBox, tripleTap } from '../lib/tripleTap';
import { gateFor, texts, vaultChatIn } from '../lib/vaultRules';
import { callIsReal } from '../lib/vaultState';
import { MissingParam } from './RouteGuard';

const Covered = createContext(false);
const Around = createContext<{ screen: string; key: string } | null>(null);
/** True while this screen is covered by the vault pad. */
export const useCovered = () => useContext(Covered);
export const chatOfMessage = (id: string): string | undefined => { const all = useChat.getState().msgs; for (const c of Object.keys(all)) if (all[c]?.some(m => m.id === id)) return c; return undefined; };

const isChat = (id: string) => useChat.getState().convs.some(c => c.id === id);

export function VaultGate({ screen, params, navigation, children }: { screen: string; params?: unknown; navigation?: any; children: React.ReactNode }) {
  const over = useSwitch('commentSheet'); const v = useVaultView(); const outer = useContext(Around); const key = JSON.stringify(texts(params)); const inside = !!outer && outer.screen === screen && outer.key === key;   // the same gate twice: the outer one decides
  const state = inside ? 'show' : gateFor({ ...v, screen, params, chatOfMessage, isChat, callIsReal }); const chat = vaultChatIn(params, v.ids, chatOfMessage);
  const shownFor = useRef<string | null | undefined>(undefined);   // which chat has been shown; another one starts unmounted
  if (state === 'show') shownFor.current = chat;
  const keyed = useRef(''); if (chat) keyed.current = chat;   // un-hiding the open chat must not remount it and lose a draft
  const mounted = state === 'show' || (shownFor.current !== undefined && shownFor.current === chat); const covered = state !== 'show';
  // On the web a covered field could still hold the cursor or be reached with Tab, and Enter would send.
  const box = useRef<any>(null);
  useLayoutEffect(() => { const el = box.current; if (Platform.OS !== 'web' || !el?.toggleAttribute) return; el.toggleAttribute('inert', covered); if (covered) { const a = el.ownerDocument.activeElement; if (a && el.contains(a)) a.blur(); } }, [covered]);
  useEffect(() => { if (covered) Keyboard.dismiss(); }, [covered]);
  const was = useRef(false);   // back from under the cover: what arrived meanwhile was neither loaded nor marked read
  useEffect(() => { if (was.current && !covered && chat && screen === 'ChatRoom') chatApi.resync(chat).then(() => chatApi.openConv(chat)).then(() => chatApi.markRead(chat)).catch(() => {}); was.current = covered; }, [covered, chat, screen]);
  // An RN Modal would sit above the cover and Android's back key belongs to the pad while it is up.
  useEffect(() => { if (!covered) return; const s = BackHandler.addEventListener('hardwareBackPress', () => { if (navigation?.isFocused?.() === false) return false; navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'); return true; }); return () => s.remove(); }, [covered, navigation]);
  // H13: three quick taps on an empty spot hide the vault at once. Asked only when nothing inside took the touch, so buttons and typing never count.
  const tapOn = useConfig(s => (s.cfg.features as any).vaultTap === true); const taps = useRef(tripleTap()).current;
  const hides = tapOn && !inside && !covered && !!v.open && (!!chat || screen === 'HushVault');
  const onTap = (e: any) => {
    if (hides && !inTextBox(e.target) && taps(e.nativeEvent.pageX, e.nativeEvent.pageY) && !inCall()) { useVault.getState().lock(); useSession.getState().setModule('chat'); let n = navigation; while (n?.getParent?.()) n = n.getParent(); n?.reset?.({ index: 0, routes: [{ name: 'ChatMain' }] }); }
    return false;
  };
  const outerCovered = useContext(Covered); const around = useMemo(() => ({ screen, key }), [screen, key]);
  // One structure, covered or not: a different one would make React unmount the screen.
  return (
    <View onStartShouldSetResponder={onTap} style={[st.fill, { backgroundColor: !covered && ((params as any)?.inside || (screen === 'Comments' && over)) ? undefined : CC.bg }]}>{/* shown inside another page: no ground of its own unless it is covered */}
      <View ref={box} style={[st.fill, covered && { opacity: 0 }]} pointerEvents={covered ? 'none' : 'auto'} accessibilityElementsHidden={covered} importantForAccessibility={covered ? 'no-hide-descendants' : 'auto'} aria-hidden={covered}>
        <Around.Provider value={around}><Covered.Provider value={covered || outerCovered}>{mounted ? <React.Fragment key={keyed.current}>{children}</React.Fragment> : null}</Covered.Provider></Around.Provider>
      </View>
      {covered ? <View style={[StyleSheet.absoluteFill, { backgroundColor: CC.bg }]}>
        {state === 'pad' ? <VaultPad navigation={navigation} /> : state === 'gone' ? <MissingParam navigation={navigation} what="Chat" /> : <VaultWait navigation={navigation} />}
      </View> : null}
    </View>
  );
}
const st = liveSheet(() => StyleSheet.create({ fill: { flex: 1 } }));

/** A chat screen is exported only like this, so no route table, tab, split view or second navigator can show it without the gate. */
export function withVault<P extends { route?: any; navigation?: any }>(screen: string, Comp: React.ComponentType<P>): React.ComponentType<P> {
  const V = (p: P) => <VaultGate screen={screen} params={p.route?.params} navigation={p.navigation}><Comp {...p} /></VaultGate>;
  V.displayName = `Vault(${screen})`;
  return V;
}
