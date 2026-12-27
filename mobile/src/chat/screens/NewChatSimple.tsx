// Simple version, New chat (owner, 13 Dec): opens on the people you know. Tap one and write; "New group" turns the same list into ticks.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../../lib/api';
import { t as $t, useConfig, useLimit } from '../../lib/config';
import { S } from '../../theme/tokens';
import { StartRoom } from '../CommunityTools';
import { CBtn, CCard, CChip, CHeader, CIconBtn, CInput, CRow, CScreen, ct, useCToast } from '../ui';
import { ChatIcon } from '../ChatIcon';
import { CC } from '../theme';
import { PeopleFinder } from '../PeopleFinder';
import type { Person } from '../people';
import { GuestTime, useGuestOn } from '../GuestTime';
import { addGuests } from '../guestTimes';
import { chat, useChat } from '../useChat';
import { allMembers, memberTotal, partOfMembers } from '../groupMembers';

const K = 'app.chat.screens.NewChatSimple.';
/** addTo: the group that gets the ticked people. */
export default function NewChatSimple({ navigation, glow, addTo }: { navigation: any; glow: boolean; addTo?: string }) {
  const [group, setGroup] = useState(!!addTo); const [pick, setPick] = useState<Person[]>([]); const [name, setName] = useState(''); const [busy, setBusy] = useState(false);
  const { toast, show } = useCToast(); const most = useLimit('maxGroupSize', 50);
  const to = useChat(s => (addTo ? s.convs.find(c => c.id === addTo) : undefined)); const [all, setAll] = useState<string[] | null>(null); const inGroup = all ?? to?.members.map(m => m.id);
  useEffect(() => { if (to && partOfMembers(to)) allMembers(to).then(x => setAll(x.map(m => m.id))).catch(() => {}); }, [to?.id, to?.memberCount]);   // a big group: the list has only its first members
  const fail = (e: any) => { show(e?.message ?? $t(K + 'failed', 'The chat could not be opened. Try again.'), true); setBusy(false); };
  const open = (ids: string[], title?: string) => { if (busy) return; setBusy(true); chat.newConv(ids, title, glow ? 'glow' : 'hush').then(c => navigation.replace('ChatRoom', { id: c.id, write: true })).catch(fail); };
  const tick = (p: Person) => { if (pick.some(x => x.id === p.id)) return setPick(pick.filter(x => x.id !== p.id)); if (pick.length + (to ? memberTotal(to) : 1) >= most) return show($t(K + 'full', 'This group is full'), true); setPick([...pick, p]); };
  const guests = useGuestOn(), [mins, setMins] = useState<number | null>(null);
  const forAWhile = async () => { if (busy || !mins) return; setBusy(true); const r = await addGuests(pick.map(p => p.id), mins, (uid, minutes) => call('POST', `/conv/${addTo}/guests`, { uid, minutes }));
    chat.loadAll().catch(() => {}); if (!r.left.length) return navigation.goBack(); setPick(pick.filter(p => r.left.includes(p.id))); fail({ message: r.why }); };
  const add = () => { if (busy) return; if (guests && mins) { forAWhile(); return; } setBusy(true); call('POST', `/conv/${addTo}/members`, { ids: pick.map(p => p.id) }).then(() => { chat.loadAll().catch(() => {}); navigation.goBack(); }).catch(fail); };
  const selfOn = useConfig(s => (s.cfg.features as any).selfChat === true) && !glow;   // "Message yourself" is a Hush chat
  const mine = () => { if (busy) return; setBusy(true); call<{ id: string }>('POST', '/conv/self').then(async c => { await chat.refreshConvs(); navigation.replace('ChatRoom', { id: c.id, write: true }); }).catch(fail); };
  const title = addTo ? $t(K + 'add_people', 'Add people') : group ? $t(K + 'new_group', 'New group') : $t(K + 'title', 'New chat');
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={title} onBack={group && !addTo ? () => { setGroup(false); setPick([]); } : undefined} right={group ? undefined : <View style={{ flexDirection: 'row', gap: S.sm }}>
        <CIconBtn size={44} name="scan" label={$t(K + 'scan', 'Scan a code')} onPress={() => navigation.navigate('QrJoin')} />
        <CIconBtn size={44} name="qr" label={$t(K + 'my_code', 'My code')} onPress={() => navigation.navigate('MyCode')} /></View>} />
      {group && pick.length ? <CCard style={{ marginBottom: S.md }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{pick.map(p => <CChip key={p.id} icon="close" label={p.name} onPress={() => tick(p)} />)}</View>
        {addTo ? <GuestTime value={mins} onChange={setMins} /> : null}
        {addTo ? <CBtn icon="plus" title={$t(K + 'add_now', 'Add to the group')} disabled={busy} onPress={add} /> : <>
          <CInput label={$t(K + 'group_name', 'Group name')} value={name} onChangeText={setName} maxLength={80} />
          {pick.length < 2 ? <Text style={[ct.small, { marginBottom: S.sm }]}>{$t(K + 'two', 'Pick at least two people.')}</Text> : null}
          <CBtn icon="friends" title={$t(K + 'create', 'Create group')} disabled={busy || pick.length < 2} onPress={() => open(pick.map(p => p.id), name.trim() || $t(K + 'new_group', 'New group'))} /></>}
      </CCard> : null}
      <PeopleFinder navigation={navigation} glow={glow} hide={inGroup} onPick={group ? tick : p => open([p.id])} right={group ? p => { const on = pick.some(x => x.id === p.id); return <View accessibilityLabel={on ? $t(K + 'picked', 'Picked') : $t(K + 'not_picked', 'Not picked')}><ChatIcon name={on ? 'check' : 'plus'} size={20} color={on ? CC.teal : CC.inkSoft} /></View>; } : undefined}
        note={group ? $t(K + 'group_note', 'They are asked before they join your group.') : $t(K + 'request_note', 'Your first message reaches them as a request.')}>
        {group ? null : <CCard style={{ marginBottom: S.lg }}><CRow icon="friends" title={$t(K + 'new_group', 'New group')} onPress={() => setGroup(true)} />
          {glow ? null : <StartRoom navigation={navigation} show={show} />}
          {selfOn ? <CRow icon="star" title={$t('app.chat.screens.Chats.message_yourself', 'Message yourself')} sub={$t('app.chat.screens.Chats.notes_links_and_files_only_you_see', 'Notes, links and files only you see')} onPress={mine} /> : null}</CCard>}
      </PeopleFinder>
    </CScreen>{toast}</View>
  );
}
