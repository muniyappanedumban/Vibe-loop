// R153: the accounts that use one mobile number (server phone_accounts.py, switch phoneAccounts). The number's first account says
// yes or no to each request; everybody can leave. Reached from Login & security and from the notice about a request.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t, useSwitch } from '../lib/config';
import { SecondFeeNote } from '../components/AccountAccess';
import { usePayShown } from '../lib/payShown';
import React, { useCallback, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Header, Row, Screen, Section, useToast } from '../components/UI';
import { call } from '../lib/api';
import { renewPhoneKey } from '../lib/phoneKeys';

type Who = { id: string; handle: string; name: string; hue: number };
type Mine = { on: boolean; limit: number; phone: string | null; accounts: Who[]; asks: Who[]; sharedBy: Who | null };

export function PhoneAccounts({ navigation }: any) {
  const [d, setD] = useState<Mine | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [sure, setSure] = useState<string | null>(null);
  const { toast, show } = useToast(); const asked = useSwitch('joinSecond'), secondFee = usePayShown('join_second') && asked;
  const take = (x: Mine) => { setD(x); setErr(''); if (x.accounts.length || x.sharedBy) void renewPhoneKey(); };
  const load = useCallback(() => { setErr(''); call<Mine>('GET', '/me/phone/accounts').then(take).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const run = async (f: () => Promise<Mine>, said: string) => { if (busy) return; setBusy(true); try { take(await f()); show(said); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); setSure(null); } };
  const answer = (a: Who, yes: boolean) => run(() => call<Mine>('POST', `/me/phone/accounts/${encodeURIComponent(a.id)}`, { yes }), yes ? $t("app.screens.PhoneAccounts.added", "Added") : $t("app.screens.PhoneAccounts.refused", "Refused"));
  const leave = (id: string) => run(() => call<Mine>('DELETE', `/me/phone/accounts/${encodeURIComponent(id)}`), $t("app.screens.PhoneAccounts.removed", "Removed"));
  const ending = (id: string, words: string) => (sure === id
    ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}><Btn small kind="danger" title={$t("app.screens.PhoneAccounts.yes_remove", "Yes, remove")} disabled={busy} onPress={() => leave(id)} /><Btn small kind="ghost" title={$t("app.screens.PhoneAccounts.keep", "Keep")} onPress={() => setSure(null)} /></View>
    : <Btn small kind="ghost" title={words} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={() => setSure(id)} />);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.PhoneAccounts.title", "Accounts on your number")} sub={d?.phone ?? undefined} />
      {!d ? (err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.PhoneAccounts.try_again", "Try again")} style={{ marginTop: S.sm }} onPress={load} /></Card> : <ListLoading style={{ marginTop: 30 }} />)
        : !d.on ? <Card><Text style={T.body}>{$t("app.screens.PhoneAccounts.off", "Sharing a mobile number isn't available right now.")}</Text>{ending('me', $t("app.screens.PhoneAccounts.leave_shared", "Leave a shared number"))}</Card> : (<>
        {d.asks.length ? <Section title={$t("app.screens.PhoneAccounts.requests", "Requests")}><Card>
          <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.PhoneAccounts.only_yes", "They entered an SMS code sent to your number. Say yes only if you know who it is.")}</Text>
          {d.asks.map(a => <View key={a.id}><Row icon="user" title={a.name} sub={a.handle} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}><Btn small title={$t("app.screens.PhoneAccounts.allow", "Allow")} disabled={busy} onPress={() => answer(a, true)} /><Btn small kind="ghost" title={$t("app.screens.PhoneAccounts.refuse", "Refuse")} disabled={busy} onPress={() => answer(a, false)} /></View></View>)}
        </Card></Section> : null}
        {d.sharedBy ? <Card><Row icon="user" title={d.sharedBy.name} sub={d.sharedBy.handle} /><Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.PhoneAccounts.their_number", "You sign in with this person's mobile number. They can end it at any time, so keep your email up to date.")}</Text>{ending('me', $t("app.screens.PhoneAccounts.leave", "Leave this number"))}</Card>
          : d.phone ? <Card>
            {d.accounts.map(a => <View key={a.id}><Row icon="user" title={a.name} sub={a.handle} />{ending(a.id, $t("app.screens.PhoneAccounts.remove", "Remove"))}</View>)}
            <Text style={T.small}>{$t("app.screens.PhoneAccounts.used", "Accounts on this number")}: {d.accounts.length + 1} / {d.limit}</Text>
            <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.PhoneAccounts.how", "To add another account, open it and enter this number under Phone number. The request then appears here.")}</Text>{secondFee ? <SecondFeeNote /> : null}</Card>
          : <Card><Text style={[T.body, { marginBottom: S.sm }]}>{$t("app.screens.PhoneAccounts.no_number", "This account has no mobile number yet.")}</Text><Btn small title={$t("app.screens.PhoneAccounts.add_number", "Add a number")} onPress={() => navigation.navigate('AddPhone')} /></Card>}
      </>)}
    </Screen>{toast}</View>
  );
}
