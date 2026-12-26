// P18 "Edit history" and P02 "Forwarded" in Hush. The server leaves the fields out while its switches (features.editHistory, features.forwardLabel) are OFF.
import { sayWith } from '../lib/sayWith';
import { vsp } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { CBtn, ct } from './ui';
import { CC } from './theme';
import { shortWords } from './shortWords';
import type { Msg } from './useChat';
import { dateTime } from '../lib/locale';
type Answer = { versions: { text: string; at: number }[]; current: string };
const when = (at: number) => dateTime(new Date(at), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
/** The texts a message had before, newest first. Closes with the message: an unsent one shows nothing. */
export function EditHistory({ m, copy, onClose }: { m: Msg; /** may texts be copied (admin's chatCopy) */ copy: boolean; onClose: () => void }) {
  const [a, setA] = useState<Answer | null>(null); const [err, setErr] = useState(false); const [again, setAgain] = useState(0);
  useEffect(() => { let live = true; const mine = scope(); setErr(false); setA(null);
    call<Answer>('GET', `/messages/${encodeURIComponent(m.id)}/edits`).then(r => { if (live && same(mine)) setA(r); }).catch(() => { if (live) setErr(true); });
    return () => { live = false; }; }, [m.id, m.editCount, m.text, again]);
  return <>
    <Text accessibilityRole="header" style={ct.h3}>{$t("app.chat.EditHistory.title", "Edit history")}</Text>
    {err ? <><Text accessibilityRole="alert" style={ct.small}>{$t("app.chat.EditHistory.failed", "Couldn't load the earlier texts.")}</Text><CBtn small kind="ghost" title={$t("app.chat.EditHistory.again", "Try again")} onPress={() => setAgain(n => n + 1)} /></>
      : !a ? <Text style={ct.small}>{$t("app.chat.EditHistory.loading", "Loading…")}</Text>
      : m.deleted || !a.versions.length ? <Text style={ct.small}>{$t("app.chat.EditHistory.none", "No earlier texts.")}</Text>
      : <ScrollView style={{ maxHeight: 260 }}>{[...a.versions].reverse().map((v, i) => <View key={`${v.at}-${i}`} style={{ marginTop: 8 }}>
          <Text style={ct.small}>{sayWith($t('app.chat.EditHistory.until', "Until {x}"), when(v.at))}</Text><Text selectable={copy} style={{ color: CC.ink, lineHeight: 21 }}>{shortWords(v.text)}</Text></View>)}</ScrollView>}
    <CBtn small kind="ghost" title={$t("app.chat.EditHistory.close", "Close")} onPress={onClose} />
  </>;
}
/** Said where a person edits, before they send it (vibeloop5's condition for switching edit history on). A planned message nobody has seen has no history. */
export function EditNotice({ m }: { m: Msg | null }) {
  const on = useConfig(s => (s.cfg.features as any).editHistory === true);
  return on && m && !(m.sendAt && m.sendAt > Date.now()) ? <Text style={[ct.small, { paddingHorizontal: vsp(12), paddingBottom: vsp(4) }]}>{$t("app.chat.EditHistory.notice", "Others in this chat can see the earlier text.")}</Text> : null;
}
export const forwardedWords = (m: Pick<Msg, 'forwarded' | 'forwardedMany' | 'deleted'>): string => m.deleted || !m.forwarded ? '' : m.forwardedMany ? $t("app.chat.EditHistory.forwarded_many", "Forwarded many times") : $t("app.chat.EditHistory.forwarded", "Forwarded");
