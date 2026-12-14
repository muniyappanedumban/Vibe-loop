// Brand QR Connect (features.adworks.qrConnect, OFF; server backend/app/routes_ad_qr.py): a QR code for each approved ad of a running
// campaign. It opens that ad's own destination and stops when the campaign or the ad stops. Scans are counted per day, nobody is recorded.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card } from './UI';
import { ApiError, call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { qrLink, scansTotal, type QrRow } from '../lib/adQr';

type Part = { id: string; status: string; title?: string; format?: string };

export function AdQrCard({ campaignId, status, parts }: { campaignId: string; status: string; parts: Part[] }) {
  const on = useConfig(c => (c.cfg.features as any)?.['adworks.qrConnect'] === true);
  const base = useSession(s => s.apiUrl);
  const [rows, setRows] = useState<QrRow[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const live = on && (status === 'approved' || status === 'active');
  const load = useCallback(() => { if (!live) return; call<{ items: QrRow[] }>('GET', `/business/campaigns/${campaignId}/qr-codes`).then(r => setRows(r.items ?? [])).catch(() => setRows([])); }, [live, campaignId]);
  useEffect(load, [load]);
  if (!live) return null;
  const approved = parts.filter(p => p.status === 'approved');
  if (!approved.length) return null;
  const QRCode = require('react-native-qrcode-svg').default;
  const make = async (pid: string) => {
    setBusy(true); setMsg(null);
    try { await call('POST', `/business/campaigns/${campaignId}/qr/${encodeURIComponent(pid)}`); load(); }
    catch (e) { setMsg(e instanceof ApiError ? e.message : $t("app.components.AdQrCard.failed", "The QR code couldn’t be made.")); }
    finally { setBusy(false); }
  };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.components.AdQrCard.title", "QR codes")}</Text>
    <Text style={T.small}>{$t("app.components.AdQrCard.hint", "Each code opens this ad’s own page and stops when the campaign or the ad stops.")}</Text>
    {approved.map(p => {
      const row = rows.find(r => r.creativeId === p.id);
      return <View key={p.id} style={{ marginTop: S.md, alignItems: 'center', gap: 6 }}>
        <Text style={T.body} numberOfLines={1}>{p.title || p.format || p.id}</Text>
        {row ? <>
          <View style={{ backgroundColor: '#FFFFFF', padding: S.sm, borderRadius: 12 }}><QRCode value={qrLink(base, row.path)} size={180} /></View>
          <Text style={T.small} selectable>{qrLink(base, row.path)}</Text>
          <Text style={T.small}>{$t("app.components.AdQrCard.scans", "Scans")}: {scansTotal(row.scans)}</Text>
        </> : <Btn small kind="ghost" title={$t("app.components.AdQrCard.make", "Make a QR code")} disabled={busy} onPress={() => make(p.id)} />}
      </View>;
    })}
    {msg ? <Text style={[T.small, { marginTop: S.sm }]} accessibilityRole="alert">{msg}</Text> : null}
  </Card>;
}
