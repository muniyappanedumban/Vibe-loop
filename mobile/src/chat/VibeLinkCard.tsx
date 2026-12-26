// R167-13 VibeLink (features.vibeLink, OFF): a one-time code for a chat with somebody who isn't a friend. The chat ends when I said; only what I allowed goes in.
// The code is shown only right after making it (the server keeps no copy). Chats I opened this way can be ended early here.
import React, { useState } from 'react';
import { Share, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { CBtn, CCard, CChip, CInput, CRow, CToggleRow, ct } from './ui';
import { FieldRow } from '../components/FieldRow';
import { chat, useChat } from './useChat';
import { useShown } from './vault';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useConfig } from '../lib/config';
import { dateTime } from '../lib/locale';
import { linkCodeReady, showLinkCode, vibeLinkOn } from '../lib/vibeModules';
import { S } from '../theme/tokens';

const HOURS = [1, 24, 72, 168] as const;
export function VibeLinkCard({ show, navigation }: { show: (m: string, err?: boolean) => void; navigation: any }) {
  const on = useConfig(s => vibeLinkOn(s.cfg.features)); const convs = useChat(s => s.convs); const shown = useShown();      // a hidden chat isn't named here
 
  const [hours, setHours] = useState<number>(24); const [files, setFiles] = useState(false); const [made, setMade] = useState<{ code: string; until: number } | null>(null); const [typed, setTyped] = useState(''); const [busy, setBusy] = useState(false);
  if (!on || !online()) return null;
  const name = (h: number) => h === 1 ? $t("app.chat.VibeLink.hour", "1 hour") : h === 24 ? $t("app.chat.VibeLink.day", "1 day") : h === 72 ? $t("app.chat.VibeLink.three", "3 days") : $t("app.chat.VibeLink.week", "7 days");
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const make = () => run(async () => { const who = scope(), r = await call<{ code: string; until: number }>('POST', '/vibe-link', { hours, files }); if (same(who)) setMade(r); });
  const back = () => run(async () => { await call('DELETE', '/vibe-link'); setMade(null); show($t("app.chat.VibeLink.taken_back", "The code no longer works")); });
  const use = () => run(async () => { const who = scope(), c = await call<{ id: string }>('POST', '/vibe-link/use', { code: typed }); if (!same(who)) return; setTyped(''); await chat.loadAll?.(); navigation.navigate('ChatRoom', { id: c.id }); });
  const end = (id: string) => run(async () => { await call('POST', `/vibe-link/${encodeURIComponent(id)}/end`, {}); await chat.loadAll?.(); show($t("app.chat.VibeLink.ended", "That link chat has ended")); });
  const open = convs.filter(c => shown(c.id) && c.link?.mine && c.link.until > Date.now()); const code = made && made.until > Date.now() ? showLinkCode(made.code) : '';
  return <CCard style={{ marginBottom: S.md, gap: S.sm }}>
    <Text style={ct.h3}>{$t("app.chat.VibeLink.title", "Temporary chat link")}</Text>
    <Text style={ct.small}>{$t("app.chat.VibeLink.about", "For a seller, a host or someone you just met. They can chat with you until the time you choose, without becoming a friend.")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{HOURS.map(h => <CChip key={h} label={name(h)} active={hours === h} onPress={() => setHours(h)} />)}</View>
    <CToggleRow label={$t("app.chat.VibeLink.files", "Allow photos and files")} value={files} onChange={setFiles} />
    {code && made ? <><Text style={[ct.h3, { letterSpacing: 3 }]} selectable>{code}</Text>
      <Text style={ct.small}>{$t("app.chat.VibeLink.until", "Works once, until {when}").replace('{when}', dateTime(made.until))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <CBtn small kind="ghost" title={$t("app.chat.VibeLink.copy", "Copy")} onPress={() => { Clipboard.setStringAsync(code).then(() => show($t("app.chat.VibeLink.copied", "Copied"))).catch(() => {}); }} />
        <CBtn small kind="ghost" icon="share" title={$t("app.chat.VibeLink.share", "Share")} onPress={() => { Share.share({ message: $t("app.chat.VibeLink.share_text", "Chat with me on LoopVib Hush with this one-time code: {code}").replace('{code}', code) }).catch(() => {}); }} />
        <CBtn small kind="coral" title={$t("app.chat.VibeLink.take_back", "Take it back")} disabled={busy} onPress={back} /></View></> : null}
    <View style={{ flexDirection: 'row' }}><CBtn small title={code ? $t("app.chat.VibeLink.again", "Make a new code") : $t("app.chat.VibeLink.make", "Make a code")} disabled={busy} onPress={make} /></View>
    <FieldRow>
      <View style={{ flex: 1 }}><CInput label={$t("app.chat.VibeLink.enter", "Got a code?")} placeholder={$t("app.chat.VibeLinkCard.abcde_fgh23", "ABCDE-FGH23")} value={typed} onChangeText={setTyped} autoCapitalize="characters" autoCorrect={false} maxLength={14} /></View>
      <CBtn title={$t("app.chat.VibeLink.use", "Open chat")} disabled={busy || !linkCodeReady(typed)} onPress={use} /></FieldRow>
    {open.map(c => <CRow key={c.id} title={c.title} sub={$t("app.chat.VibeLink.ends", "Ends {when}").replace('{when}', dateTime(c.link!.until))} right={<CBtn small kind="coral" title={$t("app.chat.VibeLink.end", "End now")} disabled={busy} onPress={() => end(c.id)} />} />)}
  </CCard>;
}
