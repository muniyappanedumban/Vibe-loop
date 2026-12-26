// Sends a few words made in the app (a kolam, a beat) into a chat the person picks. Sealed where that chat is sealed (chat.sendWords).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { same, scope } from '../lib/accountScope';
import { shownChat } from '../lib/vaultRules';
import { Btn, Row } from '../components/UI';
import { chat, useChat } from '../chat/useChat';
import { PartEnd } from '../chat/PartEnd';
import { useVaultView } from '../chat/vault';
import { wordsOf } from '../ideas/kit';
import { S, T } from '../theme/tokens';

const K = 'app.engines.SendTo.';
export function SendTo({ words, onDone }: { words: string; onDone: (said: string) => void }) {
  const convs = useChat(s => s.convs), vault = useVaultView(); const [busy, setBusy] = useState(false), [err, setErr] = useState(''), [all, setAll] = useState(false);
  useEffect(() => { chat.ensure(); }, []);
  const open = convs.filter(c => shownChat(vault, c.id) && !c.request && !c.archived && c.canPost !== false), list = open.slice(0, all ? 200 : 6);
  const send = async (c: { id: string; title: string }) => { if (busy) return; setBusy(true); setErr(''); const who = scope(); try { await chat.sendWords(c.id, words); if (same(who)) onDone(`${$t(K + 'sent', 'Sent to')} ${c.title}`); } catch (e) { setErr(wordsOf(e)); } finally { setBusy(false); } };
  return <View style={{ alignSelf: 'stretch', gap: S.xs }}>
    {err ? <Text accessibilityRole="alert" style={T.small}>{err}</Text> : null}
    {list.map(c => <Row key={c.id} icon={c.group ? 'users' : 'chat'} title={c.title} onPress={busy ? undefined : () => send(c)} />)}
    {!list.length ? <PartEnd part="convs" none={<Text style={T.small}>{$t(K + 'none', 'No chats yet. Start one in Hush first.')}</Text>} /> : null}
    {!all && open.length > 6 ? <Btn small kind="ghost" title={$t(K + 'more', 'More chats')} onPress={() => setAll(true)} style={{ alignSelf: 'flex-start' }} /> : null}</View>;
}
