// O3: find people you know by their phone number (features.contactMatch, strict OFF). Both sides have to want it; numbers are typed here, or ticked in the phone's contacts (ContactPicker, contactsPicker OFF).
import { t as $t, useConfig, useFeature, useLimit, useSwitch } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Field, Btn, Toggle, LoadState, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { chat } from '../chat/useChat';
import { typedNumbers } from '../lib/typedNumbers';
import { useRajiMine } from '../lib/rajiMine';
import { canPick, ContactPicker } from '../components/ContactPicker';

type P = { id: string; handle: string; name: string; verified: boolean; friend?: boolean; requested?: boolean; following?: boolean };
/** Another account starts afresh: nothing of the last one's stays on the screen. */
export function FindByNumber({ navigation, route }: any) { const me = useSession(s => s.activeId); return <Numbers key={me ?? ''} navigation={navigation} glow={route?.params?.module === 'glow'} who={typeof route?.params?.who === 'string' ? route.params.who : undefined} />; }

function Numbers({ navigation, glow, who }: any) {
  const oneWay = useConfig(c => (c.cfg.features as any).contactLookOneWay === true);      // the admin lets people look without being findable themselves (OFF)
  const open = useConfig(c => (c.cfg.features as any).contactMatch === true);
  const pickOn = useSwitch('contactsPicker') && canPick; const [picking, setPicking] = useState(false);      // R172/R183 (owner OK 12 Dec): choose from the phone's contacts, OFF
  const most = useLimit('contactNumbersLook', 500); const aDay = useLimit('contactLooksDay', 5); const invite = useFeature('inviteAttribution'); const raji = useRajiMine(useFeature('raji01'));
  const [on, setOn] = useState<boolean | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [text, setText] = useState(''); const [found, setFound] = useState<P[] | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<any>('GET', '/me/contacts/findable').then(r => setOn(r.on)).catch(e => setErr(e.message)); };
  usePulled(load); useEffect(load, []);
  const change = (v: boolean) => { if (busy) return; setBusy(true); call<any>('PUT', '/me/contacts/findable', { on: v }).then(r => { setOn(r.on); if (!r.on && !oneWay) setFound(null); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const phones = typedNumbers(text, most);
  const mark = (id: string, is: Partial<P>) => setFound(l => l && l.map(x => (x.id === id ? { ...x, ...is } : x)));
  const addFriend = (p: P) => { if (busy) return; setBusy(true); call<any>('POST', '/friends/request', { handle: p.handle.replace(/^@/, '') }).then(() => { mark(p.id, { requested: true }); show($t("app.screens.FindByNumber.request_sent", "Request sent")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const message = (p: P) => { if (busy) return; setBusy(true); chat.newConv([p.id], undefined, glow ? 'glow' : 'hush').then(c => navigation.navigate('ChatRoom', { id: c.id, write: true })).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const follow = (p: P) => { if (busy) return; setBusy(true); call<any>('POST', `/edges/follow/${p.id}`).then(() => { mark(p.id, { following: true }); show($t("app.screens.FindByNumber.following", "Following")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const wipe = () => { if (busy) return; setBusy(true); call<any>('DELETE', '/me/contacts/data').then(() => { setOn(false); setFound(null); show($t("app.screens.FindByNumber.deleted", "Your matching data is deleted")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const find = (list: string[]) => { if (busy) return; setBusy(true); setFound(null); call<any>('POST', '/me/contacts/match', { phones: list }).then(r => { setFound(r.items); setText(''); setPicking(false); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const label = $t("app.screens.FindByNumber.let_people_find_me", "Let people find me by my number");
  if (picking) return <View style={{ flex: 1 }}><ContactPicker first={who} most={most} busy={busy} onFind={find} onBack={() => setPicking(false)} />{toast}</View>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.FindByNumber.title", "Find people by number")} />
      {on === null ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
        <Card style={{ marginBottom: 12 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Text style={[T.body, { flex: 1 }]}>{label}</Text><Toggle label={label} value={on} onChange={change} /></View>
          <Text style={[T.small, { marginTop: 8 }]}>{oneWay ? $t("app.screens.FindByNumber.your_choice", "You choose whether people who have your number can find you. Nobody sees your number.") : $t("app.screens.FindByNumber.both_ways", "It works both ways: you can find people who turned this on too. Nobody sees your number.")}</Text>
        </Card>
        {(on || oneWay) && open && found ? <Card style={{ marginBottom: 12 }}><Text accessibilityRole="header" accessibilityLiveRegion="polite" style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.FindByNumber.on_loopvib", "On LoopVib: {n}").replace('{n}', String(found.length))}</Text>{found.length ? found.map(p => <View key={p.id}>
            <Row icon="user" title={p.name + (p.verified ? ' ✓' : '')} sub={'@' + p.handle.replace(/^@/, '')} onPress={() => navigation.push('CreatorProfile', { id: p.id })} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
              <Btn small title={$t("app.screens.FindByNumber.message", "Message")} disabled={busy} onPress={() => message(p)} />
              {p.friend ? null : <Btn small title={p.requested ? $t("app.screens.FindByNumber.request_sent", "Request sent") : $t("app.screens.FindByNumber.add_friend", "Add friend")} disabled={busy || p.requested} onPress={() => addFriend(p)} />}
              <Btn small title={p.following ? $t("app.screens.FindByNumber.following", "Following") : $t("app.screens.FindByNumber.follow", "Follow")} disabled={busy || p.following} onPress={() => follow(p)} />
            </View>
          </View>)
          : <Text style={T.small}>{$t("app.screens.FindByNumber.nobody", "Nobody found. They may not be on LoopVib, or haven't turned this on.")}</Text>}
          {invite ? <Btn small kind="ghost" icon="send" title={$t("app.screens.FindByNumber.invite", "Invite someone")} onPress={() => navigation.navigate('InviteLink')} /> : null}</Card> : null}
        {(on || oneWay) && open ? <Card style={{ marginBottom: 12 }}>
          {pickOn ? <><Text style={T.h3}>{$t("app.screens.FindByNumber.from_contacts", "From my contacts")}</Text>
            <Text style={[T.small, { marginVertical: 6 }]}>{$t("app.screens.FindByNumber.from_contacts_sub", "Tick one person, a few or everyone. Search by name or number.")}</Text>
            <Btn small icon="users" title={who ? $t("app.screens.FindByNumber.find_who", "Find {name} in my contacts").replace('{name}', who) : $t("app.screens.FindByNumber.choose_contacts", "Choose from contacts")} disabled={busy} onPress={() => setPicking(true)} style={{ marginBottom: 14 }} /></> : null}
          <Field label={$t("app.screens.FindByNumber.numbers", "Phone numbers")} multiline keyboardType="numbers-and-punctuation" value={text} onChangeText={setText} placeholder={$t("app.screens.FindByNumber.one_per_line", "One per line")} />
          <Text style={[T.small, { marginBottom: 8 }]}>{pickOn ? $t("app.screens.FindByNumber.not_stored_pick", "We look the numbers up once and don't store them.") : $t("app.screens.FindByNumber.not_stored", "We look the numbers up once and don't store them. Your contacts aren't read.")} {$t("app.screens.FindByNumber.a_day_n", "Searches a day: {n}. Add everyone at once.").replace('{n}', String(aDay))}</Text>
          <Btn small title={$t("app.screens.FindByNumber.find", "Find")} disabled={busy || !phones.length} onPress={() => find(phones)} />
        </Card> : null}
        <Card style={{ marginBottom: 12 }}>
          <Text style={T.small}>{(pickOn ? $t("app.screens.FindByNumber.explain_pick", "Only the numbers you type or pick here are used, and only for this search. Your contacts are read only when you tap Choose from contacts, and names stay on this phone. Turning this off, or deleting your data, removes what we keep.") : $t("app.screens.FindByNumber.explain", "Only the numbers you type here are used, and only for this search. Your phone's contacts are never read. Turning this off, or deleting your data, removes what we keep."))}</Text>
          <Btn small kind="ghost" title={$t("app.screens.FindByNumber.delete", "Delete my matching data")} disabled={busy} onPress={wipe} />
        </Card>
        {raji ? <Btn small kind="ghost" icon="spark" title={$t("app.screens.FindByNumber.raji", "Ask RAJI for help with this")} onPress={() => navigation.navigate('RajiAsk', { text: $t("app.screens.FindByNumber.raji_q", "How do I find my contacts on LoopVib?") })} style={{ marginTop: 10 }} /> : null}
      </>}
    </Screen>{toast}</View>
  );
}
