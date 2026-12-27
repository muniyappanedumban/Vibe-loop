// Business kit (backend/app/biz_kit.py): what runs low with its supplier, a health check, this month's tips and a visiting card with a QR code.
// Each part hides while its switch is OFF (the server answers 404). Nothing is ordered or sent for the owner; the share sheet sends the message.
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { S, T } from '../theme/tokens';
import { Btn } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';

const K = 'app.screens.BizKit.';
type Low = { name: string; left: number; at: string; supplier: { name: string } | null; message: string };

export function BizKit() {
  const [low, setLow] = useState<Low[] | null>(null); const [health, setHealth] = useState<any>(null); const [tips, setTips] = useState<string[] | null>(null); const [card, setCard] = useState<any>(null);
  const [qr, setQr] = useState(false);
  useEffect(() => {
    call<{ items: Low[] }>('GET', '/org/reorder').then(x => setLow(x.items), () => setLow(null));
    call<any>('GET', '/org/health').then(setHealth, () => setHealth(null));
    call<{ tips: string[] }>('GET', '/org/season-tips').then(x => setTips(x.tips), () => setTips(null));
    call<any>('GET', '/org/card-kit').then(setCard, () => setCard(null));
  }, []);
  if (!low && !health && !tips && !card) return null;
  const send = (m: string) => { Share.share({ message: m }).catch(() => {}); };
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    {health ? <><Text style={T.h3}>{$t(K + 'health', 'Business check: {n} of {of} done').replace('{n}', String(health.done)).replace('{of}', String(health.of))}</Text>
      {health.checks.filter((c: any) => !c.ok).map((c: any) => <Text key={c.key} style={T.small}>{c.todo}</Text>)}</> : null}
    {low ? <><Text style={T.h3}>{$t(K + 'low', 'Runs low')}</Text>
      {low.length ? low.map((x, i) => <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
        <Text style={[T.small, { flex: 1 }]}>{x.name} · {x.left} · {x.at}{x.supplier ? ` · ${x.supplier.name}` : ''}</Text>
        <Btn small kind="ghost" title={$t(K + 'ask', 'Ask supplier')} onPress={() => send(x.message)} /></View>)
        : <Text style={T.small}>{$t(K + 'none_low', 'Nothing runs low.')}</Text>}</> : null}
    {tips && tips.length ? <><Text style={T.h3}>{$t(K + 'tips', 'Tips for this month')}</Text>{tips.map((t, i) => <Text key={i} style={T.small}>{t}</Text>)}</> : null}
    {card ? <><Text style={T.h3}>{$t(K + 'card', 'Visiting card')}</Text>
      <Text style={T.small}>{[card.name, card.phone, card.address].filter(Boolean).join(' · ')}</Text>
      {qr ? <View style={{ alignItems: 'center', padding: S.md, backgroundColor: '#fff' }}><QRCode value={card.link} size={160} /></View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <Btn small kind="ghost" title={qr ? $t(K + 'hide_qr', 'Hide QR code') : $t(K + 'show_qr', 'Show QR code')} onPress={() => setQr(!qr)} />
        <Btn small kind="ghost" title={$t(K + 'share', 'Share card')} onPress={() => send([card.name, card.phone, card.address, card.link].filter(Boolean).join('\n'))} /></View></> : null}
  </Card>;
}
