// Hidden Vault (Hush): chats you move here disappear from every list and open only behind a separate PIN.
// A decoy PIN opens an empty vault. The vault locks again whenever the app leaves the foreground.
// The PIN never leaves the device: only a salted SHA-512 hash is kept (SecureStore on phones).
// Admin switch: features.hiddenVault.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, AppState, Platform } from 'react-native';
import { create } from 'zustand';
import * as SecureStore from 'expo-secure-store';
import * as LocalAuthentication from 'expo-local-authentication';
import nacl from 'tweetnacl';
import { decodeUTF8, encodeBase64 } from 'tweetnacl-util';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { CScreen, CHeader, CCard, CBtn, ct } from './ui';
import { useChat } from './useChat';
import { useFeature } from '../lib/config';
import { call, online } from '../lib/api';

const KEY = 'vibeloop.vault.v1';
type Saved = { salt: string; pin: string; decoy?: string; ids: string[] };
const store = {
  get: async (): Promise<Saved | null> => { const raw = Platform.OS === 'web' ? (globalThis as any).localStorage?.getItem(KEY) : await SecureStore.getItemAsync(KEY); return raw ? JSON.parse(raw) : null; },
  set: async (v: Saved) => { const raw = JSON.stringify(v); if (Platform.OS === 'web') (globalThis as any).localStorage?.setItem(KEY, raw); else await SecureStore.setItemAsync(KEY, raw); },
};
const hash = (salt: string, pin: string) => encodeBase64(nacl.hash(decodeUTF8(`${salt}:${pin}`)));

type Vault = { ready: boolean; saved: Saved | null; open: 'real' | 'decoy' | null;
  load: () => Promise<void>; setPins: (pin: string, decoy?: string) => Promise<void>; unlock: (pin: string) => boolean; lock: () => void;
  hide: (id: string) => Promise<void>; unhide: (id: string) => Promise<void>; reset: () => Promise<void> };
/** Tell the server to leave this chat's name and text out of notifications. Never blocks the vault itself; retried at the next load. */
const marked = new Set<string>(), busy = new Set<string>();
function mark(id: string, on: boolean) {
  if (!online() || busy.has(id)) return; busy.add(id);
  call('PATCH', `/conv/${id}`, { vault: on }).then(() => { on ? marked.add(id) : marked.delete(id); })
    .catch(e => { if (e?.status === 404 || e?.status === 403) marked.add(id); })   // not a chat of this account: don't ask again
    .finally(() => { busy.delete(id); const now = useVault.getState().saved?.ids.includes(id) ?? false; if (now !== on) mark(id, now); });   // moved again meanwhile
}

export const useVault = create<Vault>((set, get) => ({
  ready: false, saved: null, open: null,
  load: async () => { if (!get().ready) set({ saved: await store.get().catch(() => null), ready: true }); for (const id of get().saved?.ids ?? []) if (!marked.has(id)) mark(id, true); },
  setPins: async (pin, decoy) => { const salt = encodeBase64(nacl.randomBytes(16)); const ids = get().saved?.ids ?? [];
    const v: Saved = { salt, pin: hash(salt, pin), decoy: decoy ? hash(salt, decoy) : undefined, ids }; await store.set(v); set({ saved: v, open: 'real' }); },
  unlock: pin => { const s = get().saved; if (!s) return false; const h = hash(s.salt, pin);
    if (h === s.pin) { set({ open: 'real' }); return true; } if (s.decoy && h === s.decoy) { set({ open: 'decoy' }); return true; } return false; },
  lock: () => set({ open: null }),
  hide: async id => { const s = get().saved; if (!s) throw new Error('Set a Vault PIN first'); const v = { ...s, ids: [...new Set([...s.ids, id])] }; await store.set(v); set({ saved: v }); mark(id, true); },
  reset: async () => { const was = get().saved?.ids ?? []; if (Platform.OS === 'web') (globalThis as any).localStorage?.removeItem(KEY); else await SecureStore.deleteItemAsync(KEY); set({ saved: null, open: null }); was.forEach(id => mark(id, false)); },
  unhide: async id => { const s = get().saved; if (!s) return; const v = { ...s, ids: s.ids.filter(x => x !== id) }; await store.set(v); set({ saved: v }); mark(id, false); },
}));
AppState.addEventListener('change', st => { if (st !== 'active') useVault.getState().lock(); });  // panic-safe: leaving the app locks the vault

/** Conversation ids hidden from normal lists (empty when the admin switch is off). */
export function useVaultIds(): string[] {
  const on = useFeature('hiddenVault'); const ids = useVault(s => s.saved?.ids); const load = useVault(s => s.load);
  useEffect(() => { load(); }, []);
  return on ? ids ?? [] : [];
}

/** For counts: null until the list has been read from the device, so a hidden chat can't show in a number meanwhile. */
export function useVaultForCounts(): string[] | null {
  const on = useFeature('hiddenVault'); const ready = useVault(s => s.ready); const ids = useVault(s => s.saved?.ids); const load = useVault(s => s.load);
  useEffect(() => { load(); }, []);
  return !on ? NONE : ready ? ids ?? NONE : null;
}
const NONE: string[] = [];

