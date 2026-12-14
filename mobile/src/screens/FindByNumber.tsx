// O3: find people you know by their phone number (features.contactMatch, strict OFF). Both sides have to want it; numbers are typed here, the phone's contacts are never read.
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Field, Btn, Toggle, LoadState, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { chat } from '../chat/useChat';
import { typedNumbers } from '../lib/typedNumbers';

type P = { id: string; handle: string; name: string; verified: boolean; friend?: boolean; requested?: boolean; following?: boolean };
/** Another account starts afresh: nothing of the last one's stays on the screen. */
export function FindByNumber({ navigation, route }: any) { const me = useSession(s => s.activeId); return <Numbers key={me ?? ''} navigation={navigation} glow={route?.params?.module === 'glow'} />; }

function Numbers({ navigation, glow }: any) {
  const oneWay = useConfig(c => (c.cfg.features as any).contactLookOneWay === true);      // the admin lets people look without being findable themselves (OFF)
  const open = useConfig(c => (c.cfg.features as any).contactMatch === true);
  const pickOn = useConfig(c => (c.cfg.features as any).contactsPicker === true);      // R172/R183 (owner OK 12 Dec): pick numbers from the phone's contacts, OFF      // off: only "let people find me" can still be turned off
  const [on, setOn] = useState<boolean | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [text, setText] = useState(''); const [found, setFound] = useState<P[] | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<any>('GET', '/me/contacts/findable').then(r => setOn(r.on)).catch(e => setErr(e.message)); };
  usePulled(load); useEffect(load, []);
  const change = (v: boolean) => { if (busy) return; setBusy(true); call<any>('PUT', '/me/contacts/findable', { on: v }).then(r => { setOn(r.on); if (!r.on && !oneWay) setFound(null); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const phones = typedNumbers(text);
  /** Only on tap, after the phone's own permission prompt: numbers go into the box (the person still presses Find); nothing is uploaded or kept. */
  const pickContacts = async () => {
    try {
      // @ts-ignore: owner-approved package (12 Dec); types come with npm ci
      const Contacts: any = await import('expo-contacts');
      const { status } = await Contacts.requestPermissionsAsync();
      if (status !== 'granted') return show($t("app.screens.FindByNumber.no_permission", "Contacts permission was not given"), 'err');
      const { data } = await Contacts.getContactsAsync({ fields: [Contacts.Fields.PhoneNumbers] });
      const nums = (data as any[]).flatMap((c: any) => (c.phoneNumbers ?? []).map((p: any) => p.number ?? '')).filter(Boolean);
      setText([text.trim(), ...nums].filter(Boolean).join('\n'));
    } catch (e: any) { show(e?.message ?? 'Error', 'err'); }
  };
  const mark = (id: string, is: Partial<P>) => setFound(l => l && l.map(x => (x.id === id ? { ...x, ...is } : x)));
  const addFriend = (p: P) => { if (busy) return; setBusy(true); call<any>('POST', '/friends/request', { handle: p.handle.replace(/^@/, '') }).then(() => { mark(p.id, { requested: true }); show($t("app.screens.FindByNumber.request_sent", "Request sent")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const message = (p: P) => { if (busy) return; setBusy(true); chat.newConv([p.id], undefined, glow ? 'glow' : 'hush').then(c => navigation.navigate('ChatRoom', { id: c.id, write: true })).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const follow = (p: P) => { if (busy) return; setBusy(true); call<any>('POST', `/edges/follow/${p.id}`).then(() => { mark(p.id, { following: true }); show($t("app.screens.FindByNumber.following", "Following")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const wipe = () => { if (busy) return; setBusy(true); call<any>('DELETE', '/me/contacts/data').then(() => { setOn(false); setFound(null); show($t("app.screens.FindByNumber.deleted", "Your matching data is deleted")); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const find = () => { setBusy(true); setFound(null); call<any>('POST', '/me/contacts/match', { phones }).then(r => { setFound(r.items); setText(''); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const label = $t("app.screens.FindByNumber.let_people_find_me", "Let people find me by my number");
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.FindByNumber.title", "Find people by number")} />
      {on === null ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
        <Card style={{ marginBottom: 12 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Text style={[T.body, { flex: 1 }]}>{label}</Text><Toggle label={label} value={on} onChange={change} /></View>
          <Text style={[T.small, { marginTop: 8 }]}>{oneWay ? $t("app.screens.FindByNumber.your_choice", "You choose whether people who have your number can find you. Nobody sees your number.") : $t("app.screens.FindByNumber.both_ways", "It works both ways: you can find people who turned this on too. Nobody sees your number.")}</Text>
        </Card>
        <Card style={{ marginBottom: 12 }}>
          <Text style={T.small}>{(pickOn ? $t("app.screens.FindByNumber.explain_pick", "Only the numbers you type or pick here are used, and only for this search. Your contacts are read only when you tap Pick from contacts. Turning this off, or deleting your data, removes what we keep.") : $t("app.screens.FindByNumber.explain", "Only the numbers you type here are used, and only for this search. Your phone's contacts are never read. Turning this off, or deleting your data, removes what we keep."))}</Text>
          <Btn small kind="ghost" title={$t("app.screens.FindByNumber.delete", "Delete my matching data")} disabled={busy} onPress={wipe} />
        </Card>
        {(on || oneWay) && open ? <Card style={{ marginBottom: 12 }}>
          {pickOn ? <Btn small title={$t("app.screens.FindByNumber.pick_contacts", "Pick from contacts")} disabled={busy} onPress={pickContacts} /> : null}
          <Field label={$t("app.screens.FindByNumber.numbers", "Phone numbers")} multiline keyboardType="numbers-and-punctuation" value={text} onChangeText={setText} placeholder={$t("app.screens.FindByNumber.one_per_line", "One per line")} />
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.FindByNumber.not_stored", "We look the numbers up once and don't store them. Your contacts aren't read.")} {$t("app.screens.FindByNumber.a_day", "You can search 5 times a day, so add everyone at once.")}</Text>
          <Btn small title={$t("app.screens.FindByNumber.find", "Find")} disabled={busy || !phones.length} onPress={find} />
        </Card> : null}
        {(on || oneWay) && open && found ? <Card>{found.length ? found.map(p => <View key={p.id}>
            <Row icon="user" title={p.name + (p.verified ? ' ✓' : '')} sub={'@' + p.handle.replace(/^@/, '')} onPress={() => navigation.push('CreatorProfile', { id: p.id })} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
              <Btn small title={$t("app.screens.FindByNumber.message", "Message")} disabled={busy} onPress={() => message(p)} />
              {p.friend ? null : <Btn small title={p.requested ? $t("app.screens.FindByNumber.request_sent", "Request sent") : $t("app.screens.FindByNumber.add_friend", "Add friend")} disabled={busy || p.requested} onPress={() => addFriend(p)} />}
              <Btn small title={p.following ? $t("app.screens.FindByNumber.following", "Following") : $t("app.screens.FindByNumber.follow", "Follow")} disabled={busy || p.following} onPress={() => follow(p)} />
            </View>
          </View>)
          : <Text style={T.small}>{$t("app.screens.FindByNumber.nobody", "Nobody found. They may not be on LoopVib, or haven't turned this on.")}</Text>}</Card> : null}
      </>}
    </Screen>{toast}</View>
  );
}
