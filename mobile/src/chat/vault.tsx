// Hidden Vault (Hush): chats you move here leave every list, and every screen that would open one asks the vault PIN first (lib/vaultRules, VaultGate in
// components/Gate). On this phone only: the list is kept on the phone, so another phone, the web and our server know nothing of it.
// A decoy PIN opens an empty vault. The vault locks again whenever the app leaves the foreground.
// The PIN never leaves the device: only a salted slow hash is kept (SecureStore on phones). Wrong PINs: lib/pinLimit.
// Admin switch: features.hiddenVault.
import React, { useEffect, useMemo, useState } from 'react';
import { View, Text, Pressable, AppState, Platform } from 'react-native';
import { create } from 'zustand';
import * as SecureStore from 'expo-secure-store';
import * as LocalAuthentication from 'expo-local-authentication';
import nacl from 'tweetnacl';
import { decodeBase64, decodeUTF8, encodeBase64 } from 'tweetnacl-util';
import { deriveKey } from './backup';
import { NONE as NO_TRIES, count, pass, readTries, say, type Tries } from '../lib/pinLimit';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { CScreen, CHeader, CCard, CBtn, ct } from './ui';
import { chat, useChat } from './useChat';
import { feature, useFeature } from '../lib/config';
import { useSession } from '../lib/api';
import { setVaultAnswer } from '../lib/vaultState';
import { decoyRooms, EMPTY, MAX_ROUNDS, MIN_ROUNDS, accountKey, decoyIds, hiddenIds, maySetUp, mayLoad, pickSaved, readSaved, shownChat, withRooms, type Open, type Saved } from '../lib/vaultRules';

const OLD_KEY = 'vibeloop.vault.v1';   // one list for every account on the phone; its entries are never changed or deleted, only its PIN hashes made slow
const raw = {
  text: async (k: string): Promise<string | null> => (Platform.OS === 'web' ? (globalThis as any).localStorage?.getItem(k) ?? null : SecureStore.getItemAsync(k)),
  set: async (k: string, v: unknown) => { const t = JSON.stringify(v); if (Platform.OS === 'web') (globalThis as any).localStorage?.setItem(k, t); else await SecureStore.setItemAsync(k, t); },
};
const getSaved = async (k: string) => { const t = await raw.text(k); return t ? readSaved(JSON.parse(t)) : null; };
const getTries = async (k: string): Promise<Tries> => { const t = await raw.text(k); if (!t) return NO_TRIES; let v: unknown; try { v = JSON.parse(t); } catch { v = 'damaged'; } return readTries(v ?? 'damaged'); };
const fast = (salt: string, pin: string) => encodeBase64(nacl.hash(decodeUTF8(`${salt}:${pin}`)));
// Slow hash: PBKDF2-SHA512 over the fast one. JavaScript only in this build, so the rounds are measured on this phone (about 0.4 s, the best of three) and
// stored. It can't save a 6-digit PIN from someone who has read the phone's secure storage; that storage is what protects it.
type Kdf = NonNullable<Saved['kdf']>;
const wrap = async (f: string, k: Kdf) => encodeBase64(await deriveKey(f, decodeBase64(k.salt), k.rounds));
const newKdf = (r: number): Kdf => ({ salt: encodeBase64(nacl.randomBytes(16)), rounds: r });
const rounds = async () => { let ms = Infinity; for (let i = 0; i < 3; i++) { const t = performance.now(); await deriveKey('x', new Uint8Array(16), 400); ms = Math.min(ms, performance.now() - t); } return Math.round(Math.min(MAX_ROUNDS, Math.max(MIN_ROUNDS, 400 * 400 / Math.max(0.5, ms)))); };
/** An older entry has fast hashes. Both are wrapped together, which needs no PIN, so nothing is learnt about which one is used. */
const slowed = async (s: Saved): Promise<Saved> => { const kdf = newKdf(await rounds()); return { ...s, kdf, pin: await wrap(s.pin, kdf), ...(s.decoy ? { decoy: await wrap(s.decoy, kdf) } : {}) }; };
const derive = async (s: Saved, pin: string) => { const f = fast(s.salt, pin); return s.kdf ? wrap(f, s.kdf) : f; };
const same = (a: string, b: string) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ (b.charCodeAt(i) || 0); return d === 0; };
const triesKey = (a: string | null) => `${accountKey(a)}.tries`;
/** The count of each account, kept here while the app runs: storage changed behind our back, or a failed save, can't bring tries back. */
const tries = (() => {
  const mem = new Map<string, { t: Tries; at: number }>(); let q: Promise<unknown> = Promise.resolve();
  const now = (k: string) => { const m = mem.get(k)!; const n = performance.now(); m.t = pass(m.t, n - m.at); m.at = n; return m.t; };
  const read = async (k: string) => { if (!mem.has(k)) { const t = await getTries(k); if (!mem.has(k)) mem.set(k, { t, at: performance.now() }); } return now(k); };
  const save = (k: string, t?: Tries) => { if (t) mem.set(k, { t, at: performance.now() }); const p = q.then(() => raw.set(k, now(k))); q = p.catch(() => {}); return p; };
  return { read, save, now, keep: (all: boolean) => { for (const k of mem.keys()) { const t = now(k); if (t.n && (all || t.wait)) save(k).catch(() => {}); } } };
})();

