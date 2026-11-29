// Sign in on another device without SMS or email (server: dendo-ea, device-login branch on top of #137).
//  DeviceCode (Security → Sign in another device): a 6-digit code that changes every 60 s; type it on the new device
//  together with your @ID. DeviceApprovals: requests from new devices ("Approve sign-in?") — approve or deny.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, AccessibilityInfo } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

export function DeviceCode({ navigation }: any) {
  const [c, setC] = useState<{ code: string; expiresIn: number; handle: string } | null>(null); const [left, setLeft] = useState(0);
  const [err, setErr] = useState<string | null>(null); const timer = useRef<any>(null);
  const load = () => call<any>('POST', '/me/device-code').then(r => { setC(r); setLeft(r.expiresIn ?? 60); setErr(null); AccessibilityInfo.announceForAccessibility?.('New sign-in code shown'); })
    .catch(e => setErr(e.status === 404 ? 'Device sign-in arrives with the next server update.' : e.message));
  useEffect(() => { load(); return () => clearInterval(timer.current); }, []);
  useEffect(() => { clearInterval(timer.current); timer.current = setInterval(() => setLeft(l => { if (l <= 1) { load(); return 0; } return l - 1; }), 1000); return () => clearInterval(timer.current); }, [c?.code]);
  return (
    <Screen>
      <Header title="Sign in another device" sub="No SMS or email needed" />
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title="Try again" style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={load} /></Card> : !c ? <SkeletonCard media={false} /> : (<>
        <Card style={{ alignItems: 'center', paddingVertical: 28 }}>
          <Text style={T.small}>On the new device, choose “Use my other device”, enter</Text>
          <Text style={[T.h3, { marginTop: 4 }]}>{c.handle}</Text>
          <Text style={T.small}>and this code:</Text>
          <Text accessibilityLabel={`Code ${c.code.split('').join(' ')}`} selectable style={{ fontSize: 44, fontWeight: '800', letterSpacing: 10, color: C.ink, marginTop: 10, fontVariant: ['tabular-nums'] }}>{c.code.slice(0, 3)} {c.code.slice(3)}</Text>
          <View style={{ height: 6, alignSelf: 'stretch', borderRadius: 3, backgroundColor: C.track, marginTop: 16, overflow: 'hidden' }}><View style={{ height: 6, width: `${Math.round((left / (c.expiresIn || 60)) * 100)}%`, backgroundColor: C.violet }} /></View>
          <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">New code in {left}s</Text>
        </Card>
        <Btn kind="ghost" title="Requests from new devices" icon="shield" style={{ marginTop: S.md }} onPress={() => navigation.navigate('DeviceApprovals')} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>Only show this code to yourself. Anyone with it and your @ID can sign in as you for the next minute. Wrong codes lock after 5 tries.</Text>
      </>)}
    </Screen>
  );
}

type Req = { id: string; device?: string; ip?: string; at: number; expiresAt: number };
export function DeviceApprovals() {
  const [items, setItems] = useState<Req[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null); const { toast, show } = useToast();
  const fetchData = () => call<{ items: Req[] }>('GET', '/me/device-approvals').then(r => { setItems(r.items ?? []); setErr(null); });
  useRefreshable(() => fetchData().then(() => setErr(null)), items != null);
  const load = () => fetchData().catch(e => setErr(e.status === 404 ? 'Device sign-in arrives with the next server update.' : e.message));
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);
  const act = async (id: string, approve: boolean) => {
    setBusy(id);
    try { await call('POST', `/me/device-approvals/${id}`, { approve }); show(approve ? 'Approved — the new device is signing in' : 'Denied'); load(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(null); }
  };
  const ago = (t: number) => { const s = Math.max(0, Math.round((Date.now() - t) / 1000)); return s < 60 ? `${s}s ago` : `${Math.round(s / 60)} min ago`; };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Approve sign-in" sub="Requests from new devices" />
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title="Try again" style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={load} /></Card> : !items ? <SkeletonCard media={false} /> :
        !items.length ? <Card><Text style={T.small}>No sign-in requests right now. When you choose “Approve on my other device” on a new phone or browser, it shows up here.</Text></Card> :
        items.map(r => (
          <Card key={r.id} style={{ marginBottom: 10 }}>
            <Row icon="shield" title={r.device || 'New device'} sub={`${r.ip ? r.ip + ' · ' : ''}${ago(r.at)} · expires in ${Math.max(0, Math.round((r.expiresAt - Date.now()) / 1000))}s`} />
            <Text style={[T.small, { marginTop: 6 }]}>Is this you signing in right now? Only approve if you just asked for it on that device.</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
              <Btn small title="Approve" icon="check" disabled={busy === r.id} onPress={() => act(r.id, true)} />
              <Btn small kind="danger" title="Deny" icon="close" disabled={busy === r.id} onPress={() => act(r.id, false)} />
            </View>
          </Card>))}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>Didn’t ask for this? Deny it — your account stays safe. Consider turning on two-factor in Security.</Text>
    </Screen>{toast}</View>
  );
}
