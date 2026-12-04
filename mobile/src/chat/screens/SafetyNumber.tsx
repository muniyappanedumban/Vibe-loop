// R162 safety numbers (features.safetyNumbers, OFF): two people compare one number, aloud or by scanning the other phone's code.
// Nothing is sent to the server: the number comes from both people's device keys on this phone. Once verified, a change is shown.
import React, { useCallback, useState } from 'react';
import { View, Text, Platform } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import QRCode from 'react-native-qrcode-svg';
import { t as $t } from '../../lib/config';
import { CScreen, CHeader, CCard, CBtn, useCToast, ct } from '../ui';
import { CC } from '../theme';
import { clearVerified, markVerified, safetyNumber, verifyState } from '../e2ee';

const K = 'app.chat.screens.SafetyNumber.';

export function SafetyNumber({ route }: any) {
  const userId: string = route?.params?.userId ?? ''; const name: string = route?.params?.name ?? '';
  const { toast, show } = useCToast();
  const [n, setN] = useState<{ digits: string; qr: string; theirs: string[] } | null>(null); const [st, setSt] = useState<'none' | 'verified' | 'changed'>('none');
  const [err, setErr] = useState<string | null>(null); const [scan, setScan] = useState(false);
  const Cam = Platform.OS === 'web' ? null : (() => { try { return require('expo-camera'); } catch { return null; } })();
  const [perm, ask] = Cam ? Cam.useCameraPermissions() : [null, async () => null];
  const load = useCallback(() => { setErr(null); safetyNumber(userId).then(setN).catch(e => setErr(e.message)); verifyState(userId).then(setSt).catch(() => {}); }, [userId]);
  useFocusEffect(load);
  const verify = async () => { if (!n) return; await markVerified(userId, n.theirs); setSt('verified'); show($t(K + 'marked', 'Marked as verified')); };
  const scanned = (data: string) => {
    setScan(false); if (!n) return;
    if (String(data).trim() === n.qr) verify(); else show($t(K + 'no_match', 'The codes don’t match. Don’t trust this chat for anything private until you know why.'), true);
  };
  return <CScreen>
    <CHeader title={$t(K + 'title', 'Safety number')} sub={name ? `${$t(K + 'with', 'With')} ${name}` : undefined} />
    {st === 'changed' ? <CCard style={{ borderColor: CC.coral, borderWidth: 1 }}><Text style={[ct.h3, { color: CC.coral }]} accessibilityRole="alert">{$t(K + 'changed', 'Their security code changed since you checked')}</Text>
      <Text style={ct.small}>{$t(K + 'changed_sub', 'A new phone, or somebody else. Compare again before you share anything private.')}</Text></CCard> : null}
    {err ? <CCard><Text style={ct.small}>{err}</Text></CCard> : !n ? null : <CCard style={{ alignItems: 'center', gap: 12 }}>
      <Text style={[ct.small, { textAlign: 'center' }]}>{$t(K + 'how', 'Compare this number with the one on their phone, or scan their code. If they match, nobody is reading along.')}</Text>
      <Text selectable accessibilityLabel={n.digits} style={{ fontSize: 20, letterSpacing: 2, textAlign: 'center', color: CC.ink, fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace' }}>{n.digits}</Text>
      <View style={{ padding: 10, backgroundColor: '#fff', borderRadius: 12 }}><QRCode value={n.qr} size={180} /></View>
      <Text style={[ct.small, { color: st === 'verified' ? CC.teal : CC.inkSoft }]}>{st === 'verified' ? $t(K + 'is_verified', 'Verified on this phone') : $t(K + 'not_verified', 'Not verified yet')}</Text>
    </CCard>}
    {scan && Cam ? <View style={{ height: 320, borderRadius: 16, overflow: 'hidden', marginTop: 12 }}>
      <Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => scanned(String(data))} /></View> : null}
    {n ? <View style={{ gap: 8, marginTop: 12 }}>
      {Cam ? <CBtn title={scan ? $t(K + 'stop_scan', 'Stop scanning') : $t(K + 'scan', 'Scan their code')} onPress={async () => { if (!scan && !perm?.granted) { const r: any = await ask(); if (!r?.granted) return show($t(K + 'no_camera', 'The camera is off for VibeLoop'), true); } setScan(!scan); }} /> : null}
      {st !== 'verified' ? <CBtn kind="ghost" title={$t(K + 'they_match', 'The numbers match: mark as verified')} onPress={verify} />
        : <CBtn kind="ghost" title={$t(K + 'unverify', 'Clear verification')} onPress={() => clearVerified(userId).then(() => setSt('none'))} />}
    </View> : null}
    {toast}
  </CScreen>;
}
