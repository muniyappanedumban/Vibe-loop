// E/028 a date shared in a chat (features.myPlans, OFF). It is sent as a Together Timer card, which every app version already shows.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { canNote, coming, isMine } from '../lib/plans';
import { When, said, soon } from '../screens/MyPlans';
import { Field } from '../components/UI';
import { S } from '../theme/tokens';
import { CBtn, CChip, ct } from './ui';
import { CC } from './theme';
import { useChat, type Msg } from './useChat';
import { vaultNow } from './vault';

type Plan = { id: string; owner?: string; title: string; at: number; yearly?: boolean };
const usePlansOn = () => useConfig(s => (s.cfg.features as any).myPlans === true);

/** In the attach sheet: one of my next plans with one tap, or a new date. */
export function EventPick({ onSend }: { onSend: (at: number, title: string) => void }) {
  const me = useSession(s => s.activeId); const [mine, setMine] = useState<Plan[]>([]); const [title, setTitle] = useState(''); const [first] = useState(soon); const [at, setAt] = useState<number | undefined>(first);
  useEffect(() => { setMine([]); if (!online()) return; let live = true; call<{ items: Plan[] }>('GET', '/me/planner/events').then(r => { if (live) setMine(coming((r.items ?? []).filter(e => isMine(e, me)), Date.now())); }).catch(() => {}); return () => { live = false; }; }, [me]);
  return <View style={{ gap: S.sm }}>
    {mine.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{mine.map(e => <CChip key={e.id} icon="clock" label={`${e.title} · ${said(e.at)}`} onPress={() => onSend(e.at, e.title)} />)}</View> : null}
    <Field label={$t("app.chat.EventShare.what", "What is it?")} value={title} onChangeText={setTitle} maxLength={60} /><When future from={first} onChange={setAt} />
    <CBtn small title={$t("app.chat.EventShare.send", "Send the date")} disabled={!title.trim() || at === undefined} onPress={() => onSend(at!, title.trim())} />
  </View>;
}

/** Under a received date. Plans are kept on the server, so the same rule as for notes: never from an encrypted, disappearing, locked or hidden chat. */
export function AddToPlans({ msg, at, title }: { msg: Msg; at: number; title: string }) {
  const on = usePlansOn(); const c = useChat(s => s.convs.find(x => x.id === msg.convId)); const [st, setSt] = useState<'' | 'busy' | 'done' | 'failed'>('');
  if (!on || !c || at <= Date.now() || !canNote(msg, c, vaultNow())) return null;
  const add = () => { if (st === 'busy' || st === 'done') return; setSt('busy'); const who = scope(); call('POST', '/me/planner/events', { title: title.trim().slice(0, 120) || $t("app.chat.EventShare.date", "Date"), at, kind: 'event' }).then(() => { if (same(who)) setSt('done'); }, () => { if (same(who)) setSt('failed'); }); };
  return <View style={{ marginTop: S.sm, gap: 4, alignItems: 'flex-start' }}>
    {st === 'done' ? <Text style={[ct.small, { color: msg.from === 'me' ? '#fff' : CC.ink }]}>{$t("app.chat.EventShare.added", "It’s in your plans.")}</Text> : <CBtn small kind="ghost" disabled={st === 'busy'} title={$t("app.chat.EventShare.add", "Add to my plans")} onPress={add} />}
    {st === 'failed' ? <Text accessibilityRole="alert" style={[ct.small, { color: msg.from === 'me' ? '#fff' : CC.ink }]}>{$t("app.chat.EventShare.failed", "That didn’t work. Try again.")}</Text> : null}
  </View>;
}
