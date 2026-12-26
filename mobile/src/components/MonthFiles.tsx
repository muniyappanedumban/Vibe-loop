// A month as a file: a statement of payments, of an ad wallet, of earnings. The person picks the month; it comes as a PDF or an Excel file (lib/downloadPdf.ts), and a file that can't be made says why and offers Try again.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn } from './UI';
import { useFiles } from './useFiles';
import { t as $t } from '../lib/config';
import { date } from '../lib/locale';
import { monthNow, monthStep } from '../lib/myBills';
import { S, T } from '../theme/tokens';

type Show = (m: string, k?: 'ok' | 'err') => void;
export const monthName = (m: string): string => date(Date.parse(`${m}-15T06:00:00Z`), { month: 'long', year: 'numeric' });

/** The two buttons, for a page that has its own month. */
export function MonthButtons({ month, path, name, show }: { month: string; path: (month: string, ending: 'pdf' | 'xlsx') => string; name: string; show: Show }) {
  const files = useFiles(show);
  return <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{(['pdf', 'xlsx'] as const).map(k => <Btn key={k} small kind="ghost" icon="download" title={k === 'pdf' ? $t('app.file.pdf', 'Download PDF') : $t('app.file.excel', 'Download Excel')} disabled={files.busy} onPress={() => { void files.get(path(month, k), `${name}-${month}.${k}`); }} />)}</View>{files.note}</>;
}
/** The month between its two buttons. */
export function MonthPick({ month, onChange }: { month: string; onChange: (month: string) => void }) {
  return <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.sm }}>
    <Btn small kind="ghost" title={$t('app.bills.before', 'Month before')} onPress={() => onChange(monthStep(month, -1))} /><Text style={[T.body, { flexShrink: 1, textAlign: 'center' }]}>{monthName(month)}</Text>
    <Btn small kind="ghost" title={$t('app.bills.after', 'Next month')} disabled={month >= monthNow()} onPress={() => onChange(monthStep(month, 1))} /></View>;
}
/** With the month to choose. */
export function MonthFiles(p: { path: (month: string, ending: 'pdf' | 'xlsx') => string; name: string; show: Show }) {
  const [m, setM] = useState(monthNow());
  return <View><MonthPick month={m} onChange={setM} />
    <MonthButtons key={m} month={m} path={p.path} name={p.name} show={p.show} /></View>;
}
