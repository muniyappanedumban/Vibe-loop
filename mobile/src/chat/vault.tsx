// Hidden Vault (Hush): chats you move here leave every list, and every screen that would open one asks the vault PIN first (lib/vaultRules, VaultGate in
// components/Gate). On this phone only: the list is kept on the phone, so another phone and the web know nothing of it. Our server only gets a mark per chat, so notices and pushes don't name it (mark(), below).
// A decoy PIN opens an empty vault. The vault locks again whenever the app leaves the foreground.
// The PIN never leaves the device: only a salted slow hash is kept (SecureStore on phones). Wrong PINs: lib/pinLimit.
// Admin switch: features.hiddenVault.
import { t as $t } from '../lib/config';
import { vfs } from '../theme/tokens';
import React, { useEffect, useMemo, useState } from 'react';
import { View, Text, Pressable, AppState, Platform } from 'react-native';
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import * as LocalAuthentication from 'expo-local-authentication';
import nacl from 'tweetnacl';
import { decodeBase64, decodeUTF8, encodeBase64 } from 'tweetnacl-util';
import { deriveKey } from './backup';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { Ev } from '../lib/motionEvent';
import { CScreen, CHeader, CCard, CBtn, ct } from './ui';
import { chat, useChat } from './useChat';
import { PartEnd, usePart } from './PartEnd';
import { feature, t as $t, useConfig, useFeature } from '../lib/config';
import { useSession, call, online } from '../lib/api';
import { setVaultAnswer } from '../lib/vaultState';
import { MAX_ROUNDS, MIN_ROUNDS, decoyIds, decoyRooms, hiddenIds, mayLoad, shownChat, withRooms, type Saved } from '../lib/vaultRules';
import { onEnter, onLeave } from '../lib/accountScope';
import { byAccount } from '../lib/byAccount';
import { sessionState, storedAccounts, wireSession } from '../lib/vaultWire';
import { START, lists, vaultStore, type Deps, type VaultState } from '../lib/vaultStore';
import { count } from '../lib/plural';

const web = Platform.OS === 'web'; const ls = () => (globalThis as any).localStorage;
// The slow hash: PBKDF2-SHA512 over the fast one. JavaScript only in this build, so the rounds are measured on this phone (about 0.4 s, the best of three)
// and stored. It can't save a 6-digit PIN from someone who has read the phone's secure storage; that storage is what protects it.
export const rounds = async () => { let ms = Infinity; for (let i = 0; i < 3; i++) { const t = performance.now(); await deriveKey('x', new Uint8Array(16), 400); ms = Math.min(ms, performance.now() - t); } return Math.round(Math.min(MAX_ROUNDS, Math.max(MIN_ROUNDS, 400 * 400 / Math.max(0.5, ms)))); };
const me = () => useSession.getState().activeId; const started = performance.now();
// chats: useChat.convsOf says whose completed load its list is (accountScope)
const deps: Deps = {
  secure: web ? { get: async k => ls()?.getItem(k) ?? null, set: async (k, v) => { ls()?.setItem(k, v); } } : { get: k => SecureStore.getItemAsync(k), set: (k, v) => SecureStore.setItemAsync(k, v) },
  plain: web ? null : { get: k => AsyncStorage.getItem(k), set: (k, v) => AsyncStorage.setItem(k, v) },
  known: () => sessionState(useSession, () => performance.now(), started),
  tabs: web ? { ok: !!(globalThis as any).navigator?.locks, run: f => (globalThis as any).navigator.locks.request('vibeloop.vault', f) } : undefined,
  me, signedIn: storedAccounts, chats: () => { const c = useChat.getState(); return c.convsOf ? { account: c.convsOf.account, ids: c.convs.map(x => x.id) } : null; }, clock: () => performance.now(),
  fast: (salt, pin) => encodeBase64(nacl.hash(decodeUTF8(`${salt}:${pin}`))), newSalt: () => encodeBase64(nacl.randomBytes(16)),
  newKdf: async () => ({ salt: encodeBase64(nacl.randomBytes(16)), rounds: await rounds() }), wrap: async (f, k) => encodeBase64(await deriveKey(f, decodeBase64(k.salt), k.rounds)),
};
type Vault = VaultState & Omit<ReturnType<typeof vaultStore>, 'idle'>;
export const useVault = create<Vault>((set, get) => ({ ...START, ...vaultStore(deps, get, p => set(p)) }));
// R114 vault privacy (server vibeloop2 7ac432877; ported from 6ceebff6c, re-hung on the rebuilt store): whatever is in this account's
// vault is marked on the server (PATCH /conv/{id} {vault}) so notices and pushes never name it; taking it out unmarks it.
// Never blocks the vault; a 403/404 isn't asked again; a chat moved again meanwhile is sent with the latest state.
// Both by account: a chat can be in two accounts on this phone, and what one has marked says nothing about the other.
const marked = byAccount(me), busy = byAccount(me);
const savedIds = (st: VaultState) => (st.ready && st.account === me() ? st.own?.ids ?? [] : null);
function mark(id: string, on: boolean) {
  if (!online() || busy.has(id)) return; const who = me(); busy.add(id, who);
  call('PATCH', `/conv/${id}`, { vault: on }).then(() => { on ? marked.add(id, who) : marked.delete(id, who); })
    .catch(e => { if (e?.status === 404 || e?.status === 403) marked.add(id, who); })
    .finally(() => { busy.delete(id, who); if (me() !== who) return; const now = savedIds(useVault.getState())?.includes(id) ?? false; if (now !== on) mark(id, now); });
}
useVault.subscribe((st, prev) => { const now = savedIds(st); if (!now) return; const was = savedIds(prev) ?? [];
  for (const id of now) if (!marked.has(id)) mark(id, true);
  for (const id of was) if (!now.includes(id) && marked.has(id)) mark(id, false); });
