// Hidden Vault (Hush): chats you move here leave every list, and every screen that would open one asks the vault PIN first (lib/vaultRules, VaultGate in
// components/Gate). On this phone only: the list is kept on the phone, so another phone, the web and our server know nothing of it.
// A decoy PIN opens an empty vault. The vault locks again whenever the app leaves the foreground.
// The PIN never leaves the device: only a salted SHA-512 hash is kept (SecureStore on phones).
// Admin switch: features.hiddenVault.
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
import { feature, useFeature } from '../lib/config';
import { useSession } from '../lib/api';
import { setVaultAnswer } from '../lib/vaultState';
import { EMPTY, accountKey, hiddenIds, mayLoad, pickSaved, shownChat, type Open, type Saved } from '../lib/vaultRules';

const OLD_KEY = 'vibeloop.vault.v1';   // one list for every account on the phone; only read now, never written or deleted
const raw = {
  get: async (k: string): Promise<Saved | null> => { const v = Platform.OS === 'web' ? (globalThis as any).localStorage?.getItem(k) : await SecureStore.getItemAsync(k); return v ? JSON.parse(v) : null; },
  set: async (k: string, v: Saved) => { const t = JSON.stringify(v); if (Platform.OS === 'web') (globalThis as any).localStorage?.setItem(k, t); else await SecureStore.setItemAsync(k, t); },
};
const hash = (salt: string, pin: string) => encodeBase64(nacl.hash(decodeUTF8(`${salt}:${pin}`)));

type Vault = { ready: boolean; error: boolean; account: string | null; own: Saved | null; old: Saved | null; saved: Saved | null; open: Open;
  load: () => Promise<void>; setPins: (pin: string, decoy?: string) => Promise<void>; unlock: (pin: string) => boolean; lock: () => void;
  hide: (id: string) => Promise<void>; unhide: (id: string) => Promise<void>; reset: () => Promise<void> };
const me = () => useSession.getState().activeId;
const chats = () => { const s = useChat.getState(); return s.ready ? s.convs.map(c => c.id) : null; };
export const useVault = create<Vault>((set, get) => {
  /** Saved first, shown after: a write that fails changes nothing. */
  const write = async (v: Saved, more: Partial<Vault> = {}) => { const a = get().account; if (a !== me()) throw new Error('Account changed. Try again.'); await raw.set(accountKey(a), v); set({ own: v, saved: pickSaved(v, get().old, chats()), ...more }); };
  let loading: Promise<void> | null = null;
  return {
    ready: false, error: false, account: null, own: null, old: null, saved: null, open: null,
    load: () => {
      const a = me();
      if (get().ready && get().account === a) return Promise.resolve();
      if (loading) return loading;
      set({ ready: false, open: null, account: a, own: null, saved: null });
      return (loading = (async () => {
        try {
          const [own, old] = await Promise.all([raw.get(accountKey(a)), raw.get(OLD_KEY)]);
          if (a === me()) set({ own, old, saved: pickSaved(own, old, chats()), ready: true, error: false });
        } catch { set({ error: true }); }   // unreadable is not "no vault": stay closed, keep the list, try again
        finally { loading = null; if (a !== me()) get().load(); }   // the account changed while reading
      })());
    },
    setPins: async (pin, decoy) => { if (!get().ready) throw new Error('The vault is not ready yet'); const salt = encodeBase64(nacl.randomBytes(16)); const ids = hiddenIds(get().own, get().old);
      await write({ salt, pin: hash(salt, pin), decoy: decoy ? hash(salt, decoy) : undefined, ids }, { open: 'real' }); },
    unlock: pin => { const s = get().saved; if (!s?.pin) return false; const h = hash(s.salt, pin);
      if (h === s.pin) { set({ open: 'real' }); return true; } if (s.decoy && h === s.decoy) { set({ open: 'decoy' }); return true; } return false; },
    lock: () => { if (get().open) set({ open: null }); },
    hide: async id => { const s = get().saved; if (!get().ready || !s?.pin) throw new Error('Set a Vault PIN first'); await write({ ...s, ids: [...new Set([...hiddenIds(get().own, get().old), id])] }); },
    unhide: async id => { const s = get().saved; if (!s) return; await write({ ...s, ids: hiddenIds(get().own, get().old).filter(x => x !== id) }); },
    reset: () => write({ ...EMPTY }, { open: null }),
  };
});
AppState.addEventListener('change', st => { if (st !== 'active') useVault.getState().lock(); else useVault.getState().load(); });  // panic-safe: leaving the app locks the vault
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) useVault.getState().load(); });
useChat.subscribe((s, p) => { if (s.ready && s.convs !== p.convs) { const v = useVault.getState(); if (v.ready) { const saved = pickSaved(v.own, v.old, s.convs.map(c => c.id)); if (saved !== v.saved) useVault.setState({ saved }); } } });

/** Everything a rule needs, in one object. */
export const vaultNow = () => { const v = useVault.getState(); return { on: feature('hiddenVault'), ready: v.ready && v.account === me(), ids: hiddenIds(v.own, v.old), open: v.open }; };
setVaultAnswer(id => mayLoad(vaultNow(), id));
useVault.getState().load();
export function useVaultView() {
  const on = useFeature('hiddenVault'); const v = useVault(); const id = useSession(s => s.activeId);
  useEffect(() => { v.load(); }, [id]);
  return { on, ready: v.ready && v.account === id, ids: hiddenIds(v.own, v.old), open: v.open };
}
/** For every list outside the vault: keep only what may be shown there. */
export function useShown(): (id: string | null | undefined) => boolean { const v = useVaultView(); return id => shownChat(v, id); }

