/* L736 Inside Joke (tab vibeloop6): a group's own sticker labels, seen only by its members. features.groupStickers, strict OFF.
   Drop it into a group screen as <GroupStickers cid={id} onPick={s => …} />; it draws nothing while the switch is off.
   A label = short words on one of our drawn arts (CanvasArt). Who added one, or a group admin, can remove it. */
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { ARTS } from '../lib/layers';
import { CanvasArt } from '../components/CanvasArt';
import { CBtn, ct } from './ui';

export type GroupSticker = { id: string; text: string; art?: string; moji?: number; mine: boolean; at: number };

export function GroupStickers({ cid, onPick }: { cid: string; onPick?: (s: GroupSticker) => void }) {
  const on = useConfig(s => (s.cfg.features as any)?.groupStickers === true);
  const [items, setItems] = useState<GroupSticker[]>([]); const [text, setText] = useState(''); const [art, setArt] = useState<string>(ARTS[0]); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { if (on && online()) call<any>('GET', `/conv/${cid}/stickers`).then(r => setItems(r.items ?? [])).catch(() => setItems([])); };
  useEffect(load, [on, cid]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return null;
  const add = () => { const t = text.trim(); if (!t) return; setBusy(true); setErr(null);
    call('POST', `/conv/${cid}/stickers`, { text: t, art }).then(() => { setText(''); load(); }).catch((e: any) => setErr(e?.message ?? $t('app.chat.GroupStickers.not_added', 'Not added'))).finally(() => setBusy(false)); };
  return <View style={{ gap: 8 }}>
    <Text style={ct.h3}>{$t("app.chat.GroupStickers.title", "Inside jokes")}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
      {items.map(s => <Pressable key={s.id} onPress={() => onPick?.(s)} onLongPress={() => call('DELETE', `/conv/${cid}/stickers/${s.id}`).then(load).catch((e: any) => setErr(e?.message ?? $t('app.chat.GroupStickers.not_removed', 'Not removed')))}
        accessibilityRole="button" accessibilityLabel={s.text} accessibilityHint={$t("app.chat.GroupStickers.hint", "Hold to remove")} style={{ alignItems: 'center', width: 76 }}>
        {s.art ? <CanvasArt art={s.art} size={48} /> : null}<Text style={ct.small} numberOfLines={2}>{s.text}</Text></Pressable>)}
    </ScrollView>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
      {ARTS.map(a => <Pressable key={a} onPress={() => setArt(a)} accessibilityRole="radio" accessibilityState={{ checked: art === a }} accessibilityLabel={a} style={{ padding: 4, borderRadius: 10, borderWidth: art === a ? 2 : 0, borderColor: '#2F45F5' }}><CanvasArt art={a} size={32} /></Pressable>)}
    </ScrollView>
    <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
      <TextInput value={text} onChangeText={setText} maxLength={24} placeholder={$t("app.chat.GroupStickers.placeholder", "Words for the sticker")} accessibilityLabel={$t("app.chat.GroupStickers.placeholder", "Words for the sticker")} style={{ flex: 1, minHeight: 44, paddingVertical: 0, borderWidth: 1, borderColor: '#C9D0DC', borderRadius: 10, paddingHorizontal: 10 }} />
      <CBtn small title={$t("app.chat.GroupStickers.add", "Add")} disabled={busy || !text.trim()} onPress={add} />
    </View>
    {err ? <Text accessibilityRole="alert" style={ct.small}>{err}</Text> : null}
  </View>;
}