setInterval(() => useVault.getState().keep(false), 10_000); setInterval(() => useVault.getState().keep(true), 300_000);   // so a restart goes on where it was
AppState.addEventListener('change', st => { const v = useVault.getState(); if (st !== 'active') { v.lock(); v.keep(true); } else v.load(); });  // panic-safe: leaving the app locks the vault
useChat.subscribe((s, p) => { if (s.convs !== p.convs || s.convsOf !== p.convsOf) useVault.getState().chatsChanged(); });

const inVault = (own: Saved | null, old: Saved | null, convs: readonly { id: string; parent?: string | null }[]) => ({ ids: withRooms(hiddenIds(own, old), convs), dec: decoyRooms(own, old, convs) });
/** Everything a rule needs, in one object. */
export const vaultNow = () => { const v = useVault.getState(); return { on: feature('hiddenVault'), ready: v.ready && v.account === me(), ...inVault(v.own, v.old, useChat.getState().convs), open: v.open }; };
setVaultAnswer(id => mayLoad(vaultNow(), id));
onLeave(() => useVault.getState().lock()); onEnter(() => useVault.getState().lock());   // before another account is active
wireSession(useSession, useVault.getState());
export function useVaultView() {
  const on = useFeature('hiddenVault'); const v = useVault(); const id = useSession(s => s.activeId);
  useEffect(() => { v.load(); }, [id]);
  const convs = useChat(s => s.convs); const listed = useChat(s => s.ready); const both = useMemo(() => inVault(v.own, v.old, convs), [v.own, v.old, convs]);
  return { on, ready: v.ready && v.account === id, ...both, open: v.open, listed };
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
  if (!v.ready || !v.saved?.pin) return <VaultWait navigation={navigation} />;   // hidden by another account's old list: there is no PIN to ask for
  return (
    <CScreen><CHeader title={$t("app.chat.vault.hush", "Hush")} />
      <PinPad title={$t("app.chat.vault.enter_vault_pin", "Enter Vault PIN")} sub={$t("app.chat.vault.the_vault_locks_again_when_you_leave_the_2", "The vault locks again when you leave the app. After 5 wrong PINs you wait, longer each time, up to an hour. A right PIN doesn't reset that; one wrong try is forgotten for every hour the app is running.")} onDone={p => { setErr('Checking…'); v.unlock(p).then(r => { if (r.text !== 'Checking…') setErr(r.text); }, () => setErr('Try again')); }} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <CBtn kind="ghost" title={$t("app.chat.vault.go_back", "Go back")} style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} />
    </CScreen>);
}

