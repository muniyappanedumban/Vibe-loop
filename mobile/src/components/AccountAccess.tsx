// "My account" on My payments (REST_23 Z): the joining fee, the badge, the plan and the editions side by side, and why something is closed.
// Everything comes from GET /me/join/access. Where the joining fee isn't used and nothing is closed there is nothing to say: no card.
import React, { useCallback, useState } from 'react';
import { Text } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Row } from './UI';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { accessWorth, inr, type Access } from '../lib/joinFee';
const K = 'app.components.AccountAccess.';
const day = (ms: number) => new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'long', year: 'numeric' });

export function AccountAccess() {
  const nav = useNavigation<any>(); const [a, setA] = useState<Access | null>(null);
  useFocusEffect(useCallback(() => { let live = true; if (online()) call<Access>('GET', '/me/join/access').then(r => { if (live) setA(r); }).catch(() => { if (live) setA(null); }); return () => { live = false; }; }, []));
  if (!a || !accessWorth(a)) return null; const j = a.account;
  const fee = j.paid ? `${$t(K + 'paid_once', 'Paid once')}, ${inr(j.paid.amount)}, ${day(j.paid.at)}` : j.state === 'wait' ? $t(K + 'waits', 'Not paid yet') : j.why === 'minor' ? $t(K + 'minor', 'Not needed under 18') : $t(K + 'not_needed', 'Not needed');
  const until = (ms?: number | null) => (ms ? `${$t(K + 'until', 'until')} ${day(ms)}` : undefined);
  const open = (route: string) => { try { nav.navigate(route); } catch { /* a page this version doesn't have */ } };
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t(K + 'title', 'My account')}</Text>
    <Row icon="user" title={$t(K + 'account', 'Account')} sub={j.state === 'open' ? $t(K + 'active', 'Open') : j.state === 'stopped' ? $t(K + 'stopped', 'Stopped by our team') : $t(K + 'waiting', 'Waiting for the joining fee')} right={<></>} />
    <Row icon="cash" title={j.kind === 'second' ? $t(K + 'second', 'Verification for another account') : $t(K + 'join', 'Verification amount')} sub={fee} right={<></>} />
    <Row icon="shield" title={$t(K + 'badge', 'Badge')} sub={a.verified ? $t(K + 'verified', 'Verified') : $t(K + 'not_verified', 'Not verified')} right={<></>} />
    {a.plan ? <Row icon="star" title={$t(K + 'plan', 'Plan')} sub={[a.plan.name, until(a.plan.until)].filter(Boolean).join(', ')} right={<></>} /> : null}
    {a.editions.map((e, i) => <Row key={i} icon="star" title={e.name ?? e.kind ?? $t(K + 'edition', 'Edition')} sub={until(e.until)} right={<></>} />)}
    {a.closed.length ? <><Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'closed', 'Closed for now, and why')}</Text>
      {a.closed.map((c, i) => <Card key={i} style={{ marginTop: S.sm }}><Text style={T.body}>{c.words}</Text>{c.open ? <Btn small kind="ghost" title={$t(K + 'open_it', 'What I can do')} onPress={() => open(c.open)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}</Card>)}</> : null}
  </Card>;
}

/** On "Accounts on your number": said before anybody makes another account. Only where that fee is asked. */
export function SecondFeeNote() {
  return <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'second_note', 'Another account can have its own one-time fee. You see the price before you pay, and the accounts you have stay as they are.')}</Text>;
}
