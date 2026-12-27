// Questions our staff added to a form (staffFormFields, OFF): they come from the server, so a new one shows without a new app. One card, and the answers go up with the form's own Send.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, Chip, Field, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';

export type OwnQuestion = { id: string; name: string; kind: 'text' | 'number' | 'yesno' | 'choice'; choices: string[]; must: boolean; about: 'work' | 'person'; value: string };
const K = 'ownQuestions.';
const at = (form: string, ref?: string) => `/forms/${form}/more${ref ? `?ref=${encodeURIComponent(ref)}` : ''}`;

export function useOwnQuestions(form: 'store' | 'driver', ref?: string) {
  const on = useSwitch('staffFormFields'), [qs, setQs] = useState<OwnQuestion[]>([]), [v, setV] = useState<Record<string, string>>({}), [err, setErr] = useState<string | null>(null), [loaded, setLoaded] = useState(false), [tick, setTick] = useState(0);
  useEffect(() => { let here = true; setErr(null); if (on) call<{ questions: OwnQuestion[] }>('GET', at(form, ref)).then(r => { if (here) { setLoaded(true); setQs(r.questions); setV(o => ({ ...Object.fromEntries(r.questions.map(q => [q.id, q.value])), ...o })); } }).catch(e => { if (here) setErr(e?.message ?? $t(K + 'failed', 'Could not load the questions')); }); return () => { here = false; }; }, [on, form, ref, tick]);
  const put = (id: string, x: string) => setV(o => ({ ...o, [id]: x }));
  /** Before the form is sent. The server says which answer is wrong or missing. */
  const save = async (to?: string) => { if (on && qs.length) await call('PUT', at(form, to), { values: Object.fromEntries(qs.map(q => [q.id, v[q.id] ?? ''])) }); };
  const card = on && !loaded ? <LoadState loading={!err} err={err} onRetry={() => setTick(t => t + 1)} /> : on && qs.length ? <Card style={{ marginTop: S.md }}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'A few more questions')}</Text>
    {qs.map(q => { const name = q.must ? q.name : $t(K + 'optional', '{q} (optional)').replace('{q}', q.name), x = v[q.id] ?? '';
      return <View key={q.id} style={{ marginTop: S.sm }}>{q.kind === 'text' || q.kind === 'number' ? <Field label={name} value={x} onChangeText={t => put(q.id, t)} maxLength={300} keyboardType={q.kind === 'number' ? 'numeric' : 'default'} />
        : <><Text style={T.body}>{name}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>
          {(q.kind === 'yesno' ? [['yes', $t(K + 'yes', 'Yes')], ['no', $t(K + 'no', 'No')]] : q.choices.map(c => [c, c])).map(([k, n]) => <Chip key={k} label={n} active={x === k} onPress={() => put(q.id, x === k ? '' : k)} />)}</View></>}
        {q.about === 'person' ? <Text style={[T.small, { marginTop: 2 }]}>{$t(K + 'locked', 'Locked. Only staff who may see people’s details can read it.')}</Text> : null}</View>; })}</Card> : null;
  return { card, save };
}
