// Gatecode join (HGV2-10): scan a LoopVib QR (camera on Android/iOS) or paste the link, see what it opens first
// (GET /qr/scan/{tok}), then join or ask to join (POST /qr/scan/{tok}). Works for Hoods and Hush groups (#252, #158).
import { vsp } from '../../theme/tokens';
import { inviteUrl } from '../../lib/inviteLink';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useEffect, useRef, useState } from 'react';
import { Ev } from '../../lib/motionEvent';
import { View, Text, Platform } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, CToggleRow, useCToast, ct } from '../ui';
import { call, online } from '../../lib/api';
import { chat } from '../useChat';
import { pastedLink } from '../../lib/pastedLink';
import { scanKind } from '../../lib/scanKind';
import { openIncoming } from '../../lib/links';
import { useSwitch } from '../../lib/config';
import { useSimple } from '../../lib/simple';
import { CodePage } from './CodePage';
import { MyCodeFull } from './People';

const tokenOf = (s: string) => { const m = s.trim().match(/(?:(?:loopvib|vibeloop):\/\/qr\/|\/qr\/)?([A-Za-z0-9_-]{10,64})$/); return m ? m[1] : null; };
type Preview = { kind: 'join' | 'request'; target: { kind: 'town' | 'group'; id: string; name: string; rules?: boolean; members?: number; purpose?: string }; alreadyMember: boolean; expiresAt: number };

export function QrJoin(p: any) { const simple = useSimple(); return simple && !p.route?.params?.token ? <CodePage first="scan" mine={top => <MyCodeFull top={top} />} scan={top => <QrScan {...p} top={top} />} /> : <QrScan {...p} />; }   // simple version: the Scan tab of My code; an opened link goes straight to what it joins
export function QrScan({ navigation, route, top }: any) {
  const postQr = useSwitch('postQr'); const qrPair = useSwitch('qrPair'); const sent = useRef('');   // owner 12 Dec (d): the scanner also opens post, Flick and profile links (OFF = join codes only)
  const { toast, show } = useCToast(); const [raw, setRaw] = useState<string>(route?.params?.token ?? ''); const [tok, setTok] = useState<string | null>(route?.params?.token ?? null);
  const [pv, setPv] = useState<Preview | null>(null); const [err, setErr] = useState<string | null>(null); const [rules, setRules] = useState(false); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const Cam = Platform.OS === 'web' ? null : (() => { try { return require('expo-camera'); } catch { return null; } })();
  const [perm, ask] = Cam ? Cam.useCameraPermissions() : [null, async () => null];
  useEffect(() => { if (!tok) return; if (!online()) { setErr('Joining needs a connection.'); return; } setErr(null); setPv(null);
    call<Preview>('GET', `/qr/scan/${tok}`).then(setPv).catch(e => setErr(e.message)); }, [tok]);
  const other = pastedLink(raw);      // a call link, or a group's code link
  const go = async () => {
    if (!tok || !pv) return; setBusy(true);
    try {
      const r = await call<any>('POST', `/qr/scan/${tok}`, { acceptRules: rules, note: note.trim() || null });
      if (r.joined) { show(`You joined ${pv.target.name}`); if (pv.target.kind === 'group') { await chat.loadAll(); navigation.replace('ChatRoom', { id: pv.target.id }); } else navigation.replace('TownRoom', { id: pv.target.id }); }
      else { show($t('app.chat.screens.QrJoin.request_sent_an_admin_will_let', 'Request sent — an admin will let you in')); navigation.goBack(); }
    } catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      {top ?? <CHeader title={$t("app.chat.screens.QrJoin.scan_to_join", "Scan to join")} sub={$t("app.chat.screens.QrJoin.hoods_and_hush_groups", "Hoods and Hush groups")} />}
      {!tok ? <>
        {Cam && perm?.granted ? <View style={{ height: 280, borderRadius: 18, overflow: 'hidden', marginBottom: 12 }}>
          <Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => { const k = scanKind(String(data), postQr, qrPair); if (k?.kind === 'join') setTok(k.token); else if (k?.kind === 'pair' && sent.current !== k.id) { sent.current = k.id; navigation.replace('QrPairApprove', { id: k.id, n: k.n }); } else if (k?.kind === 'link' && sent.current !== k.url) { sent.current = k.url; openIncoming(k.url, navigation.navigate); } }} />
        </View> : Cam ? <CBtn title={$t("app.chat.screens.QrJoin.allow_the_camera_to_scan", "Allow the camera to scan")} icon="camera" onPress={() => ask()} /> : null}
        <CInput label={top ? $t("app.chat.screens.CodePage.paste", "Paste an invite link or a group's code link") : $t("app.chat.screens.QrJoin.or_paste_the_invite_link", "Or paste the invite link")} value={raw} onChangeText={setRaw} autoCapitalize="none" placeholder={top ? undefined : $t("app.chat.screens.QrJoin.vibeloop_qr", "vibeloop://qr/…")} />
        <CBtn title={$t("app.chat.screens.QrJoin.open", "Open")} disabled={!other && !tokenOf(raw)} onPress={() => other ? navigation.replace(other.route, other.params) : setTok(tokenOf(raw))} />
      </> : err ? <CCard><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title={$t("app.chat.screens.QrJoin.scan_another", "Scan another")} onPress={() => { setTok(null); setErr(null); }} /></CCard>
        : !pv ? <Text style={ct.small}>{$t("app.chat.screens.QrJoin.checking_the_code", "Checking the code…")}</Text> : (
        <CCard>
          <Ev motionKey="hush.scanner" kind="pop"><Text style={ct.h3}>{pv.target.name}</Text></Ev>
          <Text style={[ct.small, { marginTop: 4 }]}>{pv.target.kind === 'group' ? `Hush group · ${pv.target.members} members` : 'Local group'}{pv.target.purpose ? ` · ${pv.target.purpose}` : ''}</Text>
          <Text style={[ct.small, { marginTop: 8 }]}>{pv.alreadyMember ? "You're already in." : pv.kind === 'join' ? 'This code adds you straight away.' : 'This code asks an admin to let you in.'}</Text>
          {pv.target.rules && pv.kind === 'join' ? <CToggleRow label={$t("app.chat.screens.QrJoin.i_accept_the_hood_rules", "I accept the Hood rules")} value={rules} onChange={setRules} /> : null}
          {pv.kind === 'request' ? <CInput label={$t("app.chat.screens.QrJoin.note_for_the_admins_optional", "Note for the admins (optional)")} value={note} onChangeText={setNote} maxLength={200} /> : null}
          {!pv.alreadyMember ? <CBtn title={busy ? 'Working…' : pv.kind === 'join' ? 'Join' : 'Ask to join'} disabled={busy || (!!pv.target.rules && pv.kind === 'join' && !rules)} onPress={go} /> : null}
        </CCard>)}
    </CScreen>{toast}</View>
  );
}

