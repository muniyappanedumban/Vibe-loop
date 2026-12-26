// Payments that went out to a store or a delivery person, line by line, with a hold, corrections and questions (server: money_sending.py, shopSettle, OFF).
// Nothing of it is drawn while the switch is off and nothing is open; only an unchecked bank account is always said, because no money can be sent before.
import { useNavigation } from '@react-navigation/native';
import React, { useRef, useState } from 'react';
import { Text } from 'react-native';
import { Btn, Card, Chip, Field, LoadState, Row, Section, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { date, inr } from '../lib/locale';
import { S, T } from '../theme/tokens';
import { PaperFiles } from './PaperFiles';
import { failed, useLoad } from './storeKit';
import { newKey } from './storeRules';

const K = 'app.shop.sends.';
type Sent = { ref: string; at: number; amount: number; state: 'sent' | 'back'; backAt: number | null };
type Asked = { id: string; ref: string; text: string; state: 'asked' | 'solved' | 'refused'; at: number; answer: string };
type All = { on: boolean; sends: Sent[]; hold: { why: string; at: number } | null; corrections: { amount: number; why: string; at: number }[]; days: string | null; asks: Asked[]; bank: boolean };
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'short', year: 'numeric' });

/** path: /shop/stores/{id}/money or /shop/driver/money. */
export function MoneySends({ path }: { path: string }) {
  const nav = useNavigation<any>(), l = useLoad<All>(() => call<All>('GET', `${path}/sent`), [path]), { toast, show } = useToast();
  const [open, setOpen] = useState<string | null>(null), [text, setText] = useState(''), [busy, setBusy] = useState(false); const key = useRef(newKey()); const v = l.v;
  const ask = async (ref: string) => {
    if (busy) return; if (text.trim().length < 5) { show($t(K + 'short', 'Write what you want to know'), 'err'); return; }
    setBusy(true); try { await call('POST', `${path}/ask`, { text: text.trim(), ref, key: key.current }); key.current = newKey(); setText(''); setOpen(null); show($t(K + 'asked', 'Sent. The answer comes here')); l.load(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); }
  };
  const form = (ref: string) => <><Field label={$t(K + 'question', 'Your question')} value={text} onChangeText={setText} maxLength={500} multiline /><Btn small style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'send', 'Send the question')} disabled={busy} onPress={() => { void ask(ref); }} /></>;
  const pick = (id: string) => { setText(''); key.current = newKey(); setOpen(open === id ? null : id); };
  if (!v) return l.err ? <LoadState loading={false} err={l.err} onRetry={l.load} offline={!online()} /> : null;
  const bank = v.bank ? null : <Card style={{ marginTop: S.md }}><Row icon="wallet" title={$t(K + 'bank', "Your bank account or UPI ID isn't checked yet")} sub={$t(K + 'bank_sub', 'Money can be sent after our staff checked it')} onPress={() => nav.navigate('PayoutDetails')} /></Card>;
  if (!v.on && !v.hold && !v.corrections.length && !v.asks.length) return bank;
  return <>{bank}
    {v.hold ? <Card style={{ marginTop: S.md }}><Row icon="clock" title={$t(K + 'held', 'Your money waits')} sub={`${day(v.hold.at)}. ${v.hold.why}`} /></Card> : null}
    {v.corrections.length ? <Section title={$t(K + 'corrections', 'On the next payment')}><Card>{v.corrections.map((c, i) => <Row key={i} title={c.amount > 0 ? $t(K + 'more', 'More') : $t(K + 'less', 'Less')} sub={c.why} right={<Text style={T.body}>{`${c.amount < 0 ? '− ' : ''}${inr(Math.abs(c.amount))}`}</Text>} />)}</Card></Section> : null}
    {v.on ? <Section title={$t(K + 'title', 'Payments to you')}>{v.days ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'days', 'Sent: {d}').replace('{d}', v.days)}</Text> : null}
      {!v.sends.length ? <LoadState empty={$t(K + 'none', 'No payment was sent yet.')} /> : v.sends.map(s => <Card key={s.ref} style={{ marginBottom: S.sm }}><Row title={s.ref} sub={s.state === 'back' ? $t(K + 'back', 'Came back on {d}').replace('{d}', day(s.backAt ?? s.at)) : $t(K + 'sent', 'Sent on {d}').replace('{d}', day(s.at))} right={<Text style={T.h3}>{inr(s.amount)}</Text>} onPress={() => pick(s.ref)} />
        {open === s.ref ? <><PaperFiles path={`${path}/statement?ref=${encodeURIComponent(s.ref)}`} name={`payment-${s.ref.replace(/[^A-Za-z0-9-]/g, '')}`} show={show} />{form(s.ref)}</> : null}</Card>)}
      <Chip label={$t(K + 'ask', 'Ask about my money')} active={open === ''} onPress={() => pick('')} />{open === '' ? form('') : null}</Section> : null}
    {v.asks.length ? <Section title={$t(K + 'questions', 'My questions')}>{v.asks.map(q => <Card key={q.id} style={{ marginBottom: S.sm }}><Text style={T.body}>{q.text}</Text><Text style={T.small}>{[day(q.at), q.ref, q.state === 'asked' ? $t(K + 'waits', 'Waits for an answer') : $t(K + 'answered', 'Answered')].filter(Boolean).join(', ')}</Text>{q.answer ? <Text style={[T.body, { marginTop: S.xs }]}>{q.answer}</Text> : null}</Card>)}</Section> : null}{toast}</>;
}