type Vault = { ready: boolean; error: boolean; account: string | null; own: Saved | null; old: Saved | null; saved: Saved | null; open: Open;
  load: () => Promise<void>; setPins: (pin: string, decoy?: string) => Promise<void>; unlock: (pin: string) => Promise<{ ok: boolean; text: string }>; lock: () => void;
  hide: (id: string) => Promise<void>; unhide: (id: string) => Promise<void>; reset: () => Promise<void> };
const me = () => useSession.getState().activeId;
export const useVault = create<Vault>((set, get) => {
  /** Every change of a list waits its turn and is worked out from the list as it is then. Saved first, shown after: a write that fails changes nothing. */
  let queue: Promise<unknown> = Promise.resolve();
  const change = (make: (own: Saved | null, old: Saved | null) => Saved | Promise<Saved>, more: () => Partial<Vault> = () => ({})): Promise<void> => {
    const a = me(); const ok = () => { if (a !== me() || get().account !== a || !get().ready) throw new Error('Account changed. Try again.'); };
    const p = queue.then(async () => { ok(); const v = await make(get().own, get().old); ok(); await raw.set(accountKey(a), v); if (a === me() && get().account === a) set({ own: v, saved: pickSaved(v, get().old), ...more() }); });
    queue = p.catch(() => {}); return p;
  };
  /** Fast hashes don't stay: the account's own entry and the old shared one, whether anyone types a PIN or not. */
  const harden = () => {
    const a = me(); if (get().own?.pin && !get().own!.kdf) change(async own => (own?.pin && !own.kdf ? slowed(own) : own ?? { ...EMPTY })).catch(() => {});
    const p = queue.then(async () => { const old = await getSaved(OLD_KEY); if (!old?.pin || old.kdf) return; const v = await slowed(old); await raw.set(OLD_KEY, v); if (get().account === a) set({ old: v, saved: pickSaved(get().own, v) }); });
    queue = p.catch(() => {});
  };
  let loading: Promise<void> | null = null; let busy = false, gen = 0;
  return {
    ready: false, error: false, account: null, own: null, old: null, saved: null, open: null,
    load: () => {
      const a = me();
      if (get().ready && get().account === a) return Promise.resolve();
      if (loading) return loading;
      gen++; set({ ready: false, open: null, account: a, own: null, saved: null });
      return (loading = (async () => {
        try {
          const [own, old] = await Promise.all([getSaved(accountKey(a)), getSaved(OLD_KEY)]); await tries.read(triesKey(a)).catch(() => {});
          if (a === me()) { set({ own, old, saved: pickSaved(own, old), ready: true, error: false }); harden(); }
        } catch { set({ error: true }); }   // unreadable is not "no vault": stay closed, keep the list, try again
        finally { loading = null; if (a !== me()) get().load(); }   // the account changed while reading
      })());
    },
    setPins: async (pin, decoy) => {
      const a = me(); const free = () => { if (!maySetUp(get().ready, get().own, get().old)) throw new Error('A vault is already set up on this phone'); };
      free(); const g = gen; const salt = encodeBase64(nacl.randomBytes(16)); const kdf = newKdf(await rounds());
      const v = { salt, kdf, pin: await wrap(fast(salt, pin), kdf), ...(decoy ? { decoy: await wrap(fast(salt, decoy), kdf) } : {}), ids: [] };
      await change(() => { free(); return v; }, () => (g === gen ? { open: 'real' } : {}));
      await tries.save(triesKey(a), NO_TRIES).catch(() => {});   // after the vault: a failed save must not leave the old PIN with a clean count
    },
    /** Real and decoy take the same path: same work, same count, same answers. Nothing opens if the app was left or the account changed meanwhile. */
    unlock: async pin => {
      const s = get().saved; if (!get().ready || !s?.pin) return { ok: false, text: 'Try again in a moment' };
      if (busy) return { ok: false, text: 'Checking…' };
      busy = true; const g = gen, a = me();
      try {
        const key = triesKey(a); let t: Tries;
        try { t = await tries.read(key); } catch { return { ok: false, text: 'Couldn’t read this phone’s secure storage. Try again.' }; }
        if (t.wait > 0) return { ok: false, text: `Too many tries. Try again in ${say(t.wait)}.` };
        try { await tries.save(key, count(t)); } catch { return { ok: false, text: 'Couldn’t save to this phone’s secure storage. Try again.' }; }
        const h = await derive(s, pin); const real = same(h, s.pin); const decoy = same(h, s.decoy ?? '');
        if (!real && !decoy) { const w = tries.now(key).wait; return { ok: false, text: w ? `Wrong PIN. Try again in ${say(w)}.` : 'Wrong PIN' }; }
        await tries.save(key, t).catch(() => {});       // not a wrong entry: the count is as it was
        if (g !== gen || a !== me()) return { ok: false, text: '' };
        set({ open: real ? 'real' : 'decoy' });
        return { ok: true, text: '' };
      } finally { busy = false; }
    },
    lock: () => { gen++; if (get().open) set({ open: null }); },
    // Only into an open vault: with the decoy a chat goes to the decoy's own list and is seen there, as a real vault would do it. While locked nothing could be told apart later.
    hide: id => { const o = get().open; if (!o) return Promise.reject(new Error('Open your vault first')); return change((own, old) => { const s = own ?? old; if (!s?.pin) throw new Error('Set a Vault PIN first'); if (s.ids.includes(id) || s.dec?.includes(id)) return s; return o === 'decoy' ? { ...s, dec: [...(s.dec ?? []), id] } : { ...s, ids: [...s.ids, id] }; }); },
    unhide: id => { const o = get().open; if (!o) return Promise.reject(new Error('Open your vault first')); return change((own, old) => { const s = own ?? old; if (!s) throw new Error('Set a Vault PIN first'); return { ...s, ids: o === 'decoy' ? s.ids : s.ids.filter(x => x !== id), ...(s.dec ? { dec: s.dec.filter(x => x !== id) } : {}) }; }); },
    reset: () => change(() => ({ ...EMPTY }), () => ({ open: null })),
  };
});
setInterval(() => tries.keep(false), 10_000); setInterval(() => tries.keep(true), 300_000);   // so a restart goes on where it was
AppState.addEventListener('change', st => { if (st !== 'active') { useVault.getState().lock(); tries.keep(true); } else useVault.getState().load(); });  // panic-safe: leaving the app locks the vault
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) useVault.getState().load(); });

