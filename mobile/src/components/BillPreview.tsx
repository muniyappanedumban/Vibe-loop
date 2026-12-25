// The advertiser sees every charge before sending a campaign. Strict OFF: features.billPreview === true. While it is on, nothing can be sent until the cost has been read.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, LoadError } from './UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { countWords, isBill, kindWords, lineWords, rupees, taxWords, type Bill } from '../lib/billPreview';
import { count } from '../lib/plural';
import { t as $t } from '../lib/config';
/** Whether the campaign may be sent: yes where the preview is off, otherwise only with a cost on screen. */
export function useBill(id: string | undefined, wanted: boolean) {
  const on = useConfig(x => (x.cfg.features as any).billPreview === true) && wanted; const [bill, setBill] = useState<Bill | null>(null); const [err, setErr] = useState<string | null>(null); const [n, again] = useState(0);
  useEffect(() => { setBill(null); setErr(null); if (!on || !id) return; let live = true;
    call<any>('GET', `/business/campaigns/${encodeURIComponent(id)}/bill-preview`).then(b => { if (!live) return; if (isBill(b)) setBill(b); else setErr('The cost couldn’t be read.'); }).catch(e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [on, id, n]);
  return { on, bill, err, ready: !on || !!bill, retry: () => again(x => x + 1) };
}
export function BillCard({ b }: { b: ReturnType<typeof useBill> }) {
  if (!b.on) return null; if (b.err) return <LoadError msg={b.err} onRetry={b.retry} />;
  const x = b.bill; return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t("app.components.BillPreview.what_it_will_cost", "What it will cost")}</Text>{!x ? <Text style={T.small}>{$t("app.components.BillPreview.working_it_out", "Working it out…")}</Text> : <>
    <Text style={T.small}>{`${kindWords(x.type)} · ${count(x.days, $t("app.components.BillPreview.day_one", "day"), $t("app.components.BillPreview.day_other", "days"))}`}</Text>
    {x.lines.map(l => <Text key={l.code} style={T.body}>{lineWords(l)}</Text>)}
    {taxWords(x) ? <Text style={T.small}>{taxWords(x)}</Text> : null}<Text style={T.h3}>{$t("app.components.BillPreview.you_pay_at_most", "You pay at most")} {rupees(x.totalMax)}</Text>
    <Text style={T.small}>{x.paymentNeeded ? `Your ad wallet needs ${rupees(x.paymentNeeded)} more before it starts.` : 'Your ad wallet has enough.'}{x.refundTerms ? ` ${x.refundTerms}` : ''}</Text>{x.counts ? <Text style={T.small}>{countWords(x.counts)}</Text> : null}</>}</Card>;
}
