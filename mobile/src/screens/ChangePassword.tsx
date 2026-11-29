// Change password (POST /me/password, owner decision 29 Nov). Passwords live only in this screen's state: hidden fields, cleared after
// every attempt and when the screen loses focus. Going to the background clears them too, at once, or after 2 minutes if 2FA may be
// on: that person has to open their authenticator app and come back. Nothing is logged, stored or queued offline.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Text, View, type TextInputProps } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field } from '../components/UI';
import { call, online } from '../lib/api';
import { signOutHere } from '../lib/sync';
import { AWAY_LIMIT_MS, MAX_CODE, MAX_PASSWORD, MIN_PASSWORD, changeFailure, cleanCode, codeLooksComplete, passwordProblem, wipeAfterAway } from '../lib/passwordRules';

const Hidden = (p: TextInputProps & { label: string }) =>
  <Field {...p} secureTextEntry autoCapitalize="none" autoCorrect={false} spellCheck={false} maxLength={MAX_PASSWORD} />;

export function ChangePassword({ navigation }: any) {
  const [cur, setCur] = useState(''); const [a, setA] = useState(''); const [b, setB] = useState(''); const [code, setCode] = useState('');
  const [mfa, setMfa] = useState<boolean | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const [gone, setGone] = useState(false); const sending = useRef(false);
  const clear = useCallback(() => { setCur(''); setA(''); setB(''); setCode(''); }, []);
  useFocusEffect(useCallback(() => clear, [clear]));
  useEffect(() => {
    let left = 0; let timer: ReturnType<typeof setTimeout> | undefined;
    const s = AppState.addEventListener('change', st => {
      if (st === 'background') { left = Date.now(); if (mfa === false) clear(); else timer = setTimeout(clear, AWAY_LIMIT_MS); }
      // timers can be paused in the background, so the time away is checked again on return
      else if (st === 'active' && left) { clearTimeout(timer); if (wipeAfterAway(Date.now() - left, mfa)) clear(); left = 0; }
    });
    return () => { s.remove(); if (timer && left) clear(); clearTimeout(timer); };
  }, [clear, mfa]);
  useEffect(() => { call<{ enabled: boolean }>('GET', '/me/2fa').then(r => setMfa(!!r.enabled)).catch(() => setMfa(null)); }, []);

  const save = async () => {
    if (sending.current) return;
    const bad = passwordProblem(cur, a, b);
    if (bad) return setMsg(bad);
    sending.current = true; setBusy(true); setMsg('');
    const body = { current: cur, new: a, ...(code ? { totp: code } : {}) };
    clear();
    try { await call('POST', '/me/password', body); setGone(true); }
    catch (e: any) { setMsg(changeFailure(e?.status ?? 0, String(e?.message ?? '')).text); }
    finally { sending.current = false; setBusy(false); }
  };
  if (gone) return (
    <Screen><Header title="Password changed" /><Card>
      <Text style={T.body}>Every device was signed out, including this one. Sign in again with your new password.</Text>
      <Btn title="Continue" onPress={() => signOutHere()} style={{ marginTop: S.md }} />
    </Card></Screen>);
  const ready = online() && !busy && !!cur && [...a].length >= MIN_PASSWORD && !!b && (mfa !== true || codeLooksComplete(code)) && (!code || codeLooksComplete(code));
  return (
    <Screen>
      <Header title="Change password" sub={`${MIN_PASSWORD} characters or more`} />
      <Card>
        <Text style={[T.small, { marginBottom: S.md }]}>Changing it signs you out everywhere: your other devices and this one.</Text>
        <Hidden label="Current password" value={cur} onChangeText={setCur} autoComplete="current-password" textContentType="password" />
        <Hidden label="New password" value={a} onChangeText={setA} autoComplete="new-password" textContentType="newPassword" />
        <Hidden label="New password again" value={b} onChangeText={setB} autoComplete="new-password" textContentType="newPassword" />
        {mfa === false ? null : <Field label={mfa ? 'Authenticator or recovery code' : 'Authenticator or recovery code (if you use one)'} value={code} onChangeText={t => setCode(cleanCode(t))}
          autoCapitalize="none" autoCorrect={false} spellCheck={false} autoComplete="one-time-code" textContentType="oneTimeCode" maxLength={MAX_CODE} />}
        {msg ? <View accessibilityLiveRegion="assertive"><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.md }]}>{msg}</Text></View> : null}
        {!online() ? <Text style={[T.small, { marginBottom: S.md }]}>Sign in to change your password.</Text> : null}
        <Btn title={busy ? 'Changing…' : 'Change password'} icon="lock" disabled={!ready} onPress={save} />
        <Btn small kind="ghost" title="Cancel" disabled={busy} onPress={() => { clear(); navigation.goBack(); }} style={{ marginTop: 10 }} />
      </Card>
    </Screen>
  );
}
