// List E (vibeloop2 0b13adbd): your planned (scheduled) messages sit apart from the chat in a strip. Before its time you can
// edit (not marked edited) or cancel one; one the rules refused at its time (notSent) can only be deleted.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { CCard, CBtn, CInput, ct } from './ui';
import { CC } from './theme';
import { call, online } from '../lib/api';
import { mayGoPlain } from './sealGate'; import { useChat } from './useChat';
import { date as fmtDate, dateTime } from '../lib/locale';
import { onEvent } from '../lib/realtime';

export type Planned = { id: string; text?: string; sendAt: number; notSent?: boolean; kind?: string; enc?: unknown };
/** Planned first by time, the refused ones last (the server already sorts; the app keeps the same rule). */
export const sortPlanned = (xs: Planned[]) => [...xs].sort((a, b) => Number(!!a.notSent) - Number(!!b.notSent) || a.sendAt - b.sendAt);
export function PlannedStrip({ convId }: { convId: string }) {
  const [items, setItems] = useState<Planned[]>([]); const [edit, setEdit] = useState<string | null>(null); const [txt, setTxt] = useState(''); const [err, setErr] = useState('');
  const load = () => { if (online()) call<Planned[]>('GET', `/conv/${convId}/planned`).then(r => setItems(sortPlanned(Array.isArray(r) ? r : (r as any)?.items ?? []))).catch(() => setItems([])); };
  useEffect(() => { load(); const off = onEvent('conv.updated', ev => { if (ev?.convId === convId) load(); }); return () => { off(); }; }, [convId]);
  if (!items.length) return null;
  const save = (m: Planned) => mayGoPlain(useChat.getState().convs.find(c => c.id === convId), 'share').then(() => call('PATCH', `/messages/${m.id}`, { text: txt.trim() })).then(() => { setEdit(null); load(); }).catch(e => setErr(e?.message ?? $t('app.chat.PlannedStrip.not_changed', 'Not changed')));
  const cancel = (m: Planned) => call('DELETE', `/messages/${m.id}`).then(load).catch(e => setErr(e?.message ?? $t('app.chat.PlannedStrip.not_cancelled', 'Not cancelled')));
  return <CCard style={{ marginBottom: 8 }}><View testID="planned-strip">
    <Text style={ct.tiny}>{$t("app.chat.PlannedStrip.planned_only_you_see_these", "PLANNED · ONLY YOU SEE THESE")}</Text>
    {err ? <Text style={[ct.small, { color: '#C62828' }]}>{err}</Text> : null}
    {items.map(m => <View key={m.id} style={{ paddingVertical: vsp(6) }}>
      <Text style={ct.small}>{m.notSent ? 'Not sent — the chat’s rules refused it at its time' : `Sends ${dateTime(m.sendAt)}`}{m.notSent ? ` (${fmtDate(m.sendAt)})` : ''}</Text>
      {edit === m.id ? <><CInput label={$t("app.chat.PlannedStrip.message", "Message")} value={txt} onChangeText={setTxt} maxLength={4000} /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><CBtn small title={$t("app.chat.PlannedStrip.save", "Save")} disabled={!txt.trim()} onPress={() => save(m)} /><CBtn small kind="ghost" title={$t("app.chat.PlannedStrip.back", "Back")} onPress={() => setEdit(null)} /></View></>
        : <Text numberOfLines={2} style={{ color: CC.ink }}>{m.text ?? `(${m.kind ?? 'message'})`}</Text>}
      {edit !== m.id ? <View style={{ flexDirection: 'row', gap: 12, marginTop: 4 }}>
        {!m.notSent && !m.enc && m.text != null ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => { setEdit(m.id); setTxt(m.text ?? ''); }}><Text style={{ color: CC.teal, fontWeight: '700' }}>{$t("app.chat.PlannedStrip.edit", "Edit")}</Text></Pressable> : null}
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => cancel(m)}><Text style={{ color: '#C62828', fontWeight: '700' }}>{m.notSent ? 'Delete' : 'Cancel'}</Text></Pressable></View> : null}
    </View>)}
  </View></CCard>;
}