const inVault = (own: Saved | null, old: Saved | null, convs: readonly { id: string; parent?: string | null }[]) => ({ ids: withRooms(hiddenIds(own, old), convs), dec: decoyRooms(own, old, convs) });
/** Everything a rule needs, in one object. */
export const vaultNow = () => { const v = useVault.getState(); return { on: feature('hiddenVault'), ready: v.ready && v.account === me(), ...inVault(v.own, v.old, useChat.getState().convs), open: v.open }; };
setVaultAnswer(id => mayLoad(vaultNow(), id));
useVault.getState().load();
export function useVaultView() {
  const on = useFeature('hiddenVault'); const v = useVault(); const id = useSession(s => s.activeId);
  useEffect(() => { v.load(); }, [id]);
  const convs = useChat(s => s.convs); const listed = useChat(s => s.ready); const lists = useMemo(() => inVault(v.own, v.old, convs), [v.own, v.old, convs]);
  return { on, ready: v.ready && v.account === id, ...lists, open: v.open, listed };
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
  if (!v.saved?.pin) return <VaultWait navigation={navigation} />;   // hidden by another account's old list: there is no PIN to ask for
  return (
    <CScreen><CHeader title="Hush" />
      <PinPad title="Enter Vault PIN" sub="The vault locks again when you leave the app. After 5 wrong PINs you wait, longer each time, up to an hour. A right PIN doesn't reset that; one wrong try is forgotten for every hour the app is running." onDone={p => { setErr('Checking…'); v.unlock(p).then(r => { if (r.text !== 'Checking…') setErr(r.text); }, () => setErr('Try again')); }} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <CBtn kind="ghost" title="Go back" style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} />
    </CScreen>);
}

