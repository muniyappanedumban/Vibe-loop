// UPI-first checkout step (owner request 28 Nov, #348). Wraps an existing Razorpay/Cashfree order (payUrl from the
// server); it never marks anything paid — the server does that only from the verified provider webhook.
// Steps: 1 amount → 2 "Pay with UPI app" (opens the secure checkout, which offers UPI apps first, then cards/netbanking)
// or open the same payment page on another phone (the QR holds payUrl, a web link, not a UPI QR) → 3 the app waits for the server to confirm.
import React from 'react';
import { View, Text, Pressable, StyleSheet, Linking } from 'react-native';
import { MoModal } from '../lib/motion';
import QRCode from 'react-native-qrcode-svg';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';

export type PayOrder = { payUrl?: string; orderId?: string; testMode?: boolean; amount?: number };

export function PaySheet({ order, title, amount, onClose }: { order: PayOrder | null; title: string; amount?: number; onClose: () => void }) {
  if (!order?.payUrl) return null;
  const paise = amount ?? order.amount;
  return (
    <MoModal visible transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={s.backdrop} onPress={onClose} accessibilityLabel="Close payment" />
      <View style={s.sheet}>
        <View style={s.grab} />
        <Text style={T.h3}>{title}</Text>
        {paise ? <Text style={s.amount}>₹{(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}</Text> : null}
        {order.testMode ? <Text style={[T.small, { color: C.warn }]}>Test mode — no real money moves.</Text> : null}
        <Text style={[T.tiny, { marginTop: S.md }]}>STEP 1 · PAY</Text>
        <Btn title="Pay with UPI app" icon="cash" onPress={() => Linking.openURL(order.payUrl!).catch(() => {})} style={{ marginTop: 6 }} />
        <Text style={[T.small, { marginTop: 6 }]}>Opens the secure checkout: pick any UPI app, or a card or netbanking.</Text>
        <Text style={[T.tiny, { marginTop: S.md }]}>OR OPEN THE PAYMENT PAGE ON ANOTHER PHONE</Text>
        <Text style={T.small}>Scan with that phone's camera. A UPI app's scanner can't read this code.</Text>
        <View style={s.qr} accessible accessibilityLabel="Code that opens the payment page on another phone"><QRCode value={order.payUrl} size={150} color={C.ink} backgroundColor="#fff" /></View>
        <Text style={[T.tiny, { marginTop: S.md }]}>STEP 2 · DONE</Text>
        <Text style={T.small}>We unlock it as soon as the payment provider confirms — usually within a minute. You can close this.</Text>
        <Btn title="Close" kind="ink" onPress={onClose} style={{ marginTop: S.md }} />
      </View>
    </MoModal>
  );
}
const s = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 20, paddingBottom: 30 },
  grab: { alignSelf: 'center', width: 44, height: 5, borderRadius: 3, backgroundColor: C.line, marginBottom: 12 },
  amount: { fontSize: 30, fontWeight: '800', color: C.ink, marginTop: 4 },
  qr: { alignSelf: 'center', marginTop: 8, padding: 8, backgroundColor: '#fff', borderRadius: 12 },
});
