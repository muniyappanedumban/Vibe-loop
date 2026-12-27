// Sign in on another device without SMS or email (server: server lane, device-login branch on top of #137).
//  DeviceCode (Security → Sign in another device): a 6-digit code that changes every 60 s; type it on the new device
//  together with your @ID. DeviceApprovals: requests from new devices ("Approve sign-in?") — approve or deny.
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, AccessibilityInfo } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call } from '../lib/api';
import { Ev } from '../lib/motionEvent';

export function DeviceCode({ navigation }: any) {
  const [c, setC] = useState<{ code: string; expiresIn: number; handle: string } | null>(null); const [left, setLeft] = useState(0);
  const [err, setErr] = useState<string | null>(null); const timer = useRef<any>(null);
  const load = () => call<any>('POST', '/me/device-code').then(r => { setC(r); setLeft(r.expiresIn ?? 60); setErr(null); AccessibilityInfo.announceForAccessibility?.('New sign-in code shown'); })
    .catch(e => setErr(e.status === 404 ? 'Device sign-in isn’t available right now.' : e.message));
  useEffect(() => { load(); return () => clearInterval(timer.current); }, []);
  useEffect(() => { clearInterval(timer.current); timer.current = setInterval(() => setLeft(l => { if (l <= 1) { load(); return 0; } return l - 1; }), 1000); return () => clearInterval(timer.current); }, [c?.code]);
  return (
    <Screen>
      <Header title={$t("app.screens.DeviceSignIn.sign_in_another_device", "Sign in another device")} sub={$t("app.screens.DeviceSignIn.no_sms_or_email_needed", "No SMS or email needed")} />
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.DeviceSignIn.try_again", "Try again")} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={load} /></Card> : !c ? <SkeletonCard media={false} /> : (<>
        <Card style={{ alignItems: 'center', paddingVertical: vsp(28) }}>
          <Text style={T.small}>{$t("app.screens.DeviceSignIn.on_the_new_device_choose_use_my_other_de", "On the new device, choose “Use my other device”, enter")}</Text>
          <Text style={[T.h3, { marginTop: 4 }]}>{c.handle}</Text>
          <Text style={T.small}>{$t("app.screens.DeviceSignIn.and_this_code", "and this code:")}</Text>
          <Text accessibilityLabel={`Code ${c.code.split('').join(' ')}`} selectable style={{ fontSize: vfs(44), fontWeight: '800', letterSpacing: 10, color: C.ink, marginTop: 10, fontVariant: ['tabular-nums'] }}>{c.code.slice(0, 3)} {c.code.slice(3)}</Text>
          <View style={{ height: 6, alignSelf: 'stretch', borderRadius: 3, backgroundColor: C.track, marginTop: 16, overflow: 'hidden' }}><View style={{ height: 6, width: `${Math.round((left / (c.expiresIn || 60)) * 100)}%`, backgroundColor: C.violet }} /></View>
          <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{sayWith($t('app.screens.DeviceSignIn.new_code_in', "New code in {x}"), `${left}s`)}</Text>
        </Card>
        <Btn kind="ghost" title={$t("app.screens.DeviceSignIn.requests_from_new_devices", "Requests from new devices")} icon="shield" style={{ marginTop: S.md }} onPress={() => navigation.navigate('DeviceApprovals')} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.DeviceSignIn.only_show_this_code_to_yourself_anyone_w", "Only show this code to yourself. Anyone with it and your @ID can sign in as you for the next minute. Wrong codes lock after 5 tries.")}</Text>
      </>)}
    </Screen>
  );
}

type Req = { id: string; device?: string; ip?: string; at: number; expiresAt: number };
export function DeviceApprovals() {
  const [items, setItems] = useState<Req[] | null>(null); const [linked, setLinked] = useState(0); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => call<{ items: Req[] }>('GET', '/me/device-approvals').then(r => { setItems(r.items ?? []); setErr(null); }).catch(e => setErr(e.status === 404 ? 'Device sign-in isn’t available right now.' : e.message));
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t); }, []);
  const act = async (id: string, approve: boolean) => {
    setBusy(id);
    try { await call('POST', `/me/device-approvals/${id}`, { approve }); if (approve) setLinked(n => n + 1); show(approve ? 'Approved — the new device is signing in' : 'Denied'); load(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(null); }
  };
  const ago = (t: number) => { const s = Math.max(0, Math.round((Date.now() - t) / 1000)); return s < 60 ? `${s}s ago` : `${Math.round(s / 60)} min ago`; };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Ev motionKey="hush.device_linked" kind="pop" trigger={linked}><Header title={$t("app.screens.DeviceSignIn.approve_sign_in", "Approve sign-in")} sub={$t("app.screens.DeviceSignIn.requests_from_new_devices", "Requests from new devices")} /></Ev>
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.DeviceSignIn.try_again", "Try again")} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={load} /></Card> : !items ? <SkeletonCard media={false} /> :
        !items.length ? <Card><Text style={T.small}>{$t("app.screens.DeviceSignIn.no_sign_in_requests_right_now_when_you_c", "No sign-in requests right now. When you choose “Approve on my other device” on a new phone or browser, it shows up here.")}</Text></Card> :
        items.map(r => (
          <Card key={r.id} style={{ marginBottom: 10 }}>
            <Row icon="shield" title={r.device || 'New device'} sub={`${r.ip ? r.ip + ' · ' : ''}${ago(r.at)} · expires in ${Math.max(0, Math.round((r.expiresAt - Date.now()) / 1000))}s`} />
            <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.DeviceSignIn.is_this_you_signing_in_right_now_only_ap", "Is this you signing in right now? Only approve if you just asked for it on that device.")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
              <Btn small title={$t("app.screens.DeviceSignIn.approve", "Approve")} icon="check" disabled={busy === r.id} onPress={() => act(r.id, true)} />
              <Btn small kind="danger" title={$t("app.screens.DeviceSignIn.deny", "Deny")} icon="close" disabled={busy === r.id} onPress={() => act(r.id, false)} />
            </View>
          </Card>))}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.DeviceSignIn.didn_t_ask_for_this_deny_it_your_account", "Didn’t ask for this? Deny it — your account stays safe. Consider turning on two-factor in Security.")}</Text>
    </Screen>{toast}</View>
  );
}