/** While the list is being read, or when this phone can't read it. Says nothing about whether the chat is in a vault. */
export function VaultWait({ navigation }: { navigation?: any }) {
  const v = useVault(); useEffect(() => { chat.ensure(); }, []);   // what it waits for may be the conversation list
  return <CScreen><CHeader title="Hush" /><Text style={ct.small}>{v.error ? 'This phone’s secure storage couldn’t be read, so chats stay closed. Nothing was changed.' : v.ready && !v.saved ? 'This chat can’t be opened here.' : 'Loading…'}</Text>
    {v.error ? <CBtn kind="ghost" title="Try again" style={{ marginTop: 12 }} onPress={() => v.load()} /> : null}
    <CBtn kind="ghost" title="Go back" style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} /></CScreen>;
}

const WEB = Platform.OS === 'web' ? 'In a browser the vault is kept in this site’s data: anyone who can use this browser can read or clear it. ' : '';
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
  const [step, setStep] = useState<'decoy' | null>(null); const [first, setFirst] = useState(''); const [err, setErr] = useState('');
  useEffect(() => { v.load(); }, []);
  if (!on) return <CScreen><CHeader title="Hidden Vault" /><Text style={ct.small}>Hidden Vault is switched off.</Text></CScreen>;
  if (!v.ready) return <CScreen><CHeader title="Hidden Vault" /><Text style={ct.small}>{v.error ? 'Your vault couldn’t be read from this phone. It stays closed; nothing was changed.' : 'Loading…'}</Text>{v.error ? <CBtn kind="ghost" title="Try again" onPress={() => v.load()} /> : null}</CScreen>;
  if (!v.saved) return (
    <CScreen><CHeader title="Hidden Vault" sub="On this phone only" />
      {step !== 'decoy' ? <PinPad title={first ? 'Repeat your Vault PIN' : 'Choose a 6-digit Vault PIN'} sub={WEB + "Works on this phone only: your other phones and the web still show these chats, and notifications still name them. Separate from your phone lock. We can't recover it — if you forget it, resetting the vault moves its chats back to your list."} onDone={p => {
          if (!first) { setFirst(p); setErr(''); return; } if (p !== first) { setFirst(''); setErr("PINs didn't match — start again"); return; } setStep('decoy'); }} />
        : <PinPad title="Optional: a decoy PIN" sub="Typing this PIN opens an empty vault. Use a different 6 digits, or skip." onDone={d => {
          if (d === first) { setErr('The decoy must differ from your real PIN'); return; } setErr('Saving…'); v.setPins(first, d).then(() => { setStep(null); setFirst(''); setErr(''); }, e => setErr(e?.message ?? 'Couldn’t save')); }} />}
      {step === 'decoy' ? <CBtn kind="ghost" title="Skip decoy PIN" style={{ marginTop: 12 }} onPress={() => { setErr('Saving…'); v.setPins(first).then(() => { setStep(null); setFirst(''); setErr(''); }, e => setErr(e?.message ?? 'Couldn’t save')); }} /> : null}
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
    </CScreen>);
  if (!v.open) return (
    <CScreen><CHeader title="Hidden Vault" />
      <PinPad title="Enter Vault PIN" sub="The vault locks again when you leave the app. After 5 wrong PINs you wait, longer each time, up to an hour. A right PIN doesn't reset that; one wrong try is forgotten for every hour the app is running." onDone={p => { setErr('Checking…'); v.unlock(p).then(r => { if (r.text !== 'Checking…') setErr(r.text); }, () => setErr('Try again')); }} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      {!v.own && Platform.OS !== 'web' ? <Text style={[ct.small, { marginTop: 12 }]}>This vault was made on this phone before vaults were kept per account. If it isn’t yours, or you don’t know its PIN, reset it: you’ll be asked for this phone’s own unlock, and the vault of the other account stays as it is.</Text> : null}
      {Platform.OS === 'web' ? <Text style={[ct.small, { marginTop: 12 }]}>A browser can’t confirm that it’s you, so the vault can’t be reset here.</Text> : <CBtn kind="ghost" title="Forgot PIN? Reset vault" style={{ marginTop: 12 }} onPress={async () => {
        // Reset un-hides the chats, so it needs the phone owner's own unlock (fingerprint / face / device PIN) first.
        const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Confirm it’s you to reset the vault' }).catch(() => ({ success: false }));
        if (!r.success) return setErr('Phone unlock is needed to reset the vault');
        await v.reset().catch(() => setErr('Couldn’t save to this phone’s secure storage. Nothing was changed.')); }} />}
    </CScreen>);
  const saved = v.open === 'decoy' ? decoyIds(v.own, v.old) : hiddenIds(v.own, v.old); const shows = inVault(v.own, v.old, convs);   // a room is here because of its group: move the group back, not the room
  const list = convs.filter(c => (v.open === 'decoy' ? shows.dec : shows.ids).includes(c.id));
  return (
    <CScreen>
      <CHeader title="Hidden Vault" sub={`${list.length} hidden chat${list.length === 1 ? '' : 's'}`} right={<CBtn small kind="ghost" title="Lock" onPress={() => { v.lock(); navigation.goBack(); }} />} />
      {list.map(c => (
        <Pressable key={c.id} onLongPress={saved.includes(c.id) ? () => { v.unhide(c.id).catch(() => setErr('Couldn’t save. Nothing was changed.')); } : undefined} delayLongPress={450} accessibilityHint={saved.includes(c.id) ? 'Long-press to move back to your chats' : undefined}>
          <CCard onPress={() => navigation.navigate('ChatRoom', { id: c.id })} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3} numberOfLines={1}>{c.title}</Text><Text style={ct.small}>{saved.includes(c.id) ? 'Long-press to move back' : 'Room of a group in the vault'}</Text></View>
          </CCard></Pressable>))}
      {err ? <Text style={[ct.small, { color: CC.coral }]}>{err}</Text> : null}
      {!list.length ? <CCard style={{ alignItems: 'center', gap: 6 }}><ChatIcon name="ghost" size={34} color={CC.inkSoft} /><Text style={ct.h3}>Nothing here</Text>
        <Text style={[ct.small, { textAlign: 'center' }]}>Long-press any chat in Hush and choose “Move to Vault”.</Text></CCard> : null}
    </CScreen>
  );
}
