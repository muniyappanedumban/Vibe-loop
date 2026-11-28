// Gatecode join (HGV2-10): scan a VibeLoop QR (camera on Android/iOS) or paste the link, see what it opens first
// (GET /qr/scan/{tok}), then join or ask to join (POST /qr/scan/{tok}). Works for Hoods and Hush groups (#252, #158).
import React, { useEffect, useState } from 'react';
import { View, Text, Platform } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, CToggle, useCToast, ct } from '../ui';
import { call, online } from '../../lib/api';
import { chat } from '../useChat';
import { Mo } from '../hush-motionKit';

const tokenOf = (s: string) => { const m = s.trim().match(/(?:vibeloop:\/\/qr\/|\/qr\/)?([A-Za-z0-9_-]{10,64})$/); return m ? m[1] : null; };
type Preview = { kind: 'join' | 'request'; target: { kind: 'town' | 'group'; id: string; name: string; rules?: boolean; members?: number; purpose?: string }; alreadyMember: boolean; expiresAt: number };

export function QrJoin({ navigation, route }: any) {
  const { toast, show } = useCToast(); const [raw, setRaw] = useState<string>(route?.params?.token ?? ''); const [tok, setTok] = useState<string | null>(route?.params?.token ?? null);
  const [pv, setPv] = useState<Preview | null>(null); const [err, setErr] = useState<string | null>(null); const [rules, setRules] = useState(false); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const Cam = Platform.OS === 'web' ? null : (() => { try { return require('expo-camera'); } catch { return null; } })();
  const [perm, ask] = Cam ? Cam.useCameraPermissions() : [null, async () => null];
  useEffect(() => { if (!tok) return; if (!online()) { setErr('Joining needs a connection.'); return; } setErr(null); setPv(null);
    call<Preview>('GET', `/qr/scan/${tok}`).then(setPv).catch(e => setErr(e.message)); }, [tok]);
  const go = async () => {
    if (!tok || !pv) return; setBusy(true);
    try {
      const r = await call<any>('POST', `/qr/scan/${tok}`, { acceptRules: rules, note: note.trim() || null });
      if (r.joined) { show(`You joined ${pv.target.name}`); if (pv.target.kind === 'group') { await chat.loadAll(); navigation.replace('ChatRoom', { id: pv.target.id }); } else navigation.replace('TownRoom', { id: pv.target.id }); }
      else { show('Request sent — an admin will let you in'); navigation.goBack(); }
    } catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title="Scan to join" sub="Hoods and Hush groups" />
      {!tok ? <>
        {Cam && perm?.granted ? <View style={{ height: 280, borderRadius: 18, overflow: 'hidden', marginBottom: 12 }}>
          <Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => { const t = tokenOf(String(data)); if (t) setTok(t); }} />
          <Mo motionKey="hush.scanner" as="sweep" loop style={{ position: 'absolute', left: 16, right: 16, top: 12, height: 2 }}><View style={{ height: 2, backgroundColor: '#2BD9A8', opacity: 0.9 }} /></Mo>
        </View> : Cam ? <CBtn title="Allow the camera to scan" icon="camera" onPress={() => ask()} /> : null}
        <CInput label="Or paste the invite link" value={raw} onChangeText={setRaw} autoCapitalize="none" placeholder="vibeloop://qr/…" />
        <CBtn title="Open" disabled={!tokenOf(raw)} onPress={() => setTok(tokenOf(raw))} />
      </> : err ? <CCard><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title="Scan another" onPress={() => { setTok(null); setErr(null); }} /></CCard>
        : !pv ? <Text style={ct.small}>Checking the code…</Text> : (
        <CCard>
          <Text style={ct.h3}>{pv.target.name}</Text>
          <Text style={[ct.small, { marginTop: 4 }]}>{pv.target.kind === 'group' ? `Hush group · ${pv.target.members} members` : 'Hood'}{pv.target.purpose ? ` · ${pv.target.purpose}` : ''}</Text>
          <Text style={[ct.small, { marginTop: 8 }]}>{pv.alreadyMember ? "You're already in." : pv.kind === 'join' ? 'This code adds you straight away.' : 'This code asks an admin to let you in.'}</Text>
          {pv.target.rules && pv.kind === 'join' ? <CToggle label="I accept the Hood rules" value={rules} onChange={setRules} /> : null}
          {pv.kind === 'request' ? <CInput label="Note for the admins (optional)" value={note} onChangeText={setNote} maxLength={200} /> : null}
          {!pv.alreadyMember ? <CBtn title={busy ? 'Working…' : pv.kind === 'join' ? 'Join' : 'Ask to join'} disabled={busy || (!!pv.target.rules && pv.kind === 'join' && !rules)} onPress={go} /> : null}
        </CCard>)}
    </CScreen>{toast}</View>
  );
}