/** While the list is being read, or when this phone can't read it. Says nothing about whether the chat is in a vault. */
export function VaultWait({ navigation }: { navigation?: any }) {
  const v = useVault(); useEffect(() => { chat.ensure(); }, []);   // what it waits for may be the conversation list
  return <CScreen><CHeader title={$t("app.chat.vault.hush", "Hush")} /><Text style={ct.small}>{WHY(v)}</Text>
    <Again />
    <CBtn kind="ghost" title={$t("app.chat.vault.go_back", "Go back")} style={{ marginTop: 12 }} onPress={() => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('ChatMain'))} /></CScreen>;
}

const WAITS = 'Your chat list hasn’t loaded since the app was opened, so it can’t be told whether this belongs to your account. Connect to the internet, open Hush, and try again.';
const WHY = (v: VaultState) => v.why === 'read' ? 'This phone’s secure storage couldn’t be read, so chats stay closed. Nothing was changed.' : v.why ? (v.why === 'lost' ? 'This account had a vault on this phone, but its data is gone (a restored phone, or secure storage was cleared).' : 'The vault’s data on this phone can’t be understood.') + ' Chats stay closed until you reset the vault.' : v.ready && v.waits ? WAITS : v.ready && !v.saved ? 'This chat can’t be opened here.' : 'Loading…';
/** Reset shows the hidden chats again, so it needs the phone owner's own unlock (fingerprint / face / device PIN) first. A browser can't ask for that. */
function Reset({ title, onError, mine = false }: { title: string; onError: (m: string) => void; mine?: boolean }) {
  const v = useVault(); if (web) return <Text style={[ct.small, { marginTop: 12 }]}>{$t("app.chat.vault.a_browser_can_t_confirm_that_it_s_you_so", "A browser can’t confirm that it’s you, so the vault can’t be reset here.")}</Text>;
  return <CBtn kind="ghost" title={title} style={{ marginTop: 12 }} onPress={async () => {
    const n = v.visitNo(); const r = await LocalAuthentication.authenticateAsync({ promptMessage: mine ? 'Confirm it’s you' : 'Confirm it’s you to reset the vault' }).catch(() => ({ success: false }));
    if (!r.success) return onError('Phone unlock is needed. If this phone has no screen lock, set one first.');
    await (mine ? v.admit(n) : v.reset(n)).catch(e => onError(/Account/.test(e?.message) ? 'The account was changed, so nothing was done. Try again.' : /None of|browser/.test(e?.message) ? e.message : 'Couldn’t save. Nothing was changed. Try again.')); }} />;
}
function Again() { const v = useVault(); const [err, setErr] = useState(''); return <>{v.why === 'read' ? <CBtn kind="ghost" title={$t("app.chat.vault.try_again", "Try again")} style={{ marginTop: 12 }} onPress={() => { v.load(); }} /> : v.why ? <Reset title={$t("app.chat.vault.reset_vault", "Reset vault")} onError={setErr} /> : null}{err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10 }]}>{err}</Text> : null}</>; }

const WEB = Platform.OS === 'web' ? 'In a browser the vault is kept in this site’s data: anyone who can use this browser can read or clear it. ' : '';
export function PinPad({ title, sub, onDone }: { title: string; sub: string; onDone: (pin: string) => void }) {
  const [pin, setPin] = useState('');
  const press = (d: string) => { const p = (pin + d).slice(0, 6); setPin(p); if (p.length === 6) { onDone(p); setTimeout(() => setPin(''), 150); } };
  return (
    <CCard style={{ alignItems: 'center', gap: 14 }}>
      <ChatIcon name="lock" size={30} color={CC.teal} />
      <Text style={ct.h3}>{title}</Text><Text style={[ct.small, { textAlign: 'center' }]}>{sub}</Text>
      <View accessible accessibilityLiveRegion="polite" accessibilityLabel={`${pin.length} of 6 digits`} style={{ flexDirection: 'row', gap: 10 }}>{[0, 1, 2, 3, 4, 5].map(i => <View key={i} style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: i < pin.length ? CC.teal : CC.line }} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', width: 252, gap: 12, justifyContent: 'center' }}>
        {['1', '2', '3', '4', '5', '6', '7', '8', '9', '', '0', '⌫'].map((d, i) => d === '' ? <View key={i} style={{ width: 72, height: 56 }} /> : (
          <Pressable accessibilityRole="button" key={i} onPress={() => (d === '⌫' ? setPin(pin.slice(0, -1)) : press(d))} accessibilityLabel={d === '⌫' ? 'Delete digit' : `Digit ${d}`}
            style={({ pressed }) => ({ width: 72, height: 56, borderRadius: 18, backgroundColor: pressed ? CC.tealSoft : CC.bg, alignItems: 'center', justifyContent: 'center' })}>
            <Text style={{ fontSize: vfs(22), fontWeight: '700', color: CC.ink }}>{d}</Text></Pressable>))}
      </View>
    </CCard>
  );
}

