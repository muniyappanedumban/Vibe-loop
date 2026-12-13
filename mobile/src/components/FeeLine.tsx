// What the creator gets and what VibeLoop keeps, before paying. Server: routes_money.py /money/fee-quote (the same rule the payment is booked by).
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { rupees } from '../lib/earnTools';
import { Fx, useMotion } from '../lib/motion';

type Quote = { amount: number; platformFee: number; creatorGets: number; creatorSale: boolean };
export function FeeLine({ kind, amount, creatorId }: { kind: 'tip' | 'product' | 'membership' | 'gift' | 'coaching'; amount: number; creatorId: string }) {
  const [q, setQ] = useState<Quote | null>(null); const moQuote = useMotion('both.quote_expiry');   // R124 (OFF): a fresh quote replaces the old one
  useEffect(() => { let live = true; setQ(null); if (!online() || amount < 100) return;
    const t = setTimeout(() => call<Quote>('GET', `/money/fee-quote?kind=${kind}&amount=${amount}&creatorId=${encodeURIComponent(creatorId)}`).then(r => { if (live) setQ(r); }).catch(() => {}), 300);
    return () => { live = false; clearTimeout(t); }; }, [kind, amount, creatorId]);
  if (!q?.creatorSale) return null;
  return <Fx on={moQuote} kind="shimmer" trigger={q.creatorGets} changesOnly><Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: 4 }]}>{$t("app.components.FeeLine.gets", "The creator gets")} {rupees(q.creatorGets)}. {$t("app.components.FeeLine.fee", "VibeLoop's fee:")} {rupees(q.platformFee)}.</Text></Fx>;
}
