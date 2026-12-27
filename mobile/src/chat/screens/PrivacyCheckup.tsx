// Hush privacy checkup (EM-12-059 / Vibe Shield): one pass through the settings that matter, each with its current value
// and a one-tap fix. Reads and writes only the existing APIs (/me/hush-settings, /me/2fa, /me/sessions, /me/blocked).
import { hushSettings, patchHush } from '../hushPrefs';
import { ChatIcon } from '../ChatIcon';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { inTurn, saver } from '../../lib/saver';
import React, { useEffect, useState, useRef } from 'react';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CRow, CToggle, useCToast, ct } from '../ui';
import { CC } from '../theme';
import { call, online } from '../../lib/api';
import { count } from '../../lib/plural';

type Who = 'everyone' | 'friends' | 'nobody';
const WHO: Who[] = ['everyone', 'friends', 'nobody'];
const label = (w: Who) => ({ everyone: 'Everyone', friends: 'Friends', nobody: 'Nobody' })[w];

export function PrivacyCheckup({ navigation }: any) {
  const { toast, show } = useCToast(); const [s, setS] = useState<any>(null); const [mfa, setMfa] = useState<any>(null); const [sess, setSess] = useState<number | null>(null);
  const [blocked, setBlocked] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null);
  // EM-14-006 Vibe Shield (the server's GET /me/shield): when the server has it, show its scored checks for Glow + Hush
  // (same screen, no second checkup); the six local checks below stay as the fallback for older servers.
  const [shield, setShield] = useState<{ score: number; items: { id: string; status: 'ok' | 'warn' | 'risk'; title: string; why: string; action?: { route: string }; dismissed?: boolean }[] } | null>(null);
  useEffect(() => { if (online()) call<any>('GET', '/me/shield').then(setShield).catch(() => setShield(null)); }, []);
  const dismiss = (id: string) => call('POST', '/me/shield/dismiss', { id }).then(() => setShield(x => x && { ...x, items: x.items.map(i => (i.id === id ? { ...i, dismissed: true } : i)) })).catch(e => show(e.message, true));
  const load = () => {
    if (!online()) return setErr('The checkup needs a connection.');
    setErr(null);
    hushSettings<any>().then(r => setS(r.settings)).catch(e => setErr(e.message));
    call<any>('GET', '/me/2fa').then(setMfa).catch(() => {});
    call<any>('GET', '/me/sessions').then(r => setSess((r.sessions ?? r ?? []).length)).catch(() => {});
    call<any[]>('GET', '/me/blocked').then(r => setBlocked(r.length)).catch(() => {});
  };
  usePulled(() => load());
  useEffect(load, []);
  const keep = useRef(inTurn(saver<any>({ set: setS, load: () => hushSettings<any>().then(r => r.settings), fail: e => show(e.message, true) }))).current;
  const set = (k: string, v: any) => keep(() => patchHush<any>({ [k]: v }).then(r => r.settings));
  const step = (n: number, title: string, good: boolean, body: React.ReactNode) => (
    <CCard key={title} style={{ marginBottom: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 6 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{good ? <ChatIcon name="check" size={12} color={CC.teal} /> : null}<Text style={[ct.tiny, { color: good ? CC.teal : CC.coral }]}>{good ? 'LOOKS GOOD' : 'WORTH A LOOK'}</Text></View><Text style={ct.tiny}>{$t("app.chat.screens.PrivacyCheckup.step", "STEP")} {n}</Text>
      </View>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{title}</Text>{body}
    </CCard>);
  if (shield) return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.PrivacyCheckup.privacy_safety_checkup", "Privacy & safety checkup")} sub={`Score ${shield.score}/100 · Glow and Hush`} />
      {[...shield.items].sort((a, b) => ({ risk: 0, warn: 1, ok: 2 }[a.status] - { risk: 0, warn: 1, ok: 2 }[b.status])).filter(i => !i.dismissed || i.status === 'risk').map(i => (
        <CCard key={i.id} style={{ marginBottom: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{i.status === 'ok' ? <ChatIcon name="check" size={12} color={CC.teal} /> : null}<Text style={[ct.tiny, { color: i.status === 'ok' ? CC.teal : CC.coral }]}>{i.status === 'ok' ? 'LOOKS GOOD' : i.status === 'warn' ? 'WORTH A LOOK' : 'FIX THIS'}</Text></View>
          <Text style={[ct.h3, { marginVertical: 4 }]}>{i.title}</Text>
          <Text style={ct.small}>{i.why}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
            {i.action?.route && i.status !== 'ok' ? <CChip label={$t("app.chat.screens.PrivacyCheckup.fix_it", "Fix it")} onPress={() => { try { navigation.navigate(i.action!.route); } catch {} }} /> : null}
            {i.status === 'warn' ? <CChip label={$t("app.chat.screens.PrivacyCheckup.dismiss", "Dismiss")} onPress={() => dismiss(i.id)} /> : null}
          </View>
        </CCard>))}
    </CScreen>{toast}</View>
  );
  if (err) return <CScreen><CHeader title={$t("app.chat.screens.PrivacyCheckup.privacy_checkup", "Privacy checkup")} /><Text style={ct.small}>{err}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></CScreen>;
  if (!s) return <CScreen><CHeader title={$t("app.chat.screens.PrivacyCheckup.privacy_checkup", "Privacy checkup")} /><Text style={ct.small}>{$t("app.chat.screens.PrivacyCheckup.loading", "Loading…")}</Text></CScreen>;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={$t("app.chat.screens.PrivacyCheckup.privacy_checkup", "Privacy checkup")} sub={$t("app.chat.screens.PrivacyCheckup.six_quick_checks_for_hush", "Six quick checks for Hush")} />
      {step(1, 'Who can call you', s.whoCanCall !== 'everyone', <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{WHO.map(w => <CChip key={w} label={label(w)} active={s.whoCanCall === w} onPress={() => set('whoCanCall', w)} />)}</View>)}
      {step(2, 'Who sees your profile photo', s.photoVisibility !== 'everyone', <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{WHO.map(w => <CChip key={w} label={label(w)} active={s.photoVisibility === w} onPress={() => set('photoVisibility', w)} />)}</View>)}
      {step(3, 'Typing indicator', true, <CToggle label={$t("app.chat.screens.PrivacyCheckup.show_when_i_m_typing", "Show when I'm typing")} value={!!s.typingVisible} onChange={v => set('typingVisible', v)} />)}
      {step(4, 'Two-step verification', !!mfa?.enabled, <CRow icon="shield" title={mfa?.enabled ? 'On' : 'Off — anyone with your code could sign in'} sub={mfa?.enabled ? `${mfa.recoveryCodesLeft} recovery codes left` : 'Add an authenticator app'} onPress={() => navigation.navigate('TwoFactor')} />)}
      {step(5, 'Signed-in devices', (sess ?? 0) <= 2, <CRow icon="key" title={sess == null ? 'Checking…' : `${count(sess, $t("app.chat.screens.PrivacyCheckup.device_one", "device"), $t("app.chat.screens.PrivacyCheckup.device_other", "devices"))} signed in`} sub={$t("app.chat.screens.PrivacyCheckup.sign_out_any_you_don_t_recognise", "Sign out any you don't recognise")} onPress={() => navigation.navigate('Devices')} />)}
      {step(6, 'Blocked people', true, <CRow icon="close" title={blocked == null ? 'Checking…' : `${blocked} blocked`} sub={$t("app.chat.screens.PrivacyCheckup.review_who_can_t_reach_you", "Review who can't reach you")} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} />)}
      <Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.screens.PrivacyCheckup.chat_lock_vault_and_message_privacy_are_", "Chat lock, Vault and message privacy are in Hush settings → Privacy and Security.")}</Text>
    </CScreen>{toast}</View>
  );
}
