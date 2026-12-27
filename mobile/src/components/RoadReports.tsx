// Road reports on the map (owner yes 14 Dec 2026; off). A report shows to others after a second person or staff say the same, and goes by itself. Nobody is named.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Row, useToast } from './UI';
import { call } from '../lib/api';
import { At } from '../lib/cityMap';
import { far } from '../lib/travel';
import { dateTime } from '../lib/locale';

const K = 'app.components.RoadReports.';
type Report = { id: string; kind: string; name: string; lat: number; lng: number; km: number; at: number; until: number; sure: boolean; staff: boolean };
const time = (n: number) => dateTime(new Date(n), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
export function RoadReports({ side, at, onGo }: { side: string; at: At; onGo: (a: At) => void }) {
  const [d, setD] = useState<{ items: Report[]; kinds: { key: string; name: string }[] } | null>(null); const [add, setAdd] = useState(false); const [kind, setKind] = useState(''); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const key = `${at.lat.toFixed(1)},${at.lng.toFixed(1)}`;
  useEffect(() => { let live = true; const h = setTimeout(() => call<any>('GET', `/travel/road?side=${side}&lat=${at.lat.toFixed(2)}&lng=${at.lng.toFixed(2)}`).then(r => { if (live) setD(r); }).catch(() => {}), 600); return () => { live = false; clearTimeout(h); }; }, [key, side]);
  const send = async () => { setBusy(true); try { const r = await call<{ items: Report[] }>('POST', '/travel/road', { side, kind, lat: at.lat, lng: at.lng }); setD(x => (x ? { ...x, items: r.items } : x)); setAdd(false); setKind(''); show($t(K + 'sent', "Sent. Others see it when a second person says the same.")); } catch (e: any) { show(e?.message ?? 'Could not send', 'err'); } finally { setBusy(false); } };
  if (!d) return null;
  return <><Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t(K + 'title', "Road reports near here")}</Text>
    {d.items.length ? d.items.slice(0, 8).map(r => <Row key={r.id} icon="flag" tint={C.danger} title={r.name} sub={[far(r.km), time(r.at), r.staff ? $t(K + 'staff', "confirmed by our team") : r.sure ? $t(K + 'two', "more than one person says so") : $t(K + 'wait', "yours, waiting for a second person")].join(' · ')} onPress={() => onGo({ lat: r.lat, lng: r.lng })} />)
      : <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'none', "No reports within 25 km. That doesn't mean every road is clear.")}</Text>}
    {add ? <View style={{ marginTop: S.sm }}><Text style={T.small}>{$t(K + 'where', "Move the map so its middle is on the road, then choose what is wrong. Don't do this while driving.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{d.kinds.map(k => <Chip key={k.key} label={$t(K + 'k_' + k.key, k.name)} active={kind === k.key} onPress={() => setKind(k.key)} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small title={$t(K + 'send', "Send report")} disabled={!kind || busy} onPress={send} /><Btn small kind="ghost" title={$t(K + 'cancel', "Cancel")} onPress={() => { setAdd(false); setKind(''); }} /></View></View>
      : <Btn small kind="ghost" icon="flag" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'add', "Report a road problem")} onPress={() => setAdd(true)} />}
  </Card>{toast}</>;
}