/** Group admins: make / revoke QR codes and handle join requests. Rendered inside Group info. */
export function GroupQrPanel({ cid }: { cid: string }) {
  const { toast, show } = useCToast(); const [codes, setCodes] = useState<any[]>([]); const [fresh, setFresh] = useState<{ link: string; kind: string } | null>(null);
  const [reqs, setReqs] = useState<any[]>([]);
  const QRCode = require('react-native-qrcode-svg').default;
  const load = () => { call<any[]>('GET', `/qr?targetKind=group&targetId=${cid}`).then(setCodes).catch(() => setCodes([])); call<any[]>('GET', `/conv/${cid}/requests`).then(setReqs).catch(() => setReqs([])); };
  useEffect(load, [cid]);
  const make = (kind: 'join' | 'request') => call<any>('POST', '/qr', { kind, targetKind: 'group', targetId: cid, ttlHours: 168 }).then(r => { setFresh({ link: r.link, kind }); load(); }).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>QR invites</Text>
      <View style={{ flexDirection: 'row', gap: 8 }}><CBtn small title="Join code" icon="qr" onPress={() => make('join')} /><CBtn small kind="ghost" title="Request code" icon="qr" onPress={() => make('request')} /></View>
      {fresh ? <View style={{ alignItems: 'center', marginTop: 10, gap: 6 }}><View style={{ backgroundColor: '#fff', padding: 10, borderRadius: 12 }}><QRCode value={fresh.link} size={170} /></View>
        <Text style={ct.small} selectable>{fresh.link}</Text><Text style={ct.tiny}>Shown once — valid 7 days. {fresh.kind === 'join' ? 'Scanning adds people.' : 'Scanning sends you a request.'}</Text></View> : null}
      {codes.filter(c => c.state === 'active').map(c => <View key={c.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
        <Text style={[ct.small, { flex: 1 }]}>{c.kind === 'join' ? 'Join' : 'Request'} code · used {c.uses}{c.maxUses ? `/${c.maxUses}` : ''}</Text>
        <CBtn small kind="ghost" title="Turn off" onPress={() => call('POST', `/qr/${c.id}/revoke`).then(load).catch(e => show(e.message, true))} /></View>)}
      {reqs.length ? <Text style={[ct.h3, { marginTop: 10 }]}>Asking to join</Text> : null}
      {reqs.map(r => <View key={r.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
        <Text style={[ct.small, { flex: 1 }]}>{r.user.name}{r.note ? ` · “${r.note}”` : ''}</Text>
        <CBtn small title="Let in" onPress={() => call('POST', `/conv/${cid}/requests/${r.user.id}`, { approve: true }).then(load).catch(e => show(e.message, true))} />
        <CBtn small kind="ghost" title="Decline" onPress={() => call('POST', `/conv/${cid}/requests/${r.user.id}`, { approve: false }).then(load).catch(e => show(e.message, true))} /></View>)}
      {toast}
    </CCard>
  );
}
