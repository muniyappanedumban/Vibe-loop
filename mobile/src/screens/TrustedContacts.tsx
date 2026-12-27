// Trusted contacts (owner 21 Dec, Safety ideas; features.trustedContacts OFF). Pick up to 5 friends; support may ask them "is this really you?"
// during account recovery. Their answer never unlocks anything by itself. Also where a friend's ask is answered (route VouchAsk). Server: trusted_contacts.py
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { T } from '../theme/tokens';
import { Btn, Chip, Header, LoadState, Screen, useToast } from '../components/UI';
import { SafeWordPart } from '../components/SafeWordPart';
import { getSafeWord } from '../lib/safeWord';
import { useConfig } from '../lib/config';

type P = { id: string; name?: string | null; handle?: string | null };
export function TrustedContacts({ navigation }: any) {
  const { toast, show } = useToast(); const [mine, setMine] = useState<string[] | null>(null), [was, setWas] = useState<P[]>([]); const [friends, setFriends] = useState<P[] | null>(null);   // null = not read yet: a tap saves the whole list, so nobody can be chosen over a list that was not read
  const [asks, setAsks] = useState<any[]>([]); const [most, setMost] = useState(5); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<any>('GET', '/me/trusted-contacts').then(r => { setMine(r.contacts.map((c: P) => c.id)); setWas(r.contacts); setMost(r.most); }).catch(e => setErr(e?.message ?? $t('app.screens.TrustedContacts.err', 'Could not load. Try again.')));
    call<any>('GET', '/friends').then(r => setFriends(Array.isArray(r) ? r : r?.friends ?? [])).catch(e => setErr(e?.message ?? $t('app.screens.TrustedContacts.err', 'Could not load. Try again.')));
    call<any>('GET', '/me/vouch-asks').then(r => setAsks(r.asks)).catch(() => setAsks([])); };
  useEffect(load, []);
  const swOn = useConfig(c => (c.cfg.features as any).safeWord === true), [kept, setKept] = useState(false);      // a word saved before the switch was turned off still works, so it can still be seen and taken away here
  useEffect(() => { getSafeWord().then(w => setKept(!!w)); }, []);
  const save = (ids: string[]) => call<any>('PUT', '/me/trusted-contacts', { ids }).then(r => { setMine(r.contacts.map((c: P) => c.id)); show($t('app.screens.TrustedContacts.saved', 'Saved')); }).catch(e => show(e?.message ?? $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err'));
  const answer = (rid: string, yes: boolean) => call('POST', `/me/vouch-asks/${rid}`, { yes }).then(() => { setAsks(a => a.filter(x => x.rid !== rid)); show($t('app.screens.TrustedContacts.thanks', 'Thank you. Support will decide.')); }).catch(e => show(e?.message ?? $t('app.ux6.not_sent', 'Not sent. Try again.'), 'err'));
  return <Screen><Header title={$t('app.screens.TrustedContacts.title', 'Trusted contacts')} onBack={() => navigation.goBack()} />
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: 14, gap: 12 }}>
      <LoadState loading={(!mine || !friends) && !err} err={err} onRetry={load} />
      <AskRajiBtn about={$t('app.screens.TrustedContacts.raji', 'How do trusted contacts and the safe word work?')} />
      {asks.map(a => <View key={a.rid} style={{ gap: 8 }}><Text style={T.body}>{$t('app.screens.TrustedContacts.ask', 'Support asks: is @{h} really your friend trying to get back into their account? Only answer if you are sure.').replace('{h}', a.handle ?? '')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small kind="ink" title={$t('app.screens.TrustedContacts.yes', 'Yes, it is them')} onPress={() => answer(a.rid, true)} /><Btn small kind="ghost" title={$t('app.screens.TrustedContacts.no', "I'm not sure")} onPress={() => answer(a.rid, false)} /></View></View>)}
      <Text style={T.body}>{$t('app.screens.TrustedContacts.how', 'Pick up to {n} friends. If you ever lose your account, support can ask them to confirm it is you. They never see your messages or your password.').replace('{n}', String(most))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{mine && friends && [...friends, ...was.filter(c => !friends.some(f => f.id === c.id))].map(f => { const on = mine.includes(f.id); return <Chip key={f.id} label={f.name || f.handle || f.id} active={on}
        onPress={() => save(on ? mine.filter(x => x !== f.id) : mine.length >= most ? mine : [...mine, f.id])} />; })}</View>
      {swOn || kept ? <SafeWordPart chosen={mine ? mine.length : null} show={show} /> : null}
      {friends && !friends.length ? <Text style={T.small}>{$t('app.screens.TrustedContacts.none', 'You have no friends here yet. Add a friend first, then choose them here.')}</Text> : null}
    </ScrollView>{toast}</Screen>;
}
