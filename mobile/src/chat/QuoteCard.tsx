// Quotations in a business chat (features.bizQuotes OFF; server biz_quotes.py). The customer accepts or declines while it is open; nothing is paid here.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../lib/api';
import { flash } from '../lib/flash';
import { t as $t } from '../lib/config';
import { S, vfs } from '../theme/tokens';

type Quote = { id: string; lines: { title: string; qty: number; paise: number }[]; gstPct: number; note: string; status: string; open: boolean; subtotal: number; cgst: number; sgst: number; total: number };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;

export function QuoteCard({ id, me, text, ink, soft, accent }: { id: string; me: boolean; text: string; ink: string; soft: string; accent: string }) {
  const [q, setQ] = useState<Quote | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { call<Quote>('GET', `/quotes/${id}`).then(setQ).catch(() => setQ(null)); }, [id]);
  if (!q) return <Text style={{ color: ink }}>{text}</Text>;
  const answer = (yes: boolean) => { setBusy(true); call<Quote>('POST', `/quotes/${id}/answer`, { yes }).then(setQ).catch((e: any) => flash(e?.message || $t("app.ux6.not_sent", "Not sent. Try again."), 'err')).finally(() => setBusy(false)); };
  return <View style={{ gap: S.xs, minWidth: 200 }}>
    <Text style={{ fontWeight: '700', color: ink }}>{$t('app.chat.QuoteCard.title', 'Quotation')}</Text>
    {q.lines.map((l, i) => <Text key={i} style={{ color: ink }}>{l.qty} × {l.title} · {rs(l.qty * l.paise)}</Text>)}
    {q.gstPct ? <Text style={{ fontSize: vfs(12), color: soft }}>{$t('app.chat.QuoteCard.gst', 'CGST + SGST')} {q.gstPct}% · {rs(q.cgst + q.sgst)}</Text> : null}
    <Text style={{ fontWeight: '800', color: ink }}>{rs(q.total)}</Text>
    {q.note ? <Text style={{ color: soft }}>{q.note}</Text> : null}
    {q.status !== 'sent' ? <Text style={{ fontWeight: '700', color: accent }}>{q.status === 'accepted' ? $t('app.chat.QuoteCard.accepted', 'Accepted') : $t('app.chat.QuoteCard.declined', 'Declined')}</Text>
      : !q.open ? <Text style={{ color: soft }}>{$t('app.chat.QuoteCard.expired', 'Expired')}</Text>
      : !me ? <View style={{ flexDirection: 'row', gap: S.md }}>
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" disabled={busy} onPress={() => answer(true)}><Text style={{ fontWeight: '700', color: accent }}>{$t('app.chat.QuoteCard.accept', 'Accept')}</Text></Pressable>
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" disabled={busy} onPress={() => answer(false)}><Text style={{ color: soft }}>{$t('app.chat.QuoteCard.decline', 'Decline')}</Text></Pressable></View> : null}
  </View>;
}