/** Group admins: make / revoke QR codes and handle join requests. Rendered inside Group info. */
export function GroupQrPanel({ cid }: { cid: string }) {
  const { toast, show } = useCToast(); const [codes, setCodes] = useState<any[]>([]); const [fresh, setFresh] = useState<{ link: string; web: string; kind: string } | null>(null);
  const [reqs, setReqs] = useState<any[]>([]); const [sure, setSure] = useState<string | null>(null);      // Reset asks once: the old code stops at once
  const QRCode = require('react-native-qrcode-svg').default;
  const load = () => { call<any[]>('GET', `/qr?targetKind=group&targetId=${cid}`).then(setCodes).catch(() => setCodes([])); call<any[]>('GET', `/conv/${cid}/requests`).then(setReqs).catch(() => setReqs([])); };
  usePulled(() => load());
  useEffect(load, [cid]);
  const make = (kind: 'join' | 'request') => call<any>('POST', '/qr', { kind, targetKind: 'group', targetId: cid, ttlHours: 168 }).then(r => { setFresh({ link: r.link, web: inviteUrl(r.token), kind }); load(); }).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.screens.QrJoin.qr_invites", "QR invites")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><CBtn small title={$t("app.chat.screens.QrJoin.join_code", "Join code")} icon="qr" onPress={() => make('join')} /><CBtn small kind="ghost" title={$t("app.chat.screens.QrJoin.request_code", "Request code")} icon="qr" onPress={() => make('request')} /></View>
      {fresh ? <View style={{ alignItems: 'center', marginTop: 10, gap: 6 }}><Ev key={fresh.link} motionKey="hush.invite_qr" kind="pop"><View style={{ backgroundColor: '#fff', padding: vsp(10), borderRadius: 12 }}><QRCode value={fresh.link} size={170} /></View></Ev>
        <Text style={ct.small} selectable>{fresh.web}</Text><Text style={ct.tiny}>{$t("app.chat.screens.QrJoin.shown_once_valid_7_days", "Shown once — valid 7 days.")} {fresh.kind === 'join' ? 'Scanning adds people.' : 'Scanning sends you a request.'}</Text></View> : null}
      {codes.filter(c => c.state === 'active').map(c => <View key={c.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
        <Text style={[ct.small, { flex: 1 }]}>{c.kind === 'join' ? $t("app.chat.screens.QrJoin.kind_join", "Join") : $t("app.chat.screens.QrJoin.kind_request", "Request")} {$t("app.chat.screens.QrJoin.code_used", "code · used")} {c.uses}{c.maxUses ? `/${c.maxUses}` : ''}</Text>
        <CBtn small kind="ghost" title={sure === c.id ? $t("app.chat.screens.QrJoin.reset_sure", "Old code stops · Reset?") : $t("app.chat.screens.QrJoin.reset", "Reset")}
          onPress={() => { if (sure !== c.id) { setSure(c.id); return; } setSure(null); call<any>('POST', `/qr/${c.id}/rotate`).then(r => { setFresh({ link: r.link, web: inviteUrl(r.token), kind: c.kind }); load(); }).catch(e => show(e.message, true)); }} />
        <CBtn small kind="ghost" title={$t("app.chat.screens.QrJoin.turn_off", "Turn off")} onPress={() => call('POST', `/qr/${c.id}/revoke`).then(load).catch(e => show(e.message, true))} /></View>)}
      {reqs.length ? <Text style={[ct.h3, { marginTop: 10 }]}>{$t("app.chat.screens.QrJoin.asking_to_join", "Asking to join")}</Text> : null}
      {reqs.map(r => <View key={r.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}>
        <Text style={[ct.small, { flex: 1 }]}>{r.user.name}{r.note ? ` · “${r.note}”` : ''}</Text>
        <CBtn small title={$t("app.chat.screens.QrJoin.let_in", "Let in")} onPress={() => call('POST', `/conv/${cid}/requests/${r.user.id}`, { approve: true }).then(load).catch(e => show(e.message, true))} />
        <CBtn small kind="ghost" title={$t("app.chat.screens.QrJoin.decline", "Decline")} onPress={() => call('POST', `/conv/${cid}/requests/${r.user.id}`, { approve: false }).then(load).catch(e => show(e.message, true))} /></View>)}
      {toast}
    </CCard>
  );
}
