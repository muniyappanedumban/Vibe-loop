import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field } from './UI';
import { call, useSession } from '../lib/api';
import { birthProblem, toIsoBirth, maskBirth } from '../lib/birthDate';

/** Shown only while it is missing: some parts of LoopVib are for adults and stay shut until the date is there. */
export function BirthDateCard({ show, saved }: { show: (m: string, k?: 'ok' | 'err') => void; saved?: () => void }) {
  const account = useSession(x => x.activeId); const [d, setD] = useState<{ canSet: boolean } | null>(null); const [v, setV] = useState(''); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; setD(null); setV(''); call<any>('GET', '/me/birth-date').then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [account]);
  if (!d?.canSet) return null;
  const save = async () => {
    const p = birthProblem(v); if (p) return show(p, 'err'); if (!sure) return setSure(true);
    setBusy(true); try { setD(await call<any>('PUT', '/me/birth-date', { birthDate: toIsoBirth(v) })); show('Date of birth saved'); saved?.(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); setSure(false); }
  };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.components.BirthDateCard.date_of_birth", "Date of birth")}</Text><Text style={T.small}>{$t("app.components.BirthDateCard.going_live_earning_ads_and_leads_are_for", "Going live, earning, ads and leads are for adults. Nobody else sees it. It can be set once.")}</Text>
    <Field label={$t("app.components.BirthDateCard.date_of_birth_dd_mm_yyyy", "Date of birth (DD-MM-YYYY)")} value={v} onChangeText={t => { setV(maskBirth(t)); setSure(false); }} placeholder="12-04-1998" keyboardType="numbers-and-punctuation" maxLength={10} />
    <Btn small title={sure ? `Yes, ${v.trim()} is right` : 'Save date of birth'} disabled={busy || !v} onPress={save} />
  </Card>;
}
