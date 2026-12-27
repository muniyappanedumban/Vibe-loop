// Party (owner approved the preview, 15 Dec): join with a code, answer invites, choose who may invite me. Backend party_plus.py, all OFF.
import { TourSpot } from '../components/Tour';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useFeature } from '../lib/config';
import { call } from '../lib/api';
import { Screen, Header, Card, Field, Btn, LoadError, Row, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { S, T } from '../theme/tokens';

const K = 'app.screens.PartyJoin.';
type Invite = { convId: string; title: string; from: { name: string } };

export function PartyJoin({ navigation, route }: any) {
  const joinOn = useFeature('partyJoin'), inviteOn = useFeature('partyInvite'), main = useFeature('watchParty');
  const [code, setCode] = useState<string>(route?.params?.code ?? ''); const [invites, setInvites] = useState<Invite[]>([]); const [who, setWho] = useState<string | null>(null); const [bad, setBad] = useState(false);
  const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  // Who may invite me is shown only once the server has told it: a guess would be a wrong privacy setting on the screen.
  const load = () => { setBad(false); call<any>('GET', '/me/party/invites').then(r => setInvites(r.invites ?? [])).catch(() => setBad(true)); call<any>('GET', '/me/party/prefs').then(r => setWho(r.invite)).catch(() => setBad(true)); };
  useEffect(() => { if (main && inviteOn) load(); }, [main, inviteOn]);
  const join = async () => { setBusy(true); try { const r = await call<any>('POST', '/party/join', { code }); if (r.state === 'in') navigation.replace('WatchParty', { convId: r.convId }); else show($t(K + 'asked', 'Asked to join. The host will let you in.')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const answer = async (i: Invite, yes: boolean) => { try { const r = await call<any>('POST', `/me/party/invites/${i.convId}`, { yes }); setInvites(x => x.filter(v => v.convId !== i.convId)); if (yes && r.convId) navigation.navigate('WatchParty', { convId: r.convId }); } catch (e: any) { show(e.message, 'err'); } };
  const pick = (v: string) => { const was = who; setWho(v); call('PUT', '/me/party/prefs', { invite: v }).catch((e: any) => { setWho(was); show(e.message, 'err'); }); };      // not saved: the button goes back to what is true
  if (!main || (!joinOn && !inviteOn)) return <Screen><Header title={$t(K + 'title', 'Party')} /><OffNote text={$t(K + 'off', 'Party is switched off.')} of={['watchParty', 'partyJoin', 'partyInvite']} /></Screen>;
  return <Screen><Header title={$t(K + 'title', 'Party')} sub={$t(K + 'sub', 'Watch together at the same moment')} />
    {joinOn ? <Card><Field label={$t(K + 'code', 'Party code')} value={code} onChangeText={v => setCode(v.toUpperCase())} autoCapitalize="characters" maxLength={12} />
      <TourSpot id="party.join"><Btn title={$t(K + 'join', 'Ask to join')} disabled={busy || code.trim().length < 4} onPress={join} style={{ marginTop: S.sm }} /></TourSpot></Card> : null}
    {inviteOn ? <>
      {bad ? <LoadError msg={$t(K + 'load_failed', 'Your invites and your choice could not be loaded.')} onRetry={load} style={{ marginTop: S.md }} /> : null}
      {invites.length ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'invites', 'Invites')}</Text>
        {invites.map(i => <View key={i.convId} style={{ marginTop: S.sm }}><Row icon="users" title={i.title || $t(K + 'a_party', 'A party')} sub={i.from.name} />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t(K + 'accept', 'Join')} onPress={() => answer(i, true)} /><Btn small kind="ghost" title={$t(K + 'decline', 'No thanks')} onPress={() => answer(i, false)} /></View></View>)}</Card> : null}
      <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'who', 'Who can invite me')}</Text>
        <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm, flexWrap: 'wrap' }}>{[['everyone', $t(K + 'who_everyone', 'Everyone')], ['contacts', $t(K + 'who_contacts', 'My contacts')], ['nobody', $t(K + 'who_nobody', 'Nobody')]].map(([v, l]) => <Btn key={v} small kind={who === v ? 'prism' : 'ghost'} title={l} onPress={() => pick(v)} />)}</View>
        <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'who_note', 'Invites by mobile number reach you only if you allow them, and you always choose to join. Nobody is told whose number it is.')}</Text></Card>
    </> : null}
    {toast}
  </Screen>;
}