function PinPad({ title, sub, onDone }: { title: string; sub: string; onDone: (pin: string) => void }) {
  const [pin, setPin] = useState('');
  const press = (d: string) => { const p = (pin + d).slice(0, 6); setPin(p); if (p.length === 6) { onDone(p); setTimeout(() => setPin(''), 150); } };
  return (
    <CCard style={{ alignItems: 'center', gap: 14 }}>
      <ChatIcon name="lock" size={30} color={CC.teal} />
      <Text style={ct.h3}>{title}</Text><Text style={[ct.small, { textAlign: 'center' }]}>{sub}</Text>
      <View style={{ flexDirection: 'row', gap: 10 }}>{[0, 1, 2, 3, 4, 5].map(i => <View key={i} style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: i < pin.length ? CC.teal : CC.line }} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', width: 252, gap: 12, justifyContent: 'center' }}>
        {['1', '2', '3', '4', '5', '6', '7', '8', '9', '', '0', '⌫'].map((d, i) => d === '' ? <View key={i} style={{ width: 72, height: 56 }} /> : (
          <Pressable accessibilityRole="button" key={i} onPress={() => (d === '⌫' ? setPin(pin.slice(0, -1)) : press(d))} accessibilityLabel={d === '⌫' ? 'Delete digit' : `Digit ${d}`}
            style={({ pressed }) => ({ width: 72, height: 56, borderRadius: 18, backgroundColor: pressed ? CC.tealSoft : CC.bg, alignItems: 'center', justifyContent: 'center' })}>
            <Text style={{ fontSize: 22, fontWeight: '700', color: CC.ink }}>{d}</Text></Pressable>))}
      </View>
    </CCard>
  );
}

export function HushVault({ navigation }: any) {
  const on = useFeature('hiddenVault'); const v = useVault(); const convs = useChat(s => s.convs);
  const [step, setStep] = useState<'pin' | 'decoy' | null>(null); const [first, setFirst] = useState(''); const [err, setErr] = useState('');
  useEffect(() => { v.load(); }, []);
  if (!on) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{$t("app.chat.vault.hidden_vault_is_switched_off", "Hidden Vault is switched off.")}</Text></CScreen>;
  if (!v.ready) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{$t("app.chat.vault.loading", "Loading…")}</Text></CScreen>;
  if (!v.saved || step) return (
    <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} sub={$t("app.chat.vault.set_up_your_secret_space", "Set up your secret space")} />
      {step !== 'decoy' ? <PinPad title={first ? 'Repeat your Vault PIN' : 'Choose a 6-digit Vault PIN'} sub={$t("app.chat.vault.separate_from_your_phone_lock_we_can_t_r", "Separate from your phone lock. We can't recover it — if you forget it, resetting the vault moves its chats back to your list.")} onDone={p => {
          if (!first) { setFirst(p); setErr(''); return; } if (p !== first) { setFirst(''); setErr("PINs didn't match — start again"); return; } setStep('decoy'); }} />
        : <PinPad title={$t("app.chat.vault.optional_a_decoy_pin", "Optional: a decoy PIN")} sub={$t("app.chat.vault.typing_this_pin_opens_an_empty_vault_use", "Typing this PIN opens an empty vault. Use a different 6 digits, or skip.")} onDone={d => {
          if (d === first) { setErr('The decoy must differ from your real PIN'); return; } v.setPins(first, d).then(() => { setStep(null); setFirst(''); }); }} />}
      {step === 'decoy' ? <CBtn kind="ghost" title={$t("app.chat.vault.skip_decoy_pin", "Skip decoy PIN")} style={{ marginTop: 12 }} onPress={() => v.setPins(first).then(() => { setStep(null); setFirst(''); })} /> : null}
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
    </CScreen>);
  if (!v.open) return (
    <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} />
      <PinPad title={$t("app.chat.vault.enter_vault_pin", "Enter Vault PIN")} sub={$t("app.chat.vault.the_vault_locks_again_when_you_leave_the", "The vault locks again when you leave the app.")} onDone={p => setErr(v.unlock(p) ? '' : 'Wrong PIN')} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <CBtn kind="ghost" title={$t("app.chat.vault.forgot_pin_reset_vault", "Forgot PIN? Reset vault")} style={{ marginTop: 12 }} onPress={async () => {
        // Reset un-hides the chats, so it needs the phone owner's own unlock (fingerprint / face / device PIN) first.
        if (Platform.OS !== 'web') { const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Confirm it’s you to reset the vault' }).catch(() => ({ success: false }));
          if (!r.success) return setErr('Phone unlock is needed to reset the vault'); }
        await v.reset(); }} />
    </CScreen>);
  const list = v.open === 'decoy' ? [] : convs.filter(c => v.saved!.ids.includes(c.id));
  return (
    <CScreen>
      <CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} sub={`${list.length} hidden chat${list.length === 1 ? '' : 's'}`} right={<CBtn small kind="ghost" title={$t("app.chat.vault.lock", "Lock")} onPress={() => { v.lock(); navigation.goBack(); }} />} />
      {list.map(c => (
        <Pressable key={c.id} onLongPress={() => v.unhide(c.id)} delayLongPress={450} accessibilityHint={$t("app.chat.vault.long_press_to_move_back_to_your_chats", "Long-press to move back to your chats")}>
          <CCard onPress={() => navigation.navigate('ChatRoom', { id: c.id })} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3} numberOfLines={1}>{c.title}</Text><Text style={ct.small}>{$t("app.chat.vault.long_press_to_move_back", "Long-press to move back")}</Text></View>
          </CCard></Pressable>))}
      {!list.length ? <CCard style={{ alignItems: 'center', gap: 6 }}><ChatIcon name="ghost" size={34} color={CC.inkSoft} /><Text style={ct.h3}>{$t("app.chat.vault.nothing_here", "Nothing here")}</Text>
        <Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.vault.long_press_any_chat_in_hush_and_choose_m", "Long-press any chat in Hush and choose “Move to Vault”.")}</Text></CCard> : null}
    </CScreen>
  );
}
