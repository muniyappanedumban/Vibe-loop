// Account mode (server lane #254, GET/PUT /me/account-mode): General / Professional / Organisation, which app you use
// (Hush, Glow or both — asked only until chosen), personal vs work context, and per-context notification scopes.
// Raising privilege with an old sign-in returns 401 → ask for the password or authenticator code and resend.
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState, useRef } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Row, Section, ToggleRow, Field, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { MultiIdentity } from './MultiIdentity';

type Scope = { push: boolean; email: boolean; quietHours?: string | null };
type AM = { mode: 'general' | 'professional' | 'organisation'; platform: 'hush' | 'glow' | 'both' | null; chosen: boolean; context: 'personal' | 'work';
  notifications: { personal: Scope; work: Scope }; available: Record<string, { ok: boolean; reason?: string }> };
const MODES: { id: AM['mode']; title: string; sub: string }[] = [
  { id: 'general', title: 'General', sub: 'Your everyday account' },
  { id: 'professional', title: 'Professional', sub: 'Creator and business tools, a work context with its own notifications' },
  { id: 'organisation', title: 'Organisation', sub: 'For people with a seat in a verified organisation' },
];

export function AccountMode({ navigation }: any) {
  const ads = useConfig(c => (c.cfg.features as any).adsManager === true); const multi = useConfig(c => (c.cfg.features as any).multiIdentity === true); const { toast, show } = useToast(); const [am, setAm] = useState<AM | null>(null); const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [confirm, setConfirm] = useState<Record<string, unknown> | null>(null); const [secret, setSecret] = useState('');
  const load = () => { if (!online()) { setErr('Sign in to change your account mode.'); return; } setErr(null); call<AM>('GET', '/me/account-mode').then(setAm).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  const sending = useRef(false);
  const save = async (body: Record<string, unknown>) => {
    if (sending.current) return; sending.current = true; setBusy(true);   // each save is built from the answer to the one before
    try { setAm(await call<AM>('PUT', '/me/account-mode', body)); setConfirm(null); setSecret(''); show($t('app.screens.AccountMode.saved', 'Saved')); }
    catch (e: any) {
      if (e?.status === 401) setConfirm(body);
      else show(e.message, 'err');
    } finally { sending.current = false; setBusy(false); }
  };
  const confirmSend = () => { if (!confirm) return; const s = secret.trim(); save({ ...confirm, ...(/^\d{6}$/.test(s) ? { totp: s } : { password: s }) }); };
  const setScope = (ctx: 'personal' | 'work', k: 'push' | 'email', v: boolean) => am && save({ notifications: { ...am.notifications, [ctx]: { ...am.notifications[ctx], [k]: v } } });
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.AccountMode.account_mode", "Account mode")} sub={$t("app.screens.AccountMode.how_you_use_vibeloop", "How you use LoopVib")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !am ? <SkeletonCard media={false} /> : (<>
        {!am.chosen ? <Section title={$t("app.screens.AccountMode.which_app_do_you_want", "Which app do you want?")}><Card>
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.AccountMode.you_can_switch_between_hush_and_glow_any", "You can switch between Hush and Glow any time.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(['hush', 'glow', 'both'] as const).map(p => <Chip key={p} label={p === 'both' ? 'Both' : p === 'hush' ? 'Hush' : 'Glow'} active={am.platform === p} onPress={() => save({ platform: p })} />)}</View>
        </Card></Section> : null}
        <Section title={$t("app.screens.AccountMode.mode", "Mode")}>{MODES.map(m => { const a = am.available[m.id] ?? { ok: m.id === 'general' }; const on = am.mode === m.id; return (
          <Card key={m.id} style={{ marginBottom: 8, borderWidth: 2, borderColor: on ? C.violet : 'transparent', opacity: a.ok || on ? 1 : 0.6 }} onPress={!on && a.ok && !busy ? () => save({ mode: m.id }) : undefined}>
            <Row icon={on ? 'check' : 'user'} title={m.title} sub={a.ok || on ? m.sub : a.reason ?? $t('app.screens.AccountMode.not_available', 'Not available')} />
          </Card>); })}
          {ads || am.available.organisation?.ok || am.mode === 'organisation' ? <Card><Row icon="users" title={$t("app.screens.AccountMode.workspaces", "Workspaces")} sub={$t("app.screens.AccountMode.invitations_and_leaving", "Invitations, or leave the one you are in")} onPress={() => navigation.navigate('OrgInvites')} /></Card> : null}</Section>
        {confirm ? <Card style={{ marginBottom: 8 }}>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.AccountMode.confirm_it_s_you", "Confirm it's you")}</Text>
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.AccountMode.enter_your_password_or_the_6_digit_code_", "Enter your password, or the 6-digit code from your authenticator app.")}</Text>
          <Field value={secret} onChangeText={setSecret} placeholder={$t("app.screens.AccountMode.password_or_6_digit_code", "Password or 6-digit code")} secureTextEntry />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small title={$t("app.screens.AccountMode.confirm", "Confirm")} disabled={busy || !secret.trim()} onPress={confirmSend} /><Btn small kind="ghost" title={$t("app.screens.AccountMode.cancel", "Cancel")} onPress={() => { setConfirm(null); setSecret(''); }} /></View>
        </Card> : null}
        {multi ? <MultiIdentity key={am.mode} show={show} /> : null}
        {am.mode !== 'general' ? <Section title={$t("app.screens.AccountMode.context", "Context")}><Card>
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.AccountMode.work_context_keeps_work_notifications_se", "Work context keeps work notifications separate.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(['personal', 'work'] as const).map(c => <Chip key={c} label={c === 'work' ? 'Work' : 'Personal'} active={am.context === c} onPress={() => save({ context: c })} />)}</View>
        </Card></Section> : null}
        <Section title={$t("app.screens.AccountMode.notifications", "Notifications")}>{(am.mode === 'general' ? ['personal'] as const : ['personal', 'work'] as const).map(ctx => (
          <Card key={ctx} style={{ marginBottom: 8 }}>
            <Text style={[T.h3, { marginBottom: 6 }]}>{ctx === 'work' ? 'Work' : 'Personal'}</Text>
            <ToggleRow label={$t("app.screens.AccountMode.push_notifications", "Push notifications")} value={!!am.notifications[ctx]?.push} onChange={v => setScope(ctx, 'push', v)} />
            <ToggleRow label={$t("app.screens.AccountMode.email", "Email")} value={!!am.notifications[ctx]?.email} onChange={v => setScope(ctx, 'email', v)} />
            {ctx === 'work' && am.notifications.work?.quietHours ? <Text style={T.small}>{$t("app.screens.AccountMode.quiet_hours", "Quiet hours:")} {am.notifications.work.quietHours}</Text> : null}
          </Card>))}</Section>
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.AccountMode.moving_to_a_mode_with_more_access_asks_y", "Moving to a mode with more access asks you to confirm it's you.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}
