// The code a customer shows at the counter (printing, bookings): a QR and its six numbers; and the store's side: scan it or type it.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { Btn, Field } from './UI';
import { S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { codeOf } from '../lib/shopPrintRules';

let Cam: any = null; try { Cam = require('expo-camera'); } catch { /* this build has no camera part: the numbers are typed */ }
const usePerm: () => [any, () => void] = Cam?.useCameraPermissions ?? (() => [null, () => {}]);

export function ShowCode({ code }: { code: string }) {
  return <View accessible accessibilityLabel={$t('app.components.ShopCode.yours', 'Your code: {code}').replace('{code}', code.split('').join(' '))} style={{ alignItems: 'center', gap: S.sm, marginVertical: S.sm }}>
    <View style={{ padding: S.md, backgroundColor: '#fff', borderRadius: 16 }}><QRCode value={`LVC-${code}`} size={170} quietZone={6} color="#0E1838" backgroundColor="#fff" /></View>
    <Text style={[T.h2, { letterSpacing: 4 }]}>{code.slice(0, 3)} {code.slice(3)}</Text></View>;
}

export function AskCode({ title, busy, onCode }: { title: string; busy?: boolean; onCode: (code: string) => void }) {
  const [perm, ask] = usePerm(); const [open, setOpen] = useState(false); const [raw, setRaw] = useState(''); const code = codeOf(raw);
  return <View style={{ gap: S.sm, marginVertical: S.sm }}>
    {open && Cam && perm?.granted ? <View style={{ height: 240, borderRadius: 18, overflow: 'hidden' }}><Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => { const c = codeOf(String(data)); if (c && !busy) { setOpen(false); setRaw(c); onCode(c); } }} /></View> : null}
    {Cam ? <Btn small kind="ghost" icon="camera" title={open ? $t('app.components.ShopCode.close', 'Close the camera') : $t('app.components.ShopCode.scan', 'Scan the customer’s code')} style={{ alignSelf: 'flex-start' }} onPress={() => { if (!perm?.granted) ask(); setOpen(!open); }} /> : null}
    <Field label={$t('app.components.ShopCode.type', 'Or type the 6 numbers')} value={raw} onChangeText={setRaw} keyboardType="number-pad" maxLength={11} />
    <Btn title={title} disabled={busy || !code} onPress={() => code && onCode(code)} /></View>;
}
