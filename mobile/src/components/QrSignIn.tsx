/** Sign in with a QR code from a phone that is already signed in (features.qrPair). One copy, used by the first page on a computer
 *  (PhoneFirst) and by "Use my other device" (SignIn). The code is shown straight away; nobody has to ask for it. */
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { refusedByServer } from '../lib/retryId';
import { enterQrCode, pollQrPair, startQrPair } from '../lib/sync';
import { Btn, Card } from './UI';

type Ask = { requestId: string; secret: string; qr: string; until: number; state: string };

export function QrSignIn({ onIn, title }: { onIn: (r: any) => void; title?: string }) {
  const [ask, setAsk] = useState<Ask | null>(null); const [err, setErr] = useState(''); const live = useRef(true);
  const start = async () => {
    setErr(''); setAsk(null);
    try { const a = await startQrPair(); if (live.current) setAsk({ requestId: a.requestId, secret: a.secret, qr: a.qr, until: Date.now() + a.expiresIn * 1000, state: 'pending' }); }
    catch (e: any) { if (live.current) setErr(e?.message ?? $t('app.screens.SignIn.qr_failed', 'The code could not be made. Please try again.')); }
  };
  useEffect(() => { live.current = true; start(); return () => { live.current = false; }; }, []);
  useEffect(() => {
    if (!ask || ask.state !== 'pending') return;
    let on = true; const to = (state: string) => setAsk(a => a && { ...a, state });
    const t = setInterval(async () => {
      if (Date.now() > ask.until) return to('expired');
      try { const r: any = await pollQrPair(ask.requestId, ask.secret); if (!on) return;
        if (r.user || r.mfaTicket) { on = false; clearInterval(t); onIn(r); } else if (r.status && r.status !== 'pending') to(r.status);
      } catch (e: any) { if (on && refusedByServer(e)) { setErr(e.message); to('error'); } }      // no internet for a moment: ask again in 3 seconds, until the code runs out
    }, 3000);
    return () => { on = false; clearInterval(t); };
  }, [ask?.requestId, ask?.state]);
  const st = ask?.state;
  return (
    <Card style={{ alignItems: 'center', gap: S.sm, padding: S.lg }}>
      {title ? <Text style={[T.h3, { textAlign: 'center' }]} accessibilityRole="header">{title}</Text> : null}
      {st !== 'code' ? <Text style={[T.small, { textAlign: 'center' }]}>{$t('app.screens.SignIn.qr_steps', 'On your signed-in phone, open LoopVib, choose Scan to join, scan this code and tap Approve.')}</Text> : null}
      {st === 'pending' && ask ? <View style={{ padding: vsp(12), backgroundColor: '#FFFFFF', borderRadius: 16 }} accessible accessibilityLabel={$t('app.screens.SignIn.qr_label', 'Sign-in QR code')}><QRCode value={ask.qr} size={200} color="#0E1838" backgroundColor="#FFFFFF" /></View>
        : !ask && !err ? <View style={{ width: 224, height: 224, borderRadius: 16, backgroundColor: C.line }} /> : null}
      {st === 'code' && ask ? <><Text style={[T.small, { textAlign: 'center' }]}>{$t('app.screens.SignIn.qr_type_code', 'Your phone shows 6 numbers. Type them here.')}</Text>
        <QrCodeStep requestId={ask.requestId} secret={ask.secret} onDone={onIn} onGone={() => setAsk(a => a && { ...a, state: 'expired' })} /></> : null}
      {st === 'denied' || st === 'expired' ? <Text style={[T.small, { textAlign: 'center' }]}>{st === 'denied' ? $t('app.screens.SignIn.qr_denied', 'Denied on your phone.') : $t('app.screens.SignIn.qr_expired', 'This code has expired.')}</Text> : null}
      {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, textAlign: 'center' }]}>{err}</Text> : null}
      {err || (st && st !== 'pending' && st !== 'code') ? <Btn small kind="ghost" title={$t('app.screens.SignIn.new_qr', 'Show a new code')} onPress={start} /> : null}
    </Card>);
}

/** Owner 15 Dec: the 6 numbers from the phone, typed on the computer (qrPairCode). Five wrong tries end it. */
function QrCodeStep({ requestId, secret, onDone, onGone }: { requestId: string; secret: string; onDone: (r: any) => void; onGone: () => void }) {
  const [c, setC] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const go = async () => {
    setBusy(true); setMsg(null);
    try { onDone(await enterQrCode(requestId, secret, c)); }
    catch (e: any) { if (!refusedByServer(e)) setMsg(e.message);      // no internet: the numbers stay, and "try again" is not "expired"
      else if (/not found|expired|again/i.test(e.message || '')) onGone(); else { setMsg(e.message); setC(''); } }
    finally { setBusy(false); }
  };
  return (<View style={{ alignSelf: 'stretch', marginTop: 8 }}>
    <TextInput value={c} onChangeText={t => setC(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} autoFocus
      accessibilityLabel={$t("app.screens.SignIn.qr_code_label", "Code from your phone")} placeholder="••••••" placeholderTextColor={C.inkSoft}
      style={{ height: 56, paddingVertical: 0, borderRadius: 16, borderWidth: 1.5, borderColor: C.line, backgroundColor: C.surface, color: C.ink, fontSize: vfs(24), letterSpacing: 10, textAlign: 'center' }} />
    {msg ? <Text style={[T.small, { marginTop: 6, color: C.danger }]}>{msg}</Text> : null}
    <Btn style={{ marginTop: 8 }} title={busy ? $t("app.screens.SignIn.qr_checking", "Checking…") : $t("app.screens.SignIn.qr_sign_in", "Sign in")} disabled={busy || c.length !== 6} onPress={go} />
  </View>);
}
