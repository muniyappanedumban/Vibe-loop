// The advertiser sees every charge before sending a campaign. Strict OFF: features.billPreview === true. While it is on, nothing can be sent until the cost has been read.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, LoadError } from './UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { isBill, lineWords, rupees, type Bill } from '../lib/billPreview';
/** Whether the campaign may be sent: yes where the preview is off, otherwise only with a cost on screen. */
export function useBill(id: string | undefined, wanted: boolean) {
  const on = useConfig(x => (x.cfg.features as any).billPreview === true) && wanted; const [bill, setBill] = useState<Bill | null>(null); const [err, setErr] = useState<string | null>(null); const [n, again] = useState(0);
  useEffect(() => { setBill(null); setErr(null); if (!on || !id) return; let live = true;
    call<any>('GET', `/business/campaigns/${encodeURIComponent(id)}/bill-preview`).then(b => { if (!live) return; if (isBill(b)) setBill(b); else setErr('The cost couldn’t be read.'); }).catch(e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [on, id, n]);
  return { on, bill, err, ready: !on || !!bill, retry: () => again(x => x + 1) };
}
export function BillCard({ b }: { b: ReturnType<typeof useBill> }) {
  if (!b.on) return null; if (b.err) return <LoadError msg={b.err} onRetry={b.retry} />;
  const x = b.bill; return <Card style={{ marginTop: S.md }}><Text style={T.h3}>What it will cost</Text>{!x ? <Text style={T.small}>Working it out…</Text> : <>
    <Text style={T.small}>{[x.type, x.targeting, `${x.days} day${x.days === 1 ? '' : 's'}`].filter(Boolean).join(' · ')}</Text>
    {x.lines.map(l => <Text key={l.code} style={T.body}>{lineWords(l)}</Text>)}
    <Text style={T.small}>Tax ({x.taxPct}%): up to {rupees(x.tax)}</Text><Text style={T.h3}>You pay at most {rupees(x.totalMax)}</Text>
    <Text style={T.small}>{x.paymentNeeded ? 'Payment is needed before it starts.' : 'No payment is needed now.'}{x.refundTerms ? ` ${x.refundTerms}` : ''}</Text></>}</Card>;
}
