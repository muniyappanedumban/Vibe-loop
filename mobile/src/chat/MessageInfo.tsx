// Who got and who read a message I sent (GET /messages/{id}/info; features.messageInfo, OFF).
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { Ev } from '../lib/motionEvent';
import { same, scope } from '../lib/accountScope';
import { dateTime } from '../lib/locale';
import { CBtn, ct } from './ui';
import type { Msg } from './useChat';

type Person = { userId: string; name: string; deliveredAt: number | null; readAt: number | null };
type Answer = { items: Person[]; members: number; readCount: number; deliveredCount: number; youSeeRead: boolean };
export function MessageInfo({ m, onClose }: { m: Msg; onClose: () => void }) {
  const [a, setA] = useState<Answer | null>(null); const [err, setErr] = useState<string | null>(null); const [again, setAgain] = useState(0);
  useEffect(() => { let live = true; const mine = scope(); setErr(null);
    call<Answer>('GET', `/messages/${encodeURIComponent(m.id)}/info`).then(r => { if (live && same(mine)) setA(r); })
      .catch(e => { if (live && same(mine)) setErr(e?.message ?? $t("app.chat.MessageInfo.failed", "This couldn't be loaded.")); });
    return () => { live = false; }; }, [m.id, m.status, again]);
  const says = (p: Person) => p.readAt ? `${$t("app.chat.MessageInfo.read", "Read")} · ${dateTime(p.readAt)}` : p.deliveredAt ? `${$t("app.chat.MessageInfo.delivered", "Delivered")} · ${dateTime(p.deliveredAt)}` : $t("app.chat.MessageInfo.waiting", "Not delivered yet");
  return <Ev motionKey="hush.message_info" kind="rise">
    <Text accessibilityRole="header" style={ct.h3}>{$t("app.chat.MessageInfo.title", "Message info")}</Text>
    <Text style={[ct.small, { marginTop: 4 }]}>{$t("app.chat.MessageInfo.sent", "Sent")} · {dateTime(m.at)}</Text>
    {err ? <><Text accessibilityRole="alert" style={[ct.small, { marginVertical: 8 }]}>{err}</Text><CBtn small kind="ghost" title={$t("app.chat.MessageInfo.again", "Try again")} onPress={() => setAgain(n => n + 1)} /></>
      : !a ? <Text style={[ct.small, { marginVertical: 8 }]}>{$t("app.chat.MessageInfo.loading", "Loading…")}</Text> : <>
        {a.members > 1 ? <Text style={ct.small}>{$t("app.chat.MessageInfo.delivered", "Delivered")} {a.deliveredCount}/{a.members}{a.youSeeRead ? ` · ${$t("app.chat.MessageInfo.read", "Read")} ${a.readCount}/${a.members}` : ''}</Text> : null}
        {a.youSeeRead ? null : <Text style={[ct.small, { marginTop: 4 }]}>{$t("app.chat.MessageInfo.off", "Your read receipts are off, so you don't see who has read it.")}</Text>}
        <ScrollView style={{ maxHeight: 260, marginVertical: 8 }}>{a.items.map(p => <View key={p.userId} accessible style={{ paddingVertical: vsp(6) }}><Text style={[ct.h3, { fontSize: vfs(14) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.name}</Text><Text style={ct.small}>{says(p)}</Text></View>)}</ScrollView>
      </>}
    <CBtn small kind="ghost" title={$t("app.chat.MessageInfo.close", "Close")} onPress={onClose} />
  </Ev>;
}
