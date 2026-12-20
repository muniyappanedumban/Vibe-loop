// RAJI inside Hush (owner 19 Dec, conversational commerce): the entry and card place on the Hush chat list.
// Behind features.rajiHush (OFF; the route answers 404 when off). It calls vibeloop10's POST /rji/hush/find, which never
// searches private chats and never returns ads. Nothing is bought, sent or booked here: a card opens RAJI, where the one
// clear yes (raji_yes) decides.
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../../lib/api';
import { t as $t, useSwitch } from '../../lib/config';
import { vfs, vsp } from '../../theme/tokens';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { CCard, CChip, CInput } from '../ui';

export type HushCard = { type: string; kind: string; id?: string; title?: string; name?: string; about?: string; status?: string; area?: string };
type Found = { cards: HushCard[]; found: boolean; say: string; ask?: string[] };
const K = 'app.chat.night.raji.';

export function HushRaji({ navigation }: { navigation: any }) {
  const on = useSwitch('rajiHush'); const [q, setQ] = useState(''); const [res, setRes] = useState<Found | null>(null); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const find = (kind?: string) => { const s = q.trim(); if (!s || busy) return; setBusy(true);
    call<Found>('POST', '/rji/hush/find', { q: s, ...(kind ? { kind } : {}) }).then(setRes).catch(() => setRes({ cards: [], found: false, say: $t(K + 'off', 'RAJI can’t look right now.') })).finally(() => setBusy(false)); };
  return (
    <CCard style={{ marginBottom: vsp(12), gap: vsp(8) }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(8) }}><ChatIcon name="search" size={18} color={CC.inkSoft} />
        <Text style={{ fontWeight: '800', fontSize: vfs(15), color: CC.ink }}>{$t(K + 'title', 'Ask RAJI')}</Text></View>
      <CInput value={q} onChangeText={setQ} onSubmitEditing={() => find()} returnKeyType="search" placeholder={$t(K + 'hint', 'A product, shop, job, booking or order')} accessibilityLabel={$t(K + 'title', 'Ask RAJI')} />
      {res && !res.cards.length ? <Text style={{ color: CC.inkSoft, fontSize: vfs(13) }}>{res.say}</Text> : null}
      {res?.ask?.length && res.say.includes('?') ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: vsp(6) }}>{res.ask.map(k => <CChip key={k} label={k} onPress={() => find(k)} />)}</View> : null}
      {res?.cards.map((c, i) => <Pressable key={(c.id ?? '') + i} accessibilityRole="button" onPress={() => navigation.navigate('RjiAi', { q: `${c.kind}: ${c.title ?? c.name ?? q}` })}
        style={{ paddingVertical: vsp(8), borderTopWidth: i ? 1 : 0, borderColor: CC.line }}>
        <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontWeight: '700', color: CC.ink, fontSize: vfs(14) }}>{c.title ?? c.name ?? c.kind}</Text>
        <Text numberOfLines={1} style={{ color: CC.inkSoft, fontSize: vfs(12) }}>{[c.type, c.area ?? c.status ?? c.about].filter(Boolean).join(' · ')}</Text>
      </Pressable>)}
    </CCard>
  );
}
