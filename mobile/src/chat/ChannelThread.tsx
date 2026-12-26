// Part 14 channelThreads (owner OK 19 Dec, OFF): comments under a channel post. Server: channel_threads.py.
// Folded until tapped; the channel owner turns comments on for the channel (ThreadsToggle).
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../lib/api';
import { flash } from '../lib/flash';
import { t as $t, useSwitch } from '../lib/config';
import { vfs, vsp } from '../theme/tokens';
import { CC } from './theme';
import { CInput, CToggleRow, ct, when } from './ui';

type Cm = { id: string; text: string; at: number; replyTo: string | null; mine: boolean; byOwner: boolean; by: { name: string } | null };
const K = 'app.chat.ChannelThread.';

export function ThreadsToggle({ cid, mine }: { cid: string; mine: boolean }) {
  const on = useSwitch('channelThreads'); const [v, setV] = useState<boolean | null>(null);
  if (!on || !mine) return null;
  return <CToggleRow label={$t(K + 'allow', 'Readers can comment')} value={!!v} onChange={x => call<{ on: boolean }>('PUT', `/channels/${cid}/threads`, { on: x }).then(r => setV(r.on)).catch((e: any) => flash(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err'))} />;
}

export function ChannelThread({ cid, pid, owner }: { cid: string; pid: string; owner: boolean }) {
  const on = useSwitch('channelThreads'); const [open, setOpen] = useState(false); const [d, setD] = useState<{ on: boolean; items: Cm[] } | null>(null);
  const [text, setText] = useState(''); const [reply, setReply] = useState<Cm | null>(null);
  if (!on) return null;
  const base = `/channels/${cid}/posts/${pid}/comments`;
  const load = () => call<{ on: boolean; items: Cm[] }>('GET', base).then(setD).catch(() => setD({ on: false, items: [] }));
  const send = () => { const s = text.trim(); if (!s) return; call('POST', base, { text: s, ...(reply ? { replyTo: reply.id } : {}) }).then(() => { setText(''); setReply(null); load(); }).catch((e: any) => flash(e?.message || $t('app.ux6.not_sent', 'Not sent. Try again.'), 'err')); };
  if (!open) return <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => { setOpen(true); load(); }} style={{ marginTop: vsp(8) }}><Text style={[ct.small, { color: CC.teal, fontWeight: '700' }]}>{$t(K + 'open', 'Comments')}</Text></Pressable>;
  if (d && !d.on) return <Text style={[ct.tiny, { marginTop: vsp(8) }]}>{$t(K + 'off', 'Comments are off in this channel.')}</Text>;
  return (
    <View style={{ marginTop: vsp(8), gap: vsp(6) }}>
      {(d?.items ?? []).map(c => <View key={c.id} style={{ paddingLeft: c.replyTo ? vsp(14) : 0 }}>
        <Text style={{ color: CC.ink, fontSize: vfs(13) }}><Text style={{ fontWeight: '700', color: CC.ink }}>{c.by?.name ?? $t(K + 'someone', 'Someone')}{c.byOwner ? ' ✓' : ''}: </Text>{c.text}</Text>
        <View style={{ flexDirection: 'row', gap: vsp(12) }}>
          <Text style={ct.tiny}>{when(c.at)}</Text>
          <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityRole="button" onPress={() => setReply(c)}><Text style={[ct.tiny, { color: CC.teal }]}>{$t(K + 'reply', 'Reply')}</Text></Pressable>
          {c.mine || owner ? <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityRole="button" onPress={() => call('DELETE', `${base}/${c.id}`).then(load).catch((e: any) => flash(e?.message || $t("app.ux6.not_removed", "Not removed. Try again."), 'err'))}><Text style={[ct.tiny, { color: CC.coral }]}>{$t(K + 'remove', 'Remove')}</Text></Pressable> : null}
        </View></View>)}
      {reply ? <Text style={ct.tiny}>{$t(K + 'replying', 'Replying to {name}').replace('{name}', reply.by?.name ?? '')} · <Text onPress={() => setReply(null)} style={{ color: CC.coral }}>{$t(K + 'cancel', 'Cancel')}</Text></Text> : null}
      <CInput value={text} onChangeText={setText} onSubmitEditing={send} returnKeyType="send" maxLength={500} placeholder={$t(K + 'write', 'Add a comment')} accessibilityLabel={$t(K + 'write', 'Add a comment')} />
    </View>
  );
}
