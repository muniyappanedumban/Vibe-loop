// Sharing a Glow post (simple mode): the top of the one share page. Other apps first, then my friends and people I follow who have no Glow chat yet;
// the Glow chats themselves are listed under it by ShareToChat. A pair has ONE chat: if theirs is in Hush, the post goes there and the page says so.
import React, { useState } from 'react';
import { Text } from 'react-native';
import { t as $t } from '../lib/config';
import { creator, useSocial } from '../store/useSocial';
import { shareOutside } from '../screens/Micro';
import { chat, useChat } from './useChat';
import { peopleToShare } from '../lib/sharePeople';
import { CBtn, CRow, ct } from './ui';


type Props = { id: string; text?: string; type: 'post' | 'loop' | 'mood' | 'profile' | 'learn'; note: string; shown: (convId: string) => boolean; onSent: (name: string, inHush: boolean) => void; onError: (m: string) => void };
export function GlowShareTop({ id, text, type, note, shown, onSent, onError }: Props) {
  const following = useSocial(s => s.following); const blocked = useSocial(s => s.blocked); const convs = useChat(s => s.convs); const friends = useChat(s => s.friends); const ready = useChat(s => s.ready); const [busy, setBusy] = useState<string | null>(null);
  const people = ready ? peopleToShare(following, blocked, convs, shown, friends.map(f => f.id)) : [];
  const send = (uid: string, name: string) => { if (busy) return; setBusy(uid);
    chat.newConv([uid], undefined, 'glow').then(c => chat.share(c.id, type, id, note).then(() => onSent(name, c.module !== 'glow'))).catch((e: any) => onError(e?.message ?? $t('app.chat.GlowShareTop.failed', 'Not sent. Please try again.'))).finally(() => setBusy(null)); };
  return <>
    {type === 'post' ? <CBtn kind="ghost" icon="send" title={$t('app.chat.GlowShareTop.other_apps', 'Share in another app')} style={{ marginVertical: 12 }} onPress={() => { useSocial.getState().share(id); shareOutside({ id, text: text ?? '' }); }} /> : null}
    {people.length ? <Text style={[ct.small, { fontWeight: '700', marginTop: 8 }]} accessibilityRole="header">{$t('app.chat.GlowShareTop.friends_and_following', 'Friends and people you follow')}</Text> : null}
    {people.map(uid => { const p = friends.find(f => f.id === uid) ?? creator(uid); return <CRow key={uid} icon="friends" title={p.name} sub={busy === uid ? $t('app.chat.GlowShareTop.sending', 'Sending…') : p.handle} onPress={() => send(uid, p.name)} />; })}
  </>;
}
