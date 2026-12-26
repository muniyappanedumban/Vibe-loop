// Login safety screens: Security center, Two-factor (authenticator + recovery codes), Devices, Account activity.
// All data comes from the server (/me/2fa, /me/sessions, /me/security-events); admin switches live in app-config.security.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { vfs, vsp } from '../theme/tokens';
import { QuickHideRow } from '../lib/quickHide';
import { EmptyArt } from '../components/EmptyArt';
import { skylineOn } from '../theme/skylineTheme';
import { noGreen, noGreenSoft } from '../theme/skylineTheme';
import { useSkyline } from '../theme/skylineHooks';
import { Mo } from '../lib/motionKit';
import { Ev, Leaving, useLeave } from '../lib/motionEvent';
import { usePulled } from '../lib/usePulled';
import { t as $t, useSwitch } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, Linking, ActivityIndicator, Platform } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import * as Clipboard from 'expo-clipboard';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Section, Btn, Field, ToggleRow, LoadError, useToast, Tag, Chip } from '../components/UI';
import { call, useSession } from '../lib/api';
import { Fx, useMotion } from '../lib/motion';
import { signOut } from '../lib/sync';
import { useConfig } from '../lib/config';
import { ago } from '../lib/util';
import { useAppPin } from '../lib/appPin';
import { usePhoneAccounts } from '../lib/phoneKeys';
import { confirmDevice, myDevices, MyDevice } from '../chat/e2ee';

type Sec = { twoFactor?: boolean; newDeviceAlerts?: boolean; sessionList?: boolean };
const useSec = (): Sec => useConfig(s => (s.cfg as any).security) ?? { twoFactor: true, newDeviceAlerts: true, sessionList: true };

/** Load once on focus; returns [data, error, reload]. */
function useLoad<X>(path: string): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Loading = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Security.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ListLoading style={{ marginTop: 30 }} />;