/** Conversation ids hidden from normal lists (empty when the admin switch is off). */
export function useVaultIds(): string[] { const v = useVaultView(); return v.on ? v.ids : NONE; }
/** For counts: null until the list has been read from the device, so a hidden chat can't show in a number meanwhile. */
export function useVaultForCounts(): string[] | null { const v = useVaultView(); return !v.on ? NONE : v.ready ? v.ids : null; }
const NONE: string[] = [];

/** Asks the PIN in front of a chat. The real PIN opens it; the decoy makes it look missing. */
export function VaultPad({ navigation }: { navigation?: any }) {
  const v = useVault(); const [err, setErr] = useState('');
  return (
    <CScreen><CHeader title="Hush" />
      <PinPad title="Enter Vault PIN" sub="The vault locks again when you leave the app." onDone={p => setErr(v.unlock(p) ? '' : 'Wrong PIN')} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <CBtn kind="ghost" title="Go back" style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} />
    </CScreen>);
}

/** While the list is being read, or when this phone can't read it. Says nothing about whether the chat is in a vault. */
export function VaultWait({ navigation }: { navigation?: any }) {
  const v = useVault();
  return <CScreen><CHeader title="Hush" /><Text style={ct.small}>{v.error ? 'This phone’s secure storage couldn’t be read, so chats stay closed. Nothing was changed.' : 'Loading…'}</Text>
    {v.error ? <CBtn kind="ghost" title="Try again" style={{ marginTop: 12 }} onPress={() => v.load()} /> : null}
    <CBtn kind="ghost" title="Go back" style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} /></CScreen>;
}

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
  if (!on) return <CScreen><CHeader title="Hidden Vault" /><Text style={ct.small}>Hidden Vault is switched off.</Text></CScreen>;
  if (!v.ready) return <CScreen><CHeader title="Hidden Vault" /><Text style={ct.small}>{v.error ? 'Your vault couldn’t be read from this phone. It stays closed; nothing was changed.' : 'Loading…'}</Text>{v.error ? <CBtn kind="ghost" title="Try again" onPress={() => v.load()} /> : null}</CScreen>;
  if (!v.saved?.pin || step) return (
    <CScreen><CHeader title="Hidden Vault" sub="On this phone only" />
      {step !== 'decoy' ? <PinPad title={first ? 'Repeat your Vault PIN' : 'Choose a 6-digit Vault PIN'} sub="Works on this phone only: your other phones and the web still show these chats, and notifications still name them. Separate from your phone lock. We can't recover it — if you forget it, resetting the vault moves its chats back to your list." onDone={p => {
          if (!first) { setFirst(p); setErr(''); return; } if (p !== first) { setFirst(''); setErr("PINs didn't match — start again"); return; } setStep('decoy'); }} />
        : <PinPad title="Optional: a decoy PIN" sub="Typing this PIN opens an empty vault. Use a different 6 digits, or skip." onDone={d => {
          if (d === first) { setErr('The decoy must differ from your real PIN'); return; } v.setPins(first, d).then(() => { setStep(null); setFirst(''); }); }} />}
      {step === 'decoy' ? <CBtn kind="ghost" title="Skip decoy PIN" style={{ marginTop: 12 }} onPress={() => v.setPins(first).then(() => { setStep(null); setFirst(''); })} /> : null}
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
    </CScreen>);
  if (!v.open) return (
    <CScreen><CHeader title="Hidden Vault" />
      <PinPad title="Enter Vault PIN" sub="The vault locks again when you leave the app." onDone={p => setErr(v.unlock(p) ? '' : 'Wrong PIN')} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <CBtn kind="ghost" title="Forgot PIN? Reset vault" style={{ marginTop: 12 }} onPress={async () => {
        // Reset un-hides the chats, so it needs the phone owner's own unlock (fingerprint / face / device PIN) first.
        if (Platform.OS !== 'web') { const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Confirm it’s you to reset the vault' }).catch(() => ({ success: false }));
          if (!r.success) return setErr('Phone unlock is needed to reset the vault'); }
        await v.reset(); }} />
    </CScreen>);
  const list = v.open === 'decoy' ? [] : convs.filter(c => hiddenIds(v.own, v.old).includes(c.id));
  return (
    <CScreen>
      <CHeader title="Hidden Vault" sub={`${list.length} hidden chat${list.length === 1 ? '' : 's'}`} right={<CBtn small kind="ghost" title="Lock" onPress={() => { v.lock(); navigation.goBack(); }} />} />
      {list.map(c => (
        <Pressable key={c.id} onLongPress={() => v.unhide(c.id)} delayLongPress={450} accessibilityHint="Long-press to move back to your chats">
          <CCard onPress={() => navigation.navigate('ChatRoom', { id: c.id })} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3} numberOfLines={1}>{c.title}</Text><Text style={ct.small}>Long-press to move back</Text></View>
          </CCard></Pressable>))}
      {!list.length ? <CCard style={{ alignItems: 'center', gap: 6 }}><ChatIcon name="ghost" size={34} color={CC.inkSoft} /><Text style={ct.h3}>Nothing here</Text>
        <Text style={[ct.small, { textAlign: 'center' }]}>Long-press any chat in Hush and choose “Move to Vault”.</Text></CCard> : null}
    </CScreen>
  );
}
