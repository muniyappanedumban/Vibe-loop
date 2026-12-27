// "My rules" of a delivery person (newest package, page partner.tsx; server driver_rules.py; driverRules OFF): a rest line, quiet hours, the languages they speak.
// Under the online card of My work today. The rest line is a reminder here, nothing is forced; quiet hours are kept by the server, which offers nothing then.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Row, ToggleRow, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';

const K = 'app.shop.DriverRules.';
export type Rules = { rest: number | null; quiet: [string, string] | null; speaks: string[]; womenOnly: boolean; languages: string[] };
const say = (e: any) => e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.');
/** On longer than the person's own rest line. */
export const restDue = (onSince: number | null | undefined, rest: number | null | undefined, now = Date.now()) => !!onSince && !!rest && now - onSince >= rest * 60_000;
/** One line under "My rules": what is set, else what can be. */
export const ruleLine = (r: Pick<Rules, 'rest' | 'quiet' | 'speaks'>) => [r.rest ? $t(K + 'line_rest', 'rest after {m} min').replace('{m}', String(r.rest)) : '', r.quiet ? $t(K + 'line_quiet', 'quiet {a} to {b}').replace('{a}', r.quiet[0]).replace('{b}', r.quiet[1]) : '', r.speaks.join(', ')].filter(Boolean).join(' · ') || $t(K + 'none', 'Rest line, quiet hours, languages');

export function DriverRules({ onSince }: { onSince: number | null | undefined }) {
  const on = useSwitch('driverRules'); const [r, setR] = useState<Rules | null>(null); const [open, setOpen] = useState(false); const [seen, setSeen] = useState(0); const { toast, show } = useToast();
  const [rest, setRest] = useState(''); const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [speaks, setSpeaks] = useState<string[]>([]); const [women, setWomen] = useState(false); const womenOn = useSwitch('driverWomenOnly');
  useEffect(() => { if (!on) { setR(null); return; } call<Rules>('GET', '/me/driver/rules').then(x => { setR(x); setRest(x.rest ? String(x.rest) : ''); setFrom(x.quiet?.[0] ?? ''); setTo(x.quiet?.[1] ?? ''); setSpeaks(x.speaks); setWomen(x.womenOnly); }).catch(() => setR(null)); }, [on]);
  if (!on || !r) return null;
  const due = restDue(onSince, r.rest) && seen < (onSince ?? 0);
  const save = async () => { try { const x = await call<Rules>('PUT', '/me/driver/rules', { rest: rest ? Number(rest) : null, quiet: from && to ? [from, to] : null, speaks, womenOnly: womenOn && women }); setR({ ...r, ...x }); setOpen(false); show($t(K + 'saved', 'Saved')); } catch (e) { show(say(e), 'err'); } };
  return <>
    {due ? <Card style={{ marginBottom: S.sm }}><Row icon="motion" title={$t(K + 'rest_now', 'You have been on for a while. Take a rest?')} sub={$t(K + 'rest_sub', 'Your own line is {m} minutes. Jobs still come until you go offline.').replace('{m}', String(r.rest))} right={<Btn small title={$t(K + 'later', 'Later')} onPress={() => setSeen(Date.now())} />} /></Card> : null}
    <Card style={{ marginBottom: S.sm }}><Row icon="clock" title={$t(K + 'title', 'My rules')} sub={ruleLine(r)} onPress={() => setOpen(v => !v)} />
      {open ? <View style={{ gap: S.sm, marginTop: S.sm }}>
        <Field label={$t(K + 'rest', 'Remind me to rest after (minutes, 30 to 180)')} value={rest} onChangeText={v => setRest(v.replace(/\D/g, '').slice(0, 3))} keyboardType="number-pad" />
        <Text style={T.small}>{$t(K + 'quiet_note', 'Quiet hours: no job is offered between these times. Leave both empty for none.')}</Text>
        <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Field label={$t(K + 'quiet_from', 'From, like 22:00')} value={from} onChangeText={setFrom} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'quiet_to', 'To, like 06:00')} value={to} onChangeText={setTo} /></View></View>
        <Text style={T.small}>{$t(K + 'speaks', 'I speak')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{r.languages.map(l => <Chip key={l} label={l} active={speaks.includes(l)} onPress={() => setSpeaks(s => s.includes(l) ? s.filter(x => x !== l) : s.length < 5 ? [...s, l] : s)} />)}</View>
        {womenOn ? <><ToggleRow label={$t(K + 'women', 'Only women may book me')} value={women} onChange={setWomen} /><Text style={T.small}>{$t(K + 'women_note', 'Then only orders from people who said in their profile that they are a woman come to you. Nobody has to say it; orders of people who said nothing are not shown to you.')}</Text></> : null}
        <Btn title={$t(K + 'save', 'Save')} onPress={save} />
      </View> : null}</Card>{toast}</>;
}
