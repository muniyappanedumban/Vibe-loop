// R171 Hush Calls (features.callsHub, OFF): the top of the Ring Log in the redesign — make a call link, plan a call, and your favourites.
// No new call system: the link is Call links (its own switch), planning is the Calendar, favourites are the 1:1 chats you pinned.
// No keypad: Hush calls go to people, not phone numbers.
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { useChat } from './useChat';
import { CCard, CBtn, CAvatar, ct } from './ui';
import { useVaultView } from './vault';
import { shownChat } from '../lib/vaultRules';
import { itemId, useCatalogOn } from '../lib/catalog10k';

export const favourites = (convs: any[], vault: { on: boolean; ready: boolean; ids: readonly string[] }) => convs.filter(c => shownChat(vault, c.id) && c.pinned && !c.group && !c.request && !c.archived && c.members?.[0]).slice(0, 8);

export function CallsTop({ navigation }: { navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any)?.callsHub === true); const linksOn = useConfig(s => (s.cfg.features as any)?.callLinks === true); const planOn = useConfig(s => (s.cfg.features as any)?.callSchedule === true);
  const calOn = useCatalogOn(itemId(35, 1, 1), 'hush');      // the Calendar's own switch (planner M035 "event")
  const vault = useVaultView(); const favs = favourites(useChat(s => s.convs), vault);      // a vaulted chat never shows while the vault is shut
  if (!on) return null;
  return (
    <CCard style={{ marginBottom: 12, gap: 10 }}>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {linksOn ? <CBtn small icon="link" title={$t('app.chat.CallsTop.link', 'Call link')} onPress={() => navigation.navigate('CallLinks')} /> : null}
        {planOn ? <CBtn small kind="ghost" title={$t('app.chat.CallsTop.plan', 'Plan a call')} onPress={() => navigation.navigate('CallPlanNew')} />      // a call card in the chat (callSchedule); else the Calendar's event
          : calOn ? <CBtn small kind="ghost" title={$t('app.chat.CallsTop.plan', 'Plan a call')} onPress={() => navigation.navigate('Calendar')} /> : null}
      </View>
      {favs.length ? <>
        <Text style={ct.small}>{$t('app.chat.CallsTop.favourites', 'Favourites · your pinned chats')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12 }}>
          {favs.map(c => { const p = c.members[0];
            return <Pressable key={c.id} accessibilityRole="button" accessibilityLabel={`${$t('app.chat.CallsTop.call', 'Call')} ${p.name}`} onPress={() => navigation.navigate('Call', { peer: p, media: 'audio' })} style={{ alignItems: 'center', width: 64 }}>
              <CAvatar name={p.name ?? '?'} h={p.hue ?? 180} size={44} /><Text style={ct.tiny} numberOfLines={1}>{p.name}</Text></Pressable>; })}
        </View></> : null}
    </CCard>
  );
}
