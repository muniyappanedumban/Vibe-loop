// Add or change your phone number (#137): SMS code to the NEW number → verified. Shown after sign-in to members who only
// have an email ("Add and verify your phone" — skippable unless the admin turns on access.requirePhone), and from settings.
import { vfs } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Platform, TextInput } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, useToast } from '../components/UI';
import { PhoneField, validPhone, digitsOf } from '../components/PhoneField';
import { call } from '../lib/api';

export function AddPhone({ navigation, route }: any) {
  const required = !!route?.params?.required; const fromLogin = !!route?.params?.fromLogin;
  const [cur, setCur] = useState<{ phone: string | null; phoneVerified: boolean } | null>(null);
  const [phone, setPhone] = useState(''); const [ticket, setTicket] = useState<any>(null); const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false); const [wait, setWait] = useState(0); const [waiting, setWaiting] = useState(false); const { toast, show } = useToast();
  useEffect(() => { call<any>('GET', '/me/contact').then(setCur).catch(() => setCur({ phone: null, phoneVerified: false })); }, []);
  useEffect(() => { if (!wait) return; const t = setTimeout(() => setWait(w => w - 1), 1000); return () => clearTimeout(t); }, [wait]);
  const send = async () => {
    setBusy(true);
    try { const t = await call<any>('POST', '/me/phone/start', { phone: '+91' + digitsOf(phone) }); setTicket(t); setCode(''); setWait(t.resendIn ?? 30); }
    catch (e: any) { show(e.message, 'err'); if (e?.retryAfter) setWait(e.retryAfter); } finally { setBusy(false); }
  };
  const confirm = async (c = code) => {
    if (c.length !== 6) return; setBusy(true);
    try { const r = await call<any>('POST', '/me/phone/confirm', { code: c }); setTicket(null); if (r.waiting) { setWaiting(true); return; } setCur({ phone: r.phone, phoneVerified: true }); show($t('app.screens.AddPhone.phone_verified', 'Phone verified')); if (fromLogin) setTimeout(() => navigation.goBack(), 600); }
    catch (e: any) { show(e.message, 'err'); setCode(''); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={cur?.phoneVerified ? 'Phone number' : 'Add your phone'} sub={required ? 'Needed to keep using LoopVib' : 'Sign in by SMS and recover your account more easily'} />
      {cur?.phoneVerified ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{cur.phone}</Text><Text style={T.small}>{$t("app.screens.AddPhone.verified_to_change_it_enter_a_new_number", "Verified. To change it, enter a new number below — we'll text a code to the new number.")}</Text></Card> : null}
      {waiting ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t("app.screens.AddPhone.request_sent", "Request sent")}</Text><Text style={T.small}>{$t("app.screens.AddPhone.number_in_use", "Another account uses this number. If its owner says yes, you can sign in with it too. We'll tell you in your notifications.")}</Text></Card> : null}
      {!ticket ? (<>
        <PhoneField value={phone} onChange={setPhone} label={cur?.phoneVerified ? 'New mobile number' : 'Mobile number'} autoFocus />
        <Btn title={busy ? 'Sending…' : wait ? `Try again in ${wait}s` : 'Send code by SMS'} icon="send" disabled={busy || wait > 0 || !validPhone(phone)} onPress={send} />
      </>) : (<>
        <Text style={[T.body, { marginBottom: 10 }]}>{$t("app.screens.AddPhone.enter_the_6_digit_code_sent_to", "Enter the 6-digit code sent to")} <Text style={{ fontWeight: '700', color: C.ink }}>{ticket.to}</Text>.</Text>
        {ticket.demoCode ? <Card style={{ marginBottom: 10 }}><Text style={T.small}>{$t("app.screens.AddPhone.demo_mode_sms_isn_t_connected_your_code_", "Demo mode — SMS isn't connected. Your code is")} <Text style={{ fontWeight: '700', letterSpacing: 2, color: C.ink }}>{ticket.demoCode}</Text></Text><Btn small kind="ink" title={$t("app.screens.AddPhone.use", "Use")} style={{ marginTop: 6, alignSelf: 'flex-start' }} onPress={() => { setCode(ticket.demoCode); confirm(ticket.demoCode); }} /></Card> : null}
        <TextInput value={code} onChangeText={t => { const c = t.replace(/\D/g, '').slice(0, 6); setCode(c); if (c.length === 6) confirm(c); }} keyboardType="number-pad" maxLength={6}
          autoComplete={Platform.OS === 'android' ? 'sms-otp' : 'one-time-code'} textContentType="oneTimeCode" accessibilityLabel={$t("app.screens.AddPhone.sms_code", "SMS code")} placeholder="••••••" placeholderTextColor={C.inkSoft}
          style={{ height: 56, paddingVertical: 0, borderRadius: R.md, borderWidth: 1.5, borderColor: C.violet, backgroundColor: C.surface, color: C.ink, fontSize: vfs(24), letterSpacing: 10, textAlign: 'center' }} />
        {Platform.OS === 'android' ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.AddPhone.android_may_offer_to_fill_the_code_from_", "Android may offer to fill the code from the SMS for you.")}</Text> : null}
        <Btn title={busy ? 'Checking…' : 'Verify'} icon="check" disabled={busy || code.length !== 6} style={{ marginTop: S.md }} onPress={() => confirm()} />
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 12 }}>
          <Pressable onPress={() => setTicket(null)} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.AddPhone.change_number", "Change number")}</Text></Pressable>
          <Pressable disabled={wait > 0} onPress={send} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={{ color: wait ? C.inkSoft : C.violet, fontWeight: '700' }}>{wait ? `Resend in ${wait}s` : 'Resend code'}</Text></Pressable>
        </View>
      </>)}
      {fromLogin && !required ? <Btn kind="ghost" title={$t("app.screens.AddPhone.skip_for_now", "Skip for now")} style={{ marginTop: S.lg }} onPress={() => navigation.goBack()} /> : null}
      <Text style={[T.small, { marginTop: S.lg, color: C.inkSoft }]}>{$t("app.screens.AddPhone.your_number_stays_private_it_s_only_used", "Your number stays private: it's only used for sign-in codes and account recovery, never shown on your profile or used for ads.")}</Text>
    </Screen>{toast}</View>
  );
}
