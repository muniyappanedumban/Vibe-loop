// RAJI lead replies (features.rjiLeads, OFF): the form owner's own switch. Drafts wait in the RAJI inbox; nothing is sent without a tap.
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Text } from 'react-native';
import { Card, Btn, Field, ToggleRow } from '../components/UI';
import { C, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';

type Mine = { me: { on: boolean; text: string }; draftsToday: number; perDay: number; note: string };

export function RjiLeadsCard() {
  const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft;      // Skyline light / dark / glass text colours
  const on = useConfig(x => (x.cfg.features as any).rjiLeads === true);
  const [d, setD] = useState<Mine | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const load = useCallback(() => call<Mine>('GET', '/rji/leads').then(r => { setD(r); setText(r.me.text); }).catch(() => setD(null)), []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on || !d) return null;
  const save = (v: boolean) => { if (busy) return; setBusy(true); setErr(''); call<Mine>('PUT', '/rji/leads', { on: v, text }).then(setD).catch(e => setErr(e?.message || $t('app.screens.RjiLeads.not_saved', 'Not saved. Try again.'))).finally(() => setBusy(false)); };
  return <Card>
    <ToggleRow label={$t('app.screens.RjiLeads.on', 'Draft my first message to new leads')} value={d.me.on} onChange={save} />
    <Text style={[T.small, { color: soft }]}>{$t('app.screens.RjiLeads.note', 'Drafts wait in your RAJI inbox. Nothing is sent until you tap Send.')}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    {d.me.on ? <>
      <Field placeholder={$t('app.screens.RjiLeads.line', 'A line to add, for example: We reply within an hour.')} value={text} onChangeText={setText} maxLength={300} />
      <Btn small kind="ghost" title={$t('app.screens.RjiLeads.save', 'Save my line')} disabled={busy} onPress={() => save(true)} />
      <Text style={[T.small, { color: soft }]}>{`${d.draftsToday}/${d.perDay} ${$t('app.screens.RjiLeads.today', 'drafts today')}`}</Text></> : null}
  </Card>;
}
