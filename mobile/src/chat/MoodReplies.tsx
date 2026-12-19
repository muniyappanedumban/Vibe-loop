// The replies to my Mood in one place, and who sees it (CALLS_15DEC #23, features.moodReplies, OFF). A reply is the message in our chat; answering opens it.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useFeature } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../lib/api';
import { inkOn } from '../lib/contrast';
import { S } from '../theme/tokens';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { patchHush } from './hushPrefs';
import { chat, normStatus, useChat, type Status } from './useChat';
import { CAvatar, CBtn, CCard, CChip, CIconBtn, CToggle, ct, when } from './ui';
import { useShown } from './vault';

type Reply = { id: string; convId: string; user: { id: string; name: string; hue?: number; avatar?: string | null }; text: string; at: number };
const K = 'app.chat.MoodReplies.';
export function MoodReplies({ v, navigation, onChange, names, show }: { v: Status; navigation: any; onChange: (s: Status) => void; names: (a: string) => string; show: (m: string, bad?: boolean) => void }) {
  const circle = useFeature('moodCircle'); const squad = useChat(s => s.friends); const inView = useShown();
  const [items, setItems] = useState<Reply[] | null>(null); const [err, setErr] = useState(false); const [mood, setMood] = useState<{ reply: string; seen: boolean } | null>(null); const [pick, setPick] = useState<string[] | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { setErr(false); call<{ items: Reply[] }>('GET', `/status/${v.id}/replies`).then(r => setItems(r.items)).catch(() => setErr(true)); };
  useEffect(() => { setItems(null); setPick(null); load(); call<any>('GET', '/me/moods/rules').then(r => setMood(r.mood)).catch(() => {}); }, [v.id]);
  const who = (audience: string, audienceIds?: string[]) => { if (busy) return; setBusy(true);
    call<any>('PUT', `/status/${v.id}/audience`, { audience, ...(audienceIds ? { audienceIds } : {}) }).then(r => { setPick(null); onChange(normStatus(r)); show($t(K + 'saved', 'Saved')); chat.loadStatuses().catch(() => {}); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const save = (p: { reply?: string; seen?: boolean }) => { if (busy) return; setBusy(true); patchHush<any>({ mood: p }).then(x => setMood(x.settings.mood)).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const seen = items?.filter(x => inView(x.convId));      // a hidden chat stays hidden here too
  const opts = ['friends', 'close', ...(circle ? ['selected'] : []), 'me']; const label = (a: string) => (a === 'me' ? $t(K + 'only_me', 'Only me') : names(a));
  const row = (title: string, sub: string, value: boolean, on: (x: boolean) => void) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56 }}><View style={{ flex: 1 }}><Text style={{ color: CC.ink, fontSize: vfs(15), fontWeight: '600' }}>{title}</Text><Text style={ct.small}>{sub}</Text></View><CToggle label={title} value={value} onChange={on} /></View>;
  return <View style={{ gap: S.sm }}>
    <Text style={ct.h3} accessibilityRole="header">{$t(K + 'replies', 'Replies')}</Text>
    {err ? <CBtn small kind="ghost" title={$t('app.chat.screens.Mood.try_again', 'Try again')} onPress={load} /> : !seen ? <Text style={ct.small}>{$t('app.chat.screens.Mood.loading', 'Loading…')}</Text> : !seen.length ? <Text style={ct.small}>{$t(K + 'none', 'No replies yet.')}</Text>
      : seen.map(x => <View key={x.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><CAvatar name={x.user.name} h={x.user.hue ?? 190} uri={x.user.avatar} size={38} />
        <View style={{ flex: 1 }}><Text style={[ct.h3, { fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name} <Text style={ct.small}>{when(x.at)}</Text></Text><Text style={{ color: CC.ink }} numberOfLines={3}>{x.text}</Text></View>
        <CIconBtn size={44} name="reply" label={$t(K + 'answer', 'Reply to {name}').replace('{name}', x.user.name)} onPress={() => navigation.navigate('ChatRoom', { id: x.convId, at: x.id, tap: Date.now() })} /></View>)}
    <Text style={[ct.h3, { marginTop: S.sm }]} accessibilityRole="header">{$t(K + 'who', 'Who sees it')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{(opts.includes(v.audience) ? opts : [v.audience, ...opts]).map(a => <CChip key={a} label={label(a)} active={pick ? a === 'selected' : v.audience === a} onPress={() => { if (a === 'selected') { if (!squad.length) chat.loadFriends().catch(() => {}); setPick((v as any).audienceIds ?? []); } else if (a !== v.audience) who(a); else setPick(null); }} />)}</View>
    {pick ? <CCard><Text style={ct.small}>{$t(K + 'pick', 'Pick the friends who can see it')}</Text>{squad.map(f => { const on = pick.includes(f.id); return <Pressable key={f.id} onPress={() => setPick(on ? pick.filter(i => i !== f.id) : [...pick, f.id])} accessibilityRole="checkbox" accessibilityState={{ checked: on }} style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      <CAvatar name={f.name} h={f.hue ?? 190} size={32} /><Text style={[ct.h3, { flex: 1, fontSize: vfs(15) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.name}</Text><View style={{ width: 22, height: 22, borderRadius: 7, borderWidth: 2, borderColor: on ? CC.teal : CC.line, backgroundColor: on ? CC.teal : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{on ? <ChatIcon name="check" size={14} color={inkOn(CC.teal)} /> : null}</View></Pressable>; })}
      <CBtn small title={$t(K + 'save', 'Save')} disabled={!pick.length || busy} onPress={() => who('selected', pick)} /></CCard> : null}
    {mood ? <CCard style={{ paddingVertical: vsp(4) }}>{row($t(K + 'allow', 'Allow replies'), $t(K + 'allow_sub', 'For all your Moods'), mood.reply !== 'nobody', x => save({ reply: x ? 'everyone' : 'nobody' }))}
      {row($t(K + 'seen', 'Show who has seen it'), $t(K + 'seen_sub', 'Off: you can’t see theirs, and they can’t see yours'), mood.seen, x => save({ seen: x }))}</CCard> : null}
  </View>;
}