export function SecurityCenter({ navigation }: any) {
  const moTick = useMotion('both.r132_settings_security_tick'); const moEnter = useMotion('both.r132_screen_login_security_enter');   // R132 (OFF until the admin)
  const sky = useSkyline('glow');
  const sec = useSec(); const [mfa, mfaErr] = useLoad<{ enabled: boolean; recoveryCodesLeft: number; available: boolean }>('/me/2fa'); const pwOn = useConfig(s => (s.cfg.features as any).passwordChange === true); const keysOn = useConfig(s => (s.cfg.features as any).passkeys === true);
  const pinOn = useConfig(s => (s.cfg.features as any).duressPin === true), hasPin = useAppPin(s => !!s.pins); const shared = usePhoneAccounts();
  const rootOn = useConfig(s => (s.cfg.features as any).rootedWarning === true); const [rooted, setRooted] = React.useState<boolean | null>(null);      // L1528
  React.useEffect(() => { if (rootOn) require('../lib/rootCheck').rootedNow().then(setRooted).catch(() => setRooted(null)); }, [rootOn]);
  return (
    <Screen>
      <Fx on={moEnter} kind="rise"><Header title={$t("app.screens.Security.login_security", "Login & security")} sub={$t("app.screens.Security.keep_your_id_yours", "Keep your @ID yours")} /></Fx>
      {rootOn && rooted ? <Card style={{ marginBottom: 12 }}><Row icon="shield" title={$t("app.screens.Security.rooted_title", "This phone looks rooted or jailbroken")} sub={$t("app.screens.Security.rooted_sub", "Apps on it can read more than usual. Keep two-factor sign-in on and avoid unknown apps.")} /></Card> : null}
      <Card>
        {sec.twoFactor !== false || mfa?.enabled ? <Row icon="lock" title={$t("app.screens.Security.two_factor_sign_in", "Two-factor sign-in")} sub={mfa ? (mfa.enabled ? `On · ${mfa.recoveryCodesLeft} recovery codes left` : 'Off · add an authenticator app') : mfaErr ?? '…'}
          right={mfa ? <Fx on={moTick} kind="pop" changesOnly trigger={mfa.enabled}><Tag label={sky ? (mfa.enabled ? 'On' : 'Off') : mfa.enabled ? 'ON' : 'OFF'} color={mfa.enabled ? noGreen('#0D795C') : C.inkSoft} bg={mfa.enabled ? noGreenSoft(C.mintSoft) : C.line} /></Fx> : undefined} onPress={() => navigation.navigate('TwoFactor')} /> : null}
        {sec.sessionList !== false ? <Row icon="layers" title={$t("app.screens.Security.your_devices", "Your devices")} sub={$t("app.screens.Security.see_where_you_re_signed_in_and_sign_devi", "See where you're signed in and sign devices out")} onPress={() => navigation.navigate('Devices')} /> : null}
        <Row icon="clock" title={$t("app.screens.Security.account_activity", "Account activity")} sub={$t("app.screens.Security.sign_ins_new_devices_and_security_change", "Sign-ins, new devices and security changes")} onPress={() => navigation.navigate('AccountActivity')} />
        <Row icon="link" title={$t("app.screens.Security.sign_in_email", "Sign-in email")} sub={$t("app.screens.Security.change_the_email_you_sign_in_with_codes_", "Change the email you sign in with (codes to old + new inbox)")} onPress={() => navigation.navigate('ChangeEmail')} />
        {pwOn ? <Row icon="lock" title={$t("app.screens.Security.password", "Password")} sub={$t("app.screens.Security.change_password", "Change the password you sign in with")} onPress={() => navigation.navigate('ChangePassword')} /> : null}
        {keysOn ? <Row icon="lock" title={$t("app.screens.Passkeys.title", "Passkeys")} sub={$t("app.screens.Passkeys.sub", "Sign in with your device's own lock instead of a code")} onPress={() => navigation.navigate('Passkeys')} /> : null}
        {Platform.OS !== 'web' && (pinOn || hasPin) ? <Row icon="lock" title={$t("app.screens.AppPin.title", "App PIN")} sub={$t("app.screens.AppPin.sub", "Open LoopVib with a PIN of its own instead of your phone's unlock")} onPress={() => navigation.navigate('AppPin')} /> : null}
        <QuickHideRow />
        <Row icon="chat" title={$t("app.screens.Security.phone_number", "Phone number")} sub={$t("app.screens.Security.add_or_change_the_mobile_number_you_sign", "Add or change the mobile number you sign in with (code by SMS to the new number)")} onPress={() => navigation.navigate('AddPhone')} />
        {shared ? <Row icon="user" title={$t("app.screens.PhoneAccounts.title", "Accounts on your number")} sub={$t("app.screens.PhoneAccounts.row", "Who can sign in with your mobile number")} onPress={() => navigation.navigate('PhoneAccounts')} /> : null}
        <Row icon="shield" title={$t("app.screens.Security.sign_in_another_device", "Sign in another device")} sub={$t("app.screens.Security.show_a_6_digit_code_or_approve_a_sign_in", "Show a 6-digit code, or approve a sign-in request — no SMS or email needed")} onPress={() => navigation.navigate('DeviceCode')} />
      </Card>
      <TwoStepPin />
      <Section title={$t("app.screens.Security.privacy_standing", "Privacy & standing")}>
        <Card>
          <Row icon="flag" title={$t("app.screens.Security.account_standing", "Account standing")} sub={$t("app.screens.Security.removed_content_limits_and_your_appeals", "Removed content, limits and your appeals")} onPress={() => navigation.navigate('AccountStanding')} />
          <Row icon="download" title={$t("app.screens.Security.download_my_data", "Download my data")} sub={$t("app.screens.Security.a_copy_of_everything_we_keep_about_you", "A copy of everything we keep about you")} onPress={() => navigation.navigate('MyData')} />
          <Row icon="close" tint={C.danger} title={$t("app.screens.Security.delete_account", "Delete account")} sub={$t("app.screens.Security.signed_out_and_hidden_now_erased_later_y", "Signed out and hidden now, erased later; you can cancel")} onPress={() => navigation.navigate('DeleteAccount')} />
        </Card>
      </Section>
      {sec.newDeviceAlerts !== false ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Security.you_ll_get_a_notification_whenever_your_", "You'll get a notification whenever your account signs in on a new device.")}</Text> : null}
    </Screen>
  );
}

export function TwoFactor({ navigation }: any) {
  const { toast, show } = useToast();
  const [st, err, reload] = useLoad<{ enabled: boolean; recoveryCodesLeft: number; available: boolean }>('/me/2fa');
  const [setup, setSetup] = useState<{ secret: string; otpauth: string } | null>(null);
  const [code, setCode] = useState(''); const [codes, setCodes] = useState<string[] | null>(null); const [busy, setBusy] = useState(false); const [justOn, setJustOn] = useState(false);
  const run = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const start = () => run(async () => { setSetup(await call('POST', '/me/2fa/setup')); setCode(''); });
  const enable = () => run(async () => { const r = await call<any>('POST', '/me/2fa/enable', { code: code.trim() }); setCodes(r.recoveryCodes); setJustOn(true); setSetup(null); setCode(''); reload(); show($t('app.screens.Security.two_factor_is_on', 'Two-factor is on')); });
  const disable = () => run(async () => { await call('POST', '/me/2fa/disable', { code: code.trim() }); setCode(''); setCodes(null); reload(); show($t('app.screens.Security.two_factor_is_off', 'Two-factor is off')); });
  const newCodes = () => run(async () => { const r = await call<any>('POST', '/me/2fa/recovery-codes', { code: code.trim() }); setCodes(r.recoveryCodes); setCode(''); reload(); });
  const copy = async (t: string, what: string) => { await Clipboard.setStringAsync(t); show(`${what} copied`); };

  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Security.two_factor_sign_in", "Two-factor sign-in")} sub={$t("app.screens.Security.a_code_from_your_authenticator_app_every", "A code from your authenticator app, every new sign-in")} />
        {!st ? <Loading err={err} retry={reload} /> : codes ? (
          <Card>
            <Text style={T.h3}>{$t("app.screens.Security.save_your_recovery_codes", "Save your recovery codes")}</Text>
            <Text style={[T.small, { marginVertical: 8 }]}>{$t("app.screens.Security.each_code_works_once_if_you_lose_your_ph", "Each code works once if you lose your phone. Keep them somewhere safe — we only show them now.")}</Text>
            {codes.map(c => <Text key={c} selectable style={{ fontFamily: 'monospace', fontSize: vfs(16), fontWeight: '700', color: C.ink, paddingVertical: vsp(3) }}>{c}</Text>)}
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 12 }}>
              <Btn small kind="ghost" icon="copy" title={$t("app.screens.Security.copy_all", "Copy all")} onPress={() => copy(codes.join('\n'), 'Recovery codes')} style={{ flex: 1 }} />
              <Btn small kind="ink" title={$t("app.screens.Security.i_saved_them", "I saved them")} onPress={() => setCodes(null)} style={{ flex: 1 }} />
            </View>
          </Card>
        ) : st.enabled ? (<>
          <Ev motionKey="hush.r72_hush_safety_privacy_two_step_enabled_shield" kind="rise" when={justOn}><Card><Row icon="check" tint={noGreen("#0D795C")} title={$t("app.screens.Security.two_factor_is_on", "Two-factor is on")} sub={`${st.recoveryCodesLeft} of 10 recovery codes left`} /></Card></Ev>
          <Section title={$t("app.screens.Security.change_it", "Change it")}>
            <Card>
              <Field label={$t("app.screens.Security.current_authenticator_or_recovery_code", "Current authenticator or recovery code")} value={code} onChangeText={setCode} autoCapitalize="none" placeholder="123456" />
              <View style={{ flexDirection: 'row', gap: 8 }}>
                <Btn small kind="ghost" title={$t("app.screens.Security.new_recovery_codes", "New recovery codes")} disabled={busy || code.length < 6} onPress={newCodes} style={{ flex: 1 }} />
                <Btn small kind="danger" title={$t("app.screens.Security.turn_off", "Turn off")} disabled={busy || code.length < 6} onPress={disable} style={{ flex: 1 }} />
              </View>
            </Card>
          </Section>
        </>) : !st.available ? (
          <Card><Text style={T.body}>{$t("app.screens.Security.two_factor_sign_in_isn_t_available_right", "Two-factor sign-in isn't available right now.")}</Text></Card>
        ) : !setup ? (
          <Card>
            <Text style={T.h3}>{$t("app.screens.Security.protect_your_id", "Protect your @ID")}</Text>
            <Text style={[T.small, { marginVertical: 8 }]}>{$t("app.screens.Security.after_your_email_code_you_ll_also_enter_", "After your email code, you'll also enter a 6-digit code from an authenticator app (Google Authenticator, Microsoft Authenticator, 1Password, Authy…).")}</Text>
            <Btn title={busy ? 'Starting…' : 'Set up two-factor'} icon="lock" disabled={busy} onPress={start} />
          </Card>
        ) : (
          <Card>
            <Text style={T.h3}>1 · Add LoopVib to your authenticator</Text>
            <Btn small kind="ghost" title={$t("app.screens.Security.open_authenticator_app", "Open authenticator app")} onPress={() => Linking.openURL(setup.otpauth).catch(() => show($t('app.screens.Security.no_authenticator_app_found_cop', 'No authenticator app found — copy the key instead'), 'err'))} style={{ marginTop: 8 }} />
            <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.Security.or_enter_this_key_by_hand", "Or enter this key by hand:")}</Text>
            <Text selectable style={{ fontFamily: 'monospace', fontSize: vfs(15), fontWeight: '700', color: C.ink, marginVertical: 6 }}>{setup.secret.replace(/(.{4})/g, '$1 ').trim()}</Text>
            <Btn small kind="ghost" icon="copy" title={$t("app.screens.Security.copy_key", "Copy key")} onPress={() => copy(setup.secret, 'Key')} />
            <Text style={[T.h3, { marginTop: S.lg }]}>2 · Enter the 6-digit code it shows</Text>
            <Field value={code} onChangeText={t => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" placeholder="123456" />
            <View accessible={false} importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', gap: 8, marginBottom: S.sm }}>{[0, 1, 2, 3, 4, 5].map(i => <Ev key={i} motionKey="hush.r72_hush_safety_privacy_code_digits_fill" kind="pop" when={i === code.length - 1} trigger={code.length}><View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: i < code.length ? C.violet : C.line }} /></Ev>)}</View>
            <Btn title={busy ? 'Checking…' : 'Turn on'} icon="check" disabled={busy || code.length !== 6} onPress={enable} />
          </Card>
        )}
      </Screen>
      {toast}
    </View>
  );
}

