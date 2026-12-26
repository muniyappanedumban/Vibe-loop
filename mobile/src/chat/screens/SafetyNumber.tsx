// R162 safety numbers (features.safetyNumbers, OFF). One number per device of theirs, made with THIS phone's own key, so a key planted in
// the directory can't make two phones agree (vibeloop5's read). They count their own devices; my QR carries my phone's key for them to scan.
// Nothing is sent to the server.
import { vfs, vsp } from '../../theme/tokens';
import React, { useCallback, useState } from 'react';
import { View, Text, Platform } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import QRCode from 'react-native-qrcode-svg';
import { t as $t } from '../../lib/config';
import { CScreen, CHeader, CCard, CBtn, useCToast, ct } from '../ui';
import { LoadState } from '../../components/UI';
import { CC } from '../theme';
import { clearVerified, markVerified, safetyNumbers, scannedKey, verifyState, type SafetyDevice } from '../e2ee';

const K = 'app.chat.screens.SafetyNumber.';
const mono = { fontSize: vfs(18), letterSpacing: 2, textAlign: 'center' as const, color: CC.ink, fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace' };

export function SafetyNumber({ route }: any) {
  const userId: string = route?.params?.userId ?? ''; const name: string = route?.params?.name ?? '';
  const { toast, show } = useCToast();
  const [n, setN] = useState<{ myQr: string; devices: SafetyDevice[] } | null>(null); const [st, setSt] = useState<'none' | 'verified' | 'changed'>('none');
  const [err, setErr] = useState<string | null>(null); const [scan, setScan] = useState(false); const [showMine, setShowMine] = useState(false);
  const Cam = Platform.OS === 'web' ? null : (() => { try { return require('expo-camera'); } catch { return null; } })();
  const [perm, ask] = Cam ? Cam.useCameraPermissions() : [null, async () => null];
  const load = useCallback(() => { setErr(null); safetyNumbers(userId).then(setN).catch(e => setErr(e.message)); verifyState(userId).then(setSt).catch(() => setSt('none')); }, [userId]);
  useFocusEffect(load);
  const mark = async (keys: string[]) => { await markVerified(userId, keys); load(); show($t(K + 'marked', 'Marked as verified')); };
  const scanned = (data: string) => {
    setScan(false); const k = scannedKey(data);
    if (k && n?.devices.some(d => d.key === k)) mark([k]);
    else show($t(K + 'no_match', 'That code isn’t one of their devices. Don’t trust this chat for anything private until you know why.'), true);
  };
  return <CScreen>
    <CHeader title={$t(K + 'title', 'Safety number')} sub={name ? `${$t(K + 'with', 'With')} ${name}` : undefined} />
    {st === 'changed' ? <CCard style={{ borderColor: CC.coral, borderWidth: 1 }}><Text style={[ct.h3, { color: CC.coral }]} accessibilityRole="alert">{$t(K + 'changed', 'A device of theirs isn’t checked')}</Text>
      <Text style={ct.small}>{$t(K + 'changed_sub', 'A new phone, or somebody else. Check it before you share anything private.')}</Text></CCard> : null}
    {err || !n ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      <CCard><Text style={ct.small}>{$t(K + 'how', 'Ask them how many phones and computers they use LoopVib on. Each one is listed here with its own number: it must match the number their device shows for you. A device they don’t know is somebody else.')}</Text>
        <Text style={[ct.h3, { marginTop: 8 }]}>{`${n.devices.length} ${n.devices.length === 1 ? $t(K + 'device', 'device') : $t(K + 'devices', 'devices')}`}</Text></CCard>
      {n.devices.map((d, i) => <CCard key={d.key} style={{ marginTop: 8, alignItems: 'center', gap: 8 }}>
        <Text style={ct.small}>{`${$t(K + 'device_n', 'Device')} ${i + 1}`}{d.verified ? ` · ${$t(K + 'is_verified', 'verified')}` : ''}</Text>
        <Text selectable accessibilityLabel={d.digits} style={mono}>{d.digits}</Text>
        {!d.verified ? <CBtn small kind="ghost" title={$t(K + 'they_match', 'This matches their screen')} onPress={() => mark([d.key])} /> : null}
      </CCard>)}
    </>}
    {scan && Cam ? <View style={{ height: 320, borderRadius: 16, overflow: 'hidden', marginTop: 12 }}>
      <Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => scanned(String(data))} /></View> : null}
    {showMine && n ? <CCard style={{ marginTop: 12, alignItems: 'center' }}><Text style={[ct.small, { marginBottom: 8 }]}>{$t(K + 'my_code', 'Let them scan this from their phone')}</Text>
      <View style={{ padding: vsp(10), backgroundColor: '#fff', borderRadius: 12 }}><QRCode value={n.myQr} size={180} /></View></CCard> : null}
    {n ? <View style={{ gap: 8, marginTop: 12 }}>
      {Cam ? <CBtn title={scan ? $t(K + 'stop_scan', 'Stop scanning') : $t(K + 'scan', 'Scan their code')} onPress={async () => { if (!scan && !perm?.granted) { const r: any = await ask(); if (!r?.granted) return show($t(K + 'no_camera', 'The camera is off for LoopVib'), true); } setScan(!scan); }} /> : null}
      <CBtn kind="ghost" title={showMine ? $t(K + 'hide_mine', 'Hide my code') : $t(K + 'show_mine', 'Show my code')} onPress={() => setShowMine(!showMine)} />
      {st !== 'none' ? <CBtn kind="ghost" title={$t(K + 'unverify', 'Clear verification')} onPress={() => clearVerified(userId).then(load)} /> : null}
    </View> : null}
    {toast}
  </CScreen>;
}
