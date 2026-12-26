// chatMovePhone (owner 15 Dec, OFF): chat history from the old phone to the new one. The old phone locks it with a code it shows; our server
// only passes the locked pieces on and deletes them on arrival or after 15 minutes. The code never leaves the two screens. Server: social_extras.py.
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import nacl from 'tweetnacl';
import { File, Paths } from 'expo-file-system';
import { t as $t, useSwitch } from '../../lib/config';
import { call, useSession } from '../../lib/api';
import { newCode, parts, readCode } from '../../lib/chatExtras';
import { dateTime } from '../../lib/locale';
import { collect, lock, unlock, type Backup } from '../backup';
import { useChat, chat } from '../useChat';
import { PartEnd, usePart } from '../PartEnd';
import { useVaultView } from '../vault';
import { opens, shownChat } from '../../lib/vaultRules';
import { CC } from '../theme';
import { CBtn, CCard, CHeader, CInput, CNotReady, CScreen, ct, useCToast } from '../ui';

const name = () => `moved-chats-${useSession.getState().activeId}.vlbackup`; const passKey = () => `vl_moved_${String(useSession.getState().activeId).replace(/[^\w.-]/g, '_')}`;
export function MoveChats() {
  const on = useSwitch('chatMovePhone'); const { toast, show } = useCToast(); const [side, setSide] = useState<'old' | 'new' | null>(null);
  const read = usePart('convs'), ready = read.got; const all = useChat(s => s.convs); const vault = useVaultView(); const convs = all.filter(c => shownChat(vault, c.id) || (vault.ready && opens(vault, c.id)));
  const [code, setCode] = useState<string | null>(null); const [typed, setTyped] = useState(''); const [busy, setBusy] = useState<string | null>(null); const [opened, setGot] = useState<Backup | null>(null); const [view, setView] = useState<string | null>(null); const [taken, setTaken] = useState(false); const live = useRef(true);
  useEffect(() => { live.current = true; if (on) chat.ensure(); return () => { live.current = false; }; }, [on]);
  useEffect(() => { if (!on) return; (async () => { const f = new File(Paths.document, name()); const p = f.exists ? await require('expo-secure-store').getItemAsync(passKey()) : null; if (p && live.current) setGot(await unlock(await f.text(), p)); })().catch(() => {}); }, [on]);
  useEffect(() => { if (!code) return; const t = setInterval(() => call<any>('GET', '/me/chat-move').then(r => { if (!r.have) { setCode(null); setTaken(true); } }).catch(() => {}), 5000); return () => clearInterval(t); }, [code]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.MoveChats.title", "Move chats to a new phone")} /><CNotReady what={$t("app.chat.screens.MoveChats.off", "Moving chats is switched off")} why={$t("app.chat.screens.MoveChats.off_why", "LoopVib hasn't turned this on yet.")} /></CScreen>;
  const send = async () => { setTaken(false);
    try { setBusy($t("app.chat.screens.MoveChats.reading", "Reading your chats…")); const data = await collect(convs, (d, n) => setBusy(`${$t("app.chat.screens.MoveChats.reading", "Reading your chats…")} ${d}/${n}`)); if (!data.convs.length) throw new Error($t("app.chat.screens.MoveChats.none", "There are no chats to move."));
      const c = newCode(n => nacl.randomBytes(n)); setBusy($t("app.chat.screens.MoveChats.locking", "Locking them…")); const ps = parts(await lock(data, c)); if (!ps) throw new Error($t("app.chat.screens.MoveChats.too_big", "This history is too big to move this way. Use Back up chats instead."));
      for (let i = 0; i < ps.length; i++) { setBusy(`${$t("app.chat.screens.MoveChats.sending", "Sending…")} ${i + 1}/${ps.length}`); await call('POST', '/me/chat-move', { part: i, total: ps.length, data: ps[i] }); }
      setCode(c); } catch (e: any) { show(e.message, true); } finally { setBusy(null); } };
  const take = async () => { const c = readCode(typed); if (!c) return show($t("app.chat.screens.MoveChats.bad_code", "Type the 16 letters shown on your old phone"), true);
    try { setBusy($t("app.chat.screens.MoveChats.getting", "Getting your chats…")); const st = await call<any>('GET', '/me/chat-move'); if (!st.ready) throw new Error($t("app.chat.screens.MoveChats.nothing", "Nothing is waiting yet. Start on your old phone first."));
      let t = ''; for (let i = 0; i < st.total; i++) { setBusy(`${$t("app.chat.screens.MoveChats.getting", "Getting your chats…")} ${i + 1}/${st.total}`); t += (await call<any>('GET', `/me/chat-move/${i}`)).data; }
      const b = await unlock(t, c); const f = new File(Paths.document, name()); if (f.exists) f.delete(); f.create(); f.write(t); await require('expo-secure-store').setItemAsync(passKey(), c);   // kept locked on this phone
      setGot(b); setTyped(''); setSide(null); await call('DELETE', '/me/chat-move').catch(() => {}); } catch (e: any) { show(e.message, true); } finally { setBusy(null); } };
  const forget = async () => { try { const f = new File(Paths.document, name()); if (f.exists) f.delete(); await require('expo-secure-store').deleteItemAsync(passKey()); setGot(null); setView(null); } catch (e: any) { show(e.message, true); } };
  const conv = opened?.convs.find(c => c.id === view);
  return <CScreen><CHeader title={$t("app.chat.screens.MoveChats.title", "Move chats to a new phone")} sub={$t("app.chat.screens.MoveChats.sub", "Locked on the way, with a code only you see")} onBack={view ? () => setView(null) : side ? () => setSide(null) : undefined} />
    {conv ? <><Text style={ct.h3}>{conv.title}</Text>{conv.messages.map((m, i) => <View key={i} style={{ marginVertical: 3, alignSelf: m.from === 'me' ? 'flex-end' : 'flex-start', maxWidth: '85%', backgroundColor: m.from === 'me' ? CC.tealSoft : CC.surface, borderRadius: 12, padding: vsp(8) }}>
      {m.from !== 'me' ? <Text style={ct.small}>{m.from}</Text> : null}<Text style={{ color: CC.ink }}>{m.text}</Text><Text style={ct.tiny}>{dateTime(m.at)}</Text></View>)}</> : <>
    {!side ? <><CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>{$t("app.chat.screens.MoveChats.which", "Which phone is this?")}</Text><Text style={[ct.small, { marginVertical: 6 }]}>{$t("app.chat.screens.MoveChats.what", "Sign in on both phones with the same account. The words of your chats are moved, to read on the new phone. View-once messages are never included.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><CBtn small title={$t("app.chat.screens.MoveChats.old", "My old phone")} onPress={() => setSide('old')} /><CBtn small kind="ghost" title={$t("app.chat.screens.MoveChats.new", "My new phone")} onPress={() => setSide('new')} /></View></CCard>
      {opened ? <><Text style={ct.h3}>{$t("app.chat.screens.MoveChats.moved", "From your old phone")}</Text>{opened.convs.map(c => <CCard key={c.id} style={{ marginTop: 6 }} onPress={() => setView(c.id)}><Text style={{ color: CC.ink, fontWeight: '700' }}>{c.title}</Text><Text style={ct.small}>{c.messages.length} {$t("app.chat.screens.MoveChats.messages", "messages")}</Text></CCard>)}
        <CBtn small kind="ghost" style={{ marginTop: 10 }} title={$t("app.chat.screens.MoveChats.remove", "Remove them from this phone")} onPress={forget} /></> : null}</>
    : side === 'old' ? <CCard>{code ? <View style={{ alignItems: 'center', gap: 10 }}><Text style={[ct.small, { textAlign: 'center' }]}>{$t("app.chat.screens.MoveChats.show_code", "On your new phone, open this page and enter this code within 15 minutes. Don't share it with anyone.")}</Text><Text selectable style={{ color: CC.ink, fontSize: vfs(22), fontWeight: '800' }}>{code}</Text></View>
      : taken ? <Text style={ct.small}>{$t("app.chat.screens.MoveChats.gone", "Your new phone has taken them, or the time ran out. If they aren't on your new phone, send them again.")}</Text> : <Text style={ct.small}>{$t("app.chat.screens.MoveChats.send_why", "Your chats are locked on this phone and sent. Keep this page open.")}</Text>}
      {code || ready ? null : <PartEnd part="convs" />}
      {code ? null : <CBtn style={{ marginTop: 10 }} title={busy ?? $t("app.chat.screens.MoveChats.send", "Lock and send my chats")} disabled={!!busy || !ready || (vault.on && !vault.ready)} onPress={send} />}</CCard>
    : <CCard><CInput label={$t("app.chat.screens.MoveChats.code", "Code on your old phone")} value={typed} onChangeText={setTyped} autoCapitalize="characters" autoCorrect={false} /><CBtn title={busy ?? $t("app.chat.screens.MoveChats.get", "Get my chats")} disabled={!!busy || !typed} onPress={take} /></CCard>}</>}
    {toast}</CScreen>;
}