/** A new account starts a new page: a PIN typed for one must not be used for another. */
export function HushVault(p: any) { const id = useSession(s => s.activeId); return <VaultPage key={id ?? ''} {...p} />; }
function VaultPage({ navigation }: any) {
  const on = useFeature('hiddenVault'); const v = useVault(); const convs = useChat(s => s.convs), read = usePart('convs'); const tapOn = useConfig(s => (s.cfg.features as any).vaultTap === true);
  const [step, setStep] = useState<'decoy' | null>(null); const [first, setFirst] = useState(''); const [err, setErr] = useState('');
  useEffect(() => { v.load(); }, []);
  if (!on) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{$t("app.chat.vault.hidden_vault_is_switched_off", "Hidden Vault is switched off.")}</Text></CScreen>;
  if (!v.ready) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{WHY(v)}</Text><Again /></CScreen>;
  if (v.waits) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{WAITS} {$t("app.chat.vault.if_your_chats_never_load_you_can_confirm", "If your chats never load, you can confirm with this phone’s unlock and start a vault of your own: the chats that are in the old one come back to your list.")}</Text><CBtn kind="ghost" title={$t("app.chat.vault.load_my_chats", "Load my chats")} style={{ marginTop: 12 }} onPress={() => { chat.refreshConvs().catch(() => setErr('Your chats couldn’t be loaded. Check your connection.')); }} /><Reset title={$t("app.chat.vault.start_my_own_vault", "Start my own vault")} onError={setErr} />{err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10 }]}>{err}</Text> : null}</CScreen>;
  if (v.theirs) return <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} /><Text style={ct.small}>{$t("app.chat.vault.this_phone_has_a_vault_from_before_vault", "This phone has a vault from before vaults were kept per account, and it isn’t known to be this account’s. Its PIN isn’t asked here. If it is yours, confirm with this phone’s unlock, then its PIN is asked. To start a vault of your own, confirm with this phone’s unlock: the other vault stays as it is; chats of this account that are in it come back to your list.")}</Text><Reset mine title={$t("app.chat.vault.this_vault_is_mine", "This vault is mine")} onError={setErr} /><Reset title={$t("app.chat.vault.start_my_own_vault", "Start my own vault")} onError={setErr} />{err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10 }]}>{err}</Text> : null}</CScreen>;
  if (!v.saved) return (
    <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} sub={$t("app.chat.vault.on_this_phone_only", "On this phone only")} />
      {step !== 'decoy' ? <PinPad title={first ? 'Repeat your Vault PIN' : 'Choose a 6-digit Vault PIN'} sub={WEB + "Works on this phone only: your other phones and the web still show these chats. So that notifications don't name them, LoopVib's server knows which chats are in the vault, never your PIN. Separate from your phone lock. We can't recover it — if you forget it, resetting the vault moves its chats back to your list."} onDone={p => {
          if (!first) { setFirst(p); setErr(''); return; } if (p !== first) { setFirst(''); setErr("PINs didn't match — start again"); return; } setStep('decoy'); }} />
        : <PinPad title={$t("app.chat.vault.optional_a_decoy_pin", "Optional: a decoy PIN")} sub={$t("app.chat.vault.typing_this_pin_opens_an_empty_vault_use", "Typing this PIN opens an empty vault. Use a different 6 digits, or skip.")} onDone={d => {
          if (d === first) { setErr('The decoy must differ from your real PIN'); return; } setErr('Saving…'); v.setPins(first, d).then(() => { setStep(null); setFirst(''); setErr(''); }, e => setErr(e?.message ?? 'Couldn’t save')); }} />}
      {step === 'decoy' ? <CBtn kind="ghost" title={$t("app.chat.vault.skip_decoy_pin", "Skip decoy PIN")} style={{ marginTop: 12 }} onPress={() => { setErr('Saving…'); v.setPins(first).then(() => { setStep(null); setFirst(''); setErr(''); }, e => setErr(e?.message ?? 'Couldn’t save')); }} /> : null}
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
    </CScreen>);
  if (!v.open) return (
    <CScreen><CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} />
      <Ev motionKey="hush.r72_hush_media_private_vault_relock_fade" kind="drop"><PinPad title={$t("app.chat.vault.enter_vault_pin", "Enter Vault PIN")} sub={$t("app.chat.vault.the_vault_locks_again_when_you_leave_the_2", "The vault locks again when you leave the app. After 5 wrong PINs you wait, longer each time, up to an hour. A right PIN doesn't reset that; one wrong try is forgotten for every hour the app is running.")} onDone={p => { setErr('Checking…'); v.unlock(p).then(r => { if (r.text !== 'Checking…') setErr(r.text); }, () => setErr('Try again')); }} />
      {err ? <Text style={[ct.small, { color: CC.coral, marginTop: 10, textAlign: 'center' }]}>{err}</Text> : null}
      <Reset title={$t("app.chat.vault.forgot_pin_reset_vault", "Forgot PIN? Reset vault")} onError={setErr} /></Ev>
    </CScreen>);
  const saved = v.open === 'decoy' ? decoyIds(v.own, v.old) : hiddenIds(v.own, v.old); const shows = inVault(v.own, v.old, convs);   // a room is here because of its group: move the group back, not the room
  const list = convs.filter(c => (v.open === 'decoy' ? shows.dec : shows.ids).includes(c.id));
  return (
    <CScreen>
      <CHeader title={$t("app.chat.vault.hidden_vault", "Hidden Vault")} sub={list.length || read.got ? count(list.length, $t("app.chat.vault.hidden_chat_one", "hidden chat"), $t("app.chat.vault.hidden_chat_other", "hidden chats")) : undefined} right={<CBtn small kind="ghost" title={$t("app.chat.vault.lock", "Lock")} onPress={() => { v.lock(); navigation.goBack(); }} />} />
      <Ev motionKey="hush.r72_hush_media_private_vault_door_slide" kind="slide" trigger={v.open}>
      {list.map(c => (
          <CCard key={c.id} onLongPress={saved.includes(c.id) ? () => { v.unhide(c.id).catch(() => setErr('Couldn’t save. Nothing was changed.')); } : undefined} hint={saved.includes(c.id) ? 'Long-press to move back to your chats' : undefined} onPress={() => navigation.navigate('ChatRoom', { id: c.id })} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <ChatIcon name="ghost" size={22} color={CC.teal} /><View style={{ flex: 1 }}><Text style={ct.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.title}</Text><Text style={ct.small}>{saved.includes(c.id) ? 'Long-press to move back' : 'Room of a group in the vault'}</Text></View>
          </CCard>))}
      </Ev>
      {tapOn ? <Text style={[ct.small, { marginVertical: 8 }]}>{$t("app.chat.vault.to_hide_the_vault_quickly_tap_an_empty_s", "To hide the vault quickly, tap an empty spot three times.")}</Text> : null}
      {err ? <Text style={[ct.small, { color: CC.coral }]}>{err}</Text> : null}
      {!list.length ? <PartEnd part="convs" none={<CCard style={{ alignItems: 'center', gap: 6 }}><ChatIcon name="ghost" size={34} color={CC.inkSoft} /><Text style={ct.h3}>{$t("app.chat.vault.nothing_here", "Nothing here")}</Text>
        <Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.vault.long_press_any_chat_in_hush_and_choose_m", "Long-press any chat in Hush and choose “Move to Vault”.")}</Text></CCard>} /> : null}
    </CScreen>
  );
}