type Ses = { id: string; device: string; ip: string; createdAt: number; lastSeen: number; current: boolean; /** only while trusting a device is offered */ trusted?: boolean };
export function Devices({ navigation }: any) {
  const { going, leave } = useLeave('hush.r72_hush_safety_privacy_device_logged_out_fade');   // R72 (OFF): another device's row fades after its sign-out
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ items: Ses[] }>('/me/sessions'); const [busy, setBusy] = useState(false);
  const handoffOn = useConfig(s => (s.cfg.features as any).deviceHandoff === true);   // owner 12 Dec (e) (OFF)
  const namesOn = useConfig(s => (s.cfg.features as any).deviceNames === true); const [naming, setNaming] = useState<{ id: string; name: string } | null>(null);   // R163 (OFF until the admin)
  const rename = async () => {
    if (!naming) return; setBusy(true);
    try { await call('PUT', `/me/sessions/${naming.id}/name`, { name: naming.name }); setNaming(null); show($t("app.screens.Security.device_renamed", "Name saved")); reload(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const out = async (s: Ses) => {
    setBusy(true);
    try { await call('DELETE', `/me/sessions/${s.id}`); if (s.current) { await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] }); return; } show($t('app.screens.Security.signed_out_one', 'Signed out {device}').replace('{device}', () => s.device)); reload(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const trust = async (s: Ses) => { setBusy(true); try { await call('PUT', `/me/sessions/${s.id}/trust`, { trusted: !s.trusted }); show(s.trusted ? $t("app.screens.Security.not_trusted_now", "No longer trusted") : $t("app.screens.Security.trusted_now", "Trusted: it stays signed in when you sign out the others")); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const strangers = async () => { setBusy(true); try { const r = await call<{ revoked: number }>('POST', '/me/sessions/revoke-untrusted'); show($t("app.screens.Security.strangers_out", "Signed out: {n}").replace('{n}', String(r.revoked))); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const others = async () => { setBusy(true); try { const r = await call<any>('POST', '/me/sessions/revoke-others'); show($t("app.screens.Security.strangers_out", "Signed out: {n}").replace('{n}', String(r.revoked))); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Security.your_devices", "Your devices")} sub={$t("app.screens.Security.where_your_id_is_signed_in", "Where your @ID is signed in")} />
        {handoffOn ? <Btn kind="ghost" icon="send" title={$t("app.screens.Security.send_to_my_devices", "Send text or a file to my devices")} onPress={() => navigation.navigate('SendToDevices')} /> : null}
        {!d ? <Loading err={err} retry={reload} /> : (<>
          <Card>
            {d.items.map(s => <Leaving key={s.id} going={going.has(s.id)}><Row icon={s.current ? 'check' : 'layers'} tint={s.current ? noGreen('#0D795C') : C.violet} title={s.device} sub={[s.current ? $t("app.screens.Security.this_one", "this device") : '', $t('app.screens.Security.last_active', 'active {when}').replace('{when}', ago(s.lastSeen)), $t('app.screens.Security.since', 'signed in {when}').replace('{when}', ago(s.createdAt)), s.ip ?? ''].filter(Boolean).join(' · ')}
              right={<View style={{ flexDirection: skylineOn() && namesOn ? 'column' : 'row', gap: 6 }}>{namesOn ? <Btn small kind="ghost" title={$t("app.screens.Security.rename_device", "Name")} disabled={busy} onPress={() => setNaming({ id: s.id, name: s.device })} /> : null}<Btn small kind={s.current ? 'ghost' : 'danger'} title={$t("app.screens.Security.sign_out", "Sign out")} disabled={busy} onPress={() => { if (going.has(s.id)) return; if (s.current) out(s); else leave(s.id, () => out(s)); }} /></View>} /></Leaving>)}
            {!d.items.length ? <><EmptyArt k="both.r132_screen_login_security_empty_art" icon="lock" /><Text style={T.small}>{$t("app.screens.Security.no_active_devices", "No active devices.")}</Text></> : null}
          </Card>
          {naming ? <Card style={{ marginTop: S.md }}>
            <Field label={$t("app.screens.Security.device_name", "Device name (only you see it)")} value={naming.name} maxLength={60} onChangeText={t => setNaming({ ...naming, name: t })} />
            <View style={{ flexDirection: 'row', gap: 8 }}><Btn title={$t("app.screens.Security.save", "Save")} disabled={busy || !naming.name.trim()} onPress={rename} /><Btn kind="ghost" title={$t("app.screens.Security.cancel", "Cancel")} onPress={() => setNaming(null)} /></View>
          </Card> : null}
          {d.items.some(s => s.trusted !== undefined) ? <Card style={{ marginTop: S.md }}>
            <Text style={T.small}>{$t("app.screens.Security.trust_what", "Trust the devices you use every day. Then you can sign out all the others with one tap.")}</Text>
            {d.items.filter(s => s.trusted !== undefined).map(s => <ToggleRow key={s.id} label={s.current ? `${s.device} · ${$t("app.screens.Security.this_one", "this device")}` : s.device} value={!!s.trusted} onChange={() => { if (!busy) trust(s); }} />)}
            {d.items.some(s => !s.current && !s.trusted) ? <Btn small kind="danger" disabled={busy} title={$t("app.screens.Security.sign_out_strangers", "Sign out devices I don't trust")} onPress={strangers} style={{ marginTop: S.sm }} /> : null}
          </Card> : null}
          {d.items.filter(s => !s.current).length ? <Btn kind="danger" title={$t("app.screens.Security.sign_out_all_other_devices", "Sign out all other devices")} disabled={busy} onPress={others} style={{ marginTop: S.md }} /> : null}
          <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Security.don_t_recognise_a_device_sign_it_out_the", "Don't recognise a device? Sign it out, then turn on two-factor sign-in.")}</Text>
        </>)}
        <DeviceCheck />
      </Screen>
      {toast}
    </View>
  );
}

/** R164 (features.e2eeDeviceCheck, OFF): a new device reads encrypted chats only once one of yours that is already confirmed says it is yours.
 *  Compare the code on both screens first: it is that device's own key. */
function DeviceCheck() {
  const on = useConfig(s => (s.cfg.features as any).e2eeDeviceCheck === true); const { toast, show } = useToast();
  const [list, setList] = useState<MyDevice[] | null>(null); const [busy, setBusy] = useState(false); const [no, setNo] = useState<string | null>(null);
  const load = useCallback(() => { if (!on) return; setNo(null); myDevices().then(setList).catch((e: any) => { setList(null); setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); }, [on]);
  useFocusEffect(load);
  if (on && no) return <Section title={$t("app.screens.Security.encrypted_chats_devices", "Encrypted chats on your devices")}><LoadError msg={no} onRetry={load} /></Section>;
  if (!on || !list) return null;
  const self = list.find(d => d.me); const waiting = list.filter(d => !d.trusted && !d.me);
  const ok = async (d: MyDevice) => { setBusy(true); try { await confirmDevice(d); show($t("app.screens.Security.device_confirmed", "Confirmed: it can read your encrypted chats now")); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <Section title={$t("app.screens.Security.encrypted_chats_devices", "Encrypted chats on your devices")}>
      <Card>
        {self ? <Text style={T.small}>{$t("app.screens.Security.this_device_code", "This device's code")}: <Text style={{ fontWeight: '800', color: C.ink }}>{self.code}</Text>{self.trusted ? '' : ' · ' + $t("app.screens.Security.waiting_for_confirmation", "waiting: confirm it from one of your other devices")}</Text> : null}
        {self?.trusted ? waiting.map(d => <Row key={d.deviceId} icon="lock" title={d.code} sub={$t("app.screens.Security.confirm_only_if_same", "Confirm only if your new device shows this same code: compare all six groups")}
          right={<Btn small title={$t("app.screens.Security.confirm", "Confirm")} disabled={busy} onPress={() => ok(d)} />} />) : null}
        {self?.trusted && !waiting.length ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Security.all_devices_confirmed", "All your devices are confirmed.")}</Text> : null}
      </Card>
      {toast}
    </Section>
  );
}

const EV: Record<string, { label: string; icon: any; tint: string }> = {
  sign_in: { label: 'Signed in', icon: 'user', tint: C.violet }, new_device: { label: 'New device', icon: 'flag', tint: C.tangerine },
  mfa_failed: { label: 'Wrong two-factor code', icon: 'flag', tint: C.danger }, recovery_code_used: { label: 'Recovery code used', icon: 'lock', tint: C.tangerine },
  '2fa_on': { label: 'Two-factor turned on', icon: 'lock', tint: noGreen('#0D795C') }, '2fa_off': { label: 'Two-factor turned off', icon: 'lock', tint: C.danger },
  '2fa_reset_by_staff': { label: 'Two-factor reset by support', icon: 'lock', tint: C.danger }, recovery_codes_new: { label: 'New recovery codes', icon: 'lock', tint: C.violet },
  session_revoked: { label: 'Device signed out', icon: 'layers', tint: C.inkSoft }, sessions_revoked: { label: 'Devices signed out', icon: 'layers', tint: C.inkSoft },
  profile_change: { label: 'Profile changed', icon: 'user', tint: C.violet }, settings_change: { label: 'Settings changed', icon: 'layers', tint: C.violet },      // UX gap 14 (activityChanges, OFF)
};
/** UX gap 14: what changed, in words (the server sends words only, never the values). */
const CHANGE = (w: string): string => ({ name: $t('app.screens.Security.ch_name', 'name'), bio: $t('app.screens.Security.ch_bio', 'bio'), photo: $t('app.screens.Security.ch_photo', 'photo'), cover: $t('app.screens.Security.ch_cover', 'cover'),
  links: $t('app.screens.Security.ch_links', 'links'), place: $t('app.screens.Security.ch_place', 'place'), privacy: $t('app.screens.Security.ch_privacy', 'privacy'), notifications: $t('app.screens.Security.ch_notifications', 'notifications'),
  language: $t('app.screens.Security.ch_language', 'language'), other: $t('app.screens.Security.ch_other', 'other settings') } as Record<string, string>)[w] ?? w;
const isChange = (k: string) => k === 'profile_change' || k === 'settings_change';
export function AccountActivity() {
  const [d, err, reload] = useLoad<{ items: { id: number; at: number; kind: string; detail: string; ip: string }[] }>('/me/security-events');
  const changesOn = useSwitch('activityChanges'); const [only, setOnly] = useState<'all' | 'signin' | 'change'>('all');
  const shown = (d?.items ?? []).filter(e => !changesOn || only === 'all' || (only === 'change' ? isChange(e.kind) : !isChange(e.kind)));
  const sky = useSkyline('glow');   // Skyline ON: the warm tint is a Skyline warm tone (the old tangerine went dark on the navy tile)
  const tintOf = (t: string) => (sky ? (t === C.tangerine ? sky.c.warm[0] : t === C.inkSoft ? sky.c.inkSoft : t === C.danger ? sky.c.danger : t === C.violet ? sky.c.accent : t) : t);
  return (
    <Screen>
      <Header title={$t("app.screens.Security.account_activity", "Account activity")} sub={changesOn ? $t('app.screens.Security.activity_sub_changes', 'Sign-ins and changes to your account') : $t("app.screens.Security.last_50_security_events", "Last 50 security events")} />
      {changesOn ? <View style={{ flexDirection: 'row', gap: 8, marginBottom: S.sm }}>{([['all', $t('app.screens.Security.f_all', 'All')], ['signin', $t('app.screens.Security.f_signin', 'Sign-ins and safety')], ['change', $t('app.screens.Security.f_change', 'Changes')]] as const).map(([k, l]) => <Chip key={k} label={l} active={only === k} onPress={() => setOnly(k)} />)}</View> : null}
      {!d ? <Loading err={err} retry={reload} /> : (
        <Card>
          <Mo motionKey="both.r72_shared_activity_timeline_dots">{shown.map(e => { const k = EV[e.kind] ?? { label: e.kind, icon: 'clock', tint: C.inkSoft }; const what = isChange(e.kind) ? e.detail.split(',').filter(Boolean).map(CHANGE).join(', ') : e.detail; return <Row key={e.id} icon={k.icon} tint={tintOf(k.tint)} title={e.kind === 'profile_change' ? $t('app.screens.Security.ev_profile_change', 'Profile changed') : e.kind === 'settings_change' ? $t('app.screens.Security.ev_settings_change', 'Settings changed') : k.label} sub={[what, e.ip, ago(e.at)].filter(Boolean).join(' · ')} />; })}</Mo>
          {!shown.length ? <Text style={T.small}>{$t("app.screens.Security.nothing_yet", "Nothing yet.")}</Text> : null}
        </Card>)}
    </Screen>
  );
}


/** R163 two-step PIN (features.twoStepPin, OFF): six digits asked after the password on a new sign-in. Setting and removing need the password. */
function TwoStepPin() {
  const { toast, show } = useToast(); const [st, noSt, reload] = useLoad<{ available: boolean; on: boolean }>('/me/two-step-pin'); const offered = useConfig(c => (c.cfg.features as any).twoStepPin === true);
  const [pin, setPin] = useState(''); const [pw, setPw] = useState(''); const [busy, setBusy] = useState(false); const [codes, setCodes] = useState<string[] | null>(null);
  if (!st && noSt && offered) return <Section title={$t("app.screens.Security.two_step_pin", "Two-step PIN")}><Loading err={noSt} retry={reload} /></Section>;
  if (!st || (!st.available && !st.on)) return null;
  const go = async (method: 'PUT' | 'DELETE') => {
    setBusy(true);
    try { const r = await call<any>(method, '/me/two-step-pin', method === 'PUT' ? { pin, password: pw } : { password: pw }); if (r?.recoveryCodes) setCodes(r.recoveryCodes); setPin(''); setPw(''); show(method === 'PUT' ? $t("app.screens.Security.pin_on", "Two-step PIN is on") : $t("app.screens.Security.pin_off", "Two-step PIN is off")); reload(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <Section title={$t("app.screens.Security.two_step_pin", "Two-step PIN")}>
      <Card>
        {codes ? <View style={{ marginBottom: 8 }}><Text style={T.h3}>{$t("app.screens.Security.pin_recovery_codes", "Recovery codes: write them down now")}</Text><Text style={[T.body, { fontWeight: '700' }]}>{codes.join('   ')}</Text><Text style={T.small}>{$t("app.screens.Security.pin_recovery_why", "Shown only once. If you forget your PIN, one of these lets you sign in.")}</Text></View> : null}
        <Text style={T.small}>{st.on ? $t("app.screens.Security.pin_on_sub", "On: a new sign-in asks for your six-digit PIN after your password.") : $t("app.screens.Security.pin_off_sub", "Add a six-digit PIN that a new sign-in asks for after your password.")}</Text>
        {st.available ? <Field label={st.on ? $t("app.screens.Security.new_pin", "New PIN (6 digits)") : $t("app.screens.Security.pin", "PIN (6 digits)")} value={pin} keyboardType="number-pad" secureTextEntry maxLength={6} onChangeText={t => setPin(t.replace(/\D/g, ''))} /> : null}
        <Field label={$t("app.screens.Security.your_password", "Your password")} value={pw} secureTextEntry onChangeText={setPw} />
        <View style={{ flexDirection: 'row', gap: 8 }}>
          {st.available ? <Btn title={$t("app.screens.Security.save_pin", "Save PIN")} disabled={busy || pin.length !== 6 || !pw} onPress={() => go('PUT')} /> : null}
          {st.on ? <Btn kind="danger" title={$t("app.screens.Security.remove_pin", "Remove PIN")} disabled={busy || !pw} onPress={() => go('DELETE')} /> : null}
        </View>
      </Card>
      {toast}
    </Section>
  );
}
