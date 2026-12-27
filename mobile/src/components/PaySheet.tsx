// UPI-first checkout step (owner request 28 Nov, #348). Wraps an existing Razorpay/Cashfree order (payUrl from the
// server); it never marks anything paid — the server does that only from the verified provider webhook.
// Steps: 1 amount → 2 "Pay with UPI app" (opens the secure checkout, which offers UPI apps first, then cards/netbanking)
// or open the same payment page on another phone (the QR holds payUrl, a web link, not a UPI QR) → 3 the app waits for the server to confirm.
import { useLowEdge } from '../lib/lowEdge';
import { vfs, vsp } from '../theme/tokens';
import { payTitle } from '../lib/payShown';
import { openPaymentResult } from '../lib/payResult';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useRef } from 'react';
import { holdPlain } from '../theme/festivalWear';
import { View, Text, Pressable, StyleSheet, Linking } from 'react-native';
import { Fx, MoModal, useMotion } from '../lib/motion';
import QRCode from 'react-native-qrcode-svg';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { Ev } from '../lib/motionEvent';
import { inr } from '../lib/locale';

export type PayOrder = { payUrl?: string; orderId?: string; testMode?: boolean; amount?: number };

export function PaySheet({ order, title, amount, onClose: shut }: { order: PayOrder | null; title: string; amount?: number; onClose: () => void }) {
  const low = useLowEdge(30);
  // A festival never dresses a payment: LoopVib's own colours from before the sheet is drawn until it closes, on whatever page it opened.
  const held = useRef<(() => void) | null>(null), free = () => { held.current?.(); held.current = null; }; if (order?.payUrl) held.current ??= holdPlain(); else free();
  useEffect(() => free, []); const onClose = () => { free(); shut(); };
  const moOpen = useMotion('both.checkout_open'); const moUpi = useMotion('glow.pay_with_upi');   // R124, both default OFF
  if (!order?.payUrl) return null;
  const paise = amount ?? order.amount; const toResult = () => { onClose(); if (order.orderId) openPaymentResult(order.orderId); };      // every payment ends on the same page, whoever asked for it
  return (
    <MoModal visible transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={s.backdrop} onPress={onClose} accessibilityLabel={$t("app.components.PaySheet.close_payment", "Close payment")} />
      <Fx on={moOpen} kind="rise" trigger={order.payUrl}><View style={[s.sheet, { paddingBottom: low }]}>
        <View style={s.grab} />
        <Text style={T.h3}>{title}</Text>
        {paise ? <Text style={s.amount}>{inr(paise)}</Text> : null}
        {order.testMode ? <Text style={[T.small, { color: C.warn }]}>{$t("app.components.PaySheet.test_mode_no_real_money_moves", "Test mode — no real money moves.")}</Text> : null}
        <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.components.PaySheet.step_1_pay", "STEP 1 · PAY")}</Text>
        <Ev motionKey="glow.pay_with_upi" kind="pop"><Fx on={moUpi} kind="nudge" loop={false}><Btn title={payTitle(paise ? inr(paise) : '').trim()} icon="cash" onPress={() => { Linking.openURL(order.payUrl!).catch(() => {}); toResult(); }} style={{ marginTop: 6 }} /></Fx></Ev>
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.components.PaySheet.opens_the_secure_checkout_pick_any_upi_a", "Opens the secure checkout: pick any UPI app, or a card or netbanking.")}</Text>
        <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.components.PaySheet.or_open_the_payment_page_on_another_phon", "OR OPEN THE PAYMENT PAGE ON ANOTHER PHONE")}</Text>
        <Text style={T.small}>{$t("app.components.PaySheet.scan_with_that_phone_s_camera_a_upi_app_", "Scan with that phone's camera. A UPI app's scanner can't read this code.")}</Text>
        <View style={s.qr} accessible accessibilityLabel={$t("app.components.PaySheet.code_that_opens_the_payment_page_on_anot", "Code that opens the payment page on another phone")}><QRCode value={order.payUrl} size={150} color="#0B1F24" backgroundColor="#fff" /></View>
        <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.components.PaySheet.step_2_done", "STEP 2 · DONE")}</Text>
        <Text style={T.small}>{$t('app.components.PaySheet.opens_itself', 'It opens by itself as soon as the bank confirms the payment, usually within a minute. You can close this.')}</Text>
        {order.orderId ? <Btn kind="ghost" title={$t("app.components.PaySheet.see", "I paid on the other phone")} onPress={toResult} style={{ marginTop: S.md }} /> : null}
        <Btn title={$t("app.components.PaySheet.close", "Close")} kind="ink" onPress={onClose} style={{ marginTop: S.md }} />
      </View></Fx>
    </MoModal>
  );
}
const s = liveSheet(() => StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: { position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: vsp(20), paddingBottom: vsp(30) },
  grab: { alignSelf: 'center', width: 44, height: 5, borderRadius: 3, backgroundColor: C.line, marginBottom: 12 },
  amount: { fontSize: vfs(30), fontWeight: '800', color: C.ink, marginTop: 4 },
  qr: { alignSelf: 'center', marginTop: 8, padding: vsp(8), backgroundColor: '#fff', borderRadius: 12 },
}));
