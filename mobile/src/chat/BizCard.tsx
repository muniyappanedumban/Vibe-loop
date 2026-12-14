// Hush Business, the customer's side (hushBusiness, OFF): the business card of the person I chat with, and my own yes or no to its offers.
// The server shows it only to somebody who has a chat with that business; anything else draws nothing.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { CCard, CToggleRow, ct } from './ui';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { S } from '../theme/tokens';

type Card = { name: string | null; category: string | null; about: string | null; hours: string | null; sendsOffers: boolean; offers: boolean };
export function BizCard({ uid, show }: { uid: string; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).hushBusiness === true); const [c, setC] = useState<Card | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; setC(null); if (on) call<Card>('GET', `/hush-business/${encodeURIComponent(uid)}`).then(r => { if (live) setC(r); }).catch(() => {}); return () => { live = false; }; }, [on, uid]);
  if (!on || !c?.name) return null;
  const set = (v: boolean) => { if (busy) return; setBusy(true); call<{ offers: boolean }>('POST', `/hush-business/${encodeURIComponent(uid)}/consent`, { offers: v }).then(r => setC(x => (x ? { ...x, offers: r.offers } : x))).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  return <CCard style={{ gap: S.xs, marginBottom: S.md }}>
    <Text style={ct.h3}>{c.name}</Text>
    {[c.category, c.about, c.hours].map((x, i) => (x ? <Text key={i} style={ct.small}>{x}</Text> : null))}
    {c.sendsOffers || c.offers ? <CToggleRow label={$t('app.chat.BizCard.offers', 'Send me offers in this chat')} value={c.offers} onChange={set} /> : null}
  </CCard>;
}
