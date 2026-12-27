// Handing over a group: asked first, and (features.groupOwnerAccept, OFF) nothing changes until the new owner says yes.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { CBtn, CCard, CRow, ct } from './ui';

type Person = { id: string; name: string }; type Act = (path: string, body: object, ok?: (r: any) => string) => void;
export type OwnerOffer = { to: string; by: string; until: number } | null;

/** The open offer, for the two people it is between: the server tells nobody else. */
export function OfferCard({ offer, owner, members, act, busy }: { offer?: OwnerOffer; owner: boolean; members: Person[]; act: Act; busy: boolean }) {
  if (!offer) return null;
  const who = members.find(m => m.id === (owner ? offer.to : offer.by))?.name ?? '';
  const say = (accept: boolean) => act('owner/answer', { accept }, () => accept ? $t("app.chat.GroupOwner.yours", "You own the group now") : $t("app.chat.GroupOwner.closed", "The offer is closed"));
  return <CCard style={{ marginBottom: 10 }}>
    <Text accessibilityRole="header" style={ct.h3}>{owner ? $t("app.chat.GroupOwner.waiting", "Waiting for the new owner") : $t("app.chat.GroupOwner.asked", "You were asked to own this group")}</Text>
    <Text style={[ct.small, { marginTop: 4 }]}>{who}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
      {owner ? <CBtn small kind="ghost" disabled={busy} title={$t("app.chat.GroupOwner.take_back", "Take it back")} onPress={() => say(false)} />
        : <><CBtn small disabled={busy} title={$t("app.chat.GroupOwner.accept", "Accept")} onPress={() => say(true)} /><CBtn small kind="ghost" disabled={busy} title={$t("app.chat.GroupOwner.no", "No")} onPress={() => say(false)} /></>}
    </View>
  </CCard>;
}

/** One person at a time, with a second tap: the old owner can't take the group back alone. */
export function HandOver({ members, act, busy }: { members: Person[]; act: Act; busy: boolean }) {
  const [sure, setSure] = useState<string | null>(null);
  return <>{members.map(m => <CRow key={m.id} title={m.name} right={sure === m.id
    ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><CBtn small kind="coral" disabled={busy} title={$t("app.chat.GroupOwner.sure", "Yes, hand over")} onPress={() => { setSure(null); act('owner', { uid: m.id }, r => r?.pending ? $t("app.chat.GroupOwner.sent", "They were asked. You stay the owner until they accept.") : `${m.name.split(' ')[0]} ${$t("app.chat.GroupOwner.owns", "owns the group now")}`); }} />
      <CBtn small kind="ghost" title={$t("app.chat.GroupOwner.keep", "Cancel")} onPress={() => setSure(null)} /></View>
    : <CBtn small kind="ghost" disabled={busy} title={$t("app.chat.screens.GroupInfo.make_owner", "Make owner")} onPress={() => setSure(m.id)} />} />)}</>;
}
