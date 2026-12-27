// Change password (owner decision, 29 Nov; features.passwordChange, strict OFF): POST /me/password {current, new, totp?}.
// A change signs every device out, this one too. Passwords stay in this screen's fields only and are cleared after every answer.
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call, useSession } from '../lib/api';
import { signOut } from '../lib/sync';
import { newPasswordNote, passwordReady } from '../lib/passwordRules';

export function ChangePassword({ navigation }: any) {
  const on = useConfig(s => (s.cfg.features as any).passwordChange === true);
  const [cur, setCur] = useState(''); const [pw, setPw] = useState(''); const [again, setAgain] = useState(''); const [code, setCode] = useState('');
  const [mfa, setMfa] = useState<boolean | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [done, setDone] = useState(false);
  useFocusEffect(useCallback(() => { if (on) call<{ enabled: boolean }>('GET', '/me/2fa').then(r => setMfa(r.enabled)).catch(() => setMfa(null)); }, [on]));
  const askCode = mfa !== false;   // unknown: the field is there, and it may stay empty
  const note = newPasswordNote(cur, pw, again);
  const clear = () => { setCur(''); setPw(''); setAgain(''); setCode(''); };
  const leave = async () => { await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] }); };
  const save = async () => {
    setBusy(true); setErr(null);
    try { await call('POST', '/me/password', { current: cur, new: pw, ...(code.trim() ? { totp: code.trim() } : {}) }); clear(); setDone(true); }
    catch (e: any) { clear(); setErr(e?.status ? e.message : "No answer came, so it isn't known whether the password was changed. If you are signed out, sign in with the new one."); }
    finally { setBusy(false); }
  };
  if (!on) return <Screen><Header title={$t("app.screens.ChangePassword.title", "Password")} /><OffNote text={$t("app.screens.ChangePassword.off", "Changing the password here is switched off.")} of={['passwordChange']} /></Screen>;
  if (done) return <Screen><Header title={$t("app.screens.ChangePassword.title", "Password")} /><Card>
    <Text accessibilityRole="alert" style={[T.body, { marginBottom: S.md }]}>{$t("app.screens.ChangePassword.done", "Your password was changed and every device was signed out. Sign in again with the new one.")}</Text>
    <Btn title={$t("app.screens.ChangePassword.sign_in", "Sign in again")} onPress={leave} /></Card></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.ChangePassword.title", "Password")} sub={$t("app.screens.ChangePassword.sub", "Every device is signed out after the change, this one too")} />
      <Card>
        <Field label={$t("app.screens.ChangePassword.current", "Current password")} value={cur} onChangeText={setCur} secureTextEntry autoCapitalize="none" autoCorrect={false} autoComplete="current-password" textContentType="password" maxLength={200} />
        <Field label={$t("app.screens.ChangePassword.new", "New password")} value={pw} onChangeText={setPw} secureTextEntry autoCapitalize="none" autoCorrect={false} autoComplete="new-password" textContentType="newPassword" maxLength={200} />
        <Field label={$t("app.screens.ChangePassword.again", "New password again")} value={again} onChangeText={setAgain} secureTextEntry autoCapitalize="none" autoCorrect={false} autoComplete="new-password" textContentType="newPassword" maxLength={200} />
        {askCode ? <Field label={mfa ? $t("app.screens.ChangePassword.code", "Authenticator or recovery code") : $t("app.screens.ChangePassword.code_if", "Authenticator code, if you use one")} value={code} onChangeText={setCode} autoCapitalize="none" autoCorrect={false} maxLength={24} /> : null}
        {note ? <Text style={[T.small, { marginBottom: 8 }]}>{note}</Text> : null}
        {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
        <Btn title={busy ? 'Checking…' : 'Change password'} disabled={busy || !passwordReady(cur, pw, again, mfa === true, code)} onPress={save} />
      </Card>
    </Screen></View>
  );
}
