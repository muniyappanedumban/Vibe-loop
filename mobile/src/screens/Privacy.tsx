// Privacy & standing: Delete account (grace period + cancel), Download my data, Account standing + appeals.
// Server: /me/delete, /me/deletion, /me/deletion/cancel, /me/export, /me/standing, /appeals. Admin switches: privacy.*, safety.*.
import { sayWith } from '../lib/sayWith';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { saveText } from '../lib/savePng';
import { noGreen } from '../theme/skylineTheme';
import { DetailsForm } from './Winners';
import { Ev } from '../lib/motionEvent';
import { usePulled } from '../lib/usePulled';
import { t as $t } from '../lib/config';
import { dateTime, date } from '../lib/locale';
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Row, Section, Btn, Field, LoadError, useToast, Tag } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card } from '../components/CompactCard';
import { confirmsHandle } from '../lib/confirmHandle';
import { call, useSession, useGate } from '../lib/api';
import { signOut } from '../lib/sync';
import { forgetSealed } from '../chat/sealGate';
import { deleteMyDay, myDayLeaves } from '../lib/myDayStore';
import { ago } from '../lib/util';
import { canServer } from '../lib/capabilities';
import { useConfig, useFeature } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { ShopCasesRow } from './shop/Cases';
import { ShopAgreementsRow } from './shop/Agreements';

function useLoad<X>(path: string): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const when = (t: number) => date(new Date(t), { day: 'numeric', month: 'short', year: 'numeric' });

export function DeleteAccount({ navigation }: any) {
  const canDeactivate = useConfig(c => canServer(c.cfg, 'deactivate'));
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ scheduled: boolean; deleteAt: number | null; waits?: string; graceDays?: number; erasureHeld?: boolean }>('/me/deletion');
  const [confirm, setConfirm] = useState(''); const [busy, setBusy] = useState(false); const [askTeam, setAskTeam] = useState(false);
  const handle = useSession(s => s.accounts.find(a => a.id === s.activeId)?.handle) ?? '';
  const del = async () => {
    setBusy(true);
    try {
      const r = await call<any>('POST', '/me/delete', { confirm });
      const me = useSession.getState().activeId; await signOut(); await forgetSealed(me);
      if (me) await (r.deleted ? deleteMyDay(me) : r.deleteAt ? myDayLeaves(me, r.deleteAt) : Promise.resolve()).catch(() => {});      // My Day notes are only on this phone
      navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] });
      if (r.deleted) return;
    } catch (e: any) { if (e?.status === 403 || e?.status === 409) setAskTeam(true); show(e.message, 'err'); } finally { setBusy(false); }
  };
  // The server may not let people delete it themselves (admin switch, staff accounts): then the LoopVib team does it.
  const requestDeletion = () => {
    if (busy || !confirmsHandle(confirm, handle)) return;
    setBusy(true); call('POST', '/privacy/deletion').then(() => { show($t('app.screens.Privacy.deletion_request_sent_to_the_l', 'Deletion request sent to the LoopVib team')); setAskTeam(false); setConfirm(''); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false));
  };
  const cancel = async () => { setBusy(true); try { await call('POST', '/me/deletion/cancel'); show($t('app.screens.Privacy.deletion_cancelled_welcome_bac', 'Deletion cancelled — welcome back')); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Privacy.delete_account", "Delete account")} sub={$t("app.screens.Privacy.leave_vibeloop_for_good", "Leave LoopVib for good")} />
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ListLoading />) : d.scheduled ? (
          <Mo motionKey="both.r72_shared_delete_steps_plain" now><Card style={{ borderColor: C.danger }}>
            <Text style={T.h3}>{$t("app.screens.Privacy.your_account_is_scheduled_for_deletion", "Your account is scheduled for deletion")}</Text>
            <Text style={[T.small, { marginVertical: 8 }]}>{d.erasureHeld ? 'It will be fully erased after a review, within the period the law allows.' : `It will be erased on ${d.deleteAt ? when(d.deleteAt) : 'soon'}.`} {$t("app.screens.Privacy.changed_your_mind_keep_it", "Changed your mind? Keep it.")}</Text>
            {d.waits ? <Text style={[T.small, { marginBottom: 8 }]}>{sayWith($t('app.screens.Privacy.there_is', "There is {x}"), d.waits)}. The account stays hidden from others and is erased once that is settled.</Text> : null}
            <Btn title={busy ? 'Working…' : 'Keep my account'} kind="ink" disabled={busy} onPress={cancel} />
          </Card></Mo>
        ) : (
          <Card>
            <Text style={T.h3}>{$t("app.screens.Privacy.what_happens", "What happens")}</Text>
            <Text style={[T.small, { marginTop: 8 }]}>• You're signed out on every device right away.{'\n'}• {d.erasureHeld ? 'Your account is fully erased after a review, within the period the law allows' : `Your account is erased after the grace period (usually ${d.graceDays ?? 30} days)`}. Sign in before then to cancel.{'\n'}• Erased: profile, posts, comments, Moods, stories, friends, photos and videos, devices.{'\n'}• Chats you sent stay with the people you sent them to, shown as "Deleted account".{'\n'}• Payment records are kept as the law requires.</Text>
            {canDeactivate ? <Btn small kind="ghost" title={$t("app.screens.Privacy.just_need_a_break_deactivate_instead", "Deactivate instead")} icon="clock" onPress={() => navigation.navigate('DeactivateAccount')} style={{ marginTop: 12 }} /> : null}
            <Btn small kind="ghost" title={$t("app.screens.Privacy.download_my_data_first", "Download my data first")} icon="download" onPress={() => navigation.navigate('MyData')} style={{ marginTop: 12 }} />
            <Field label={`Type your @ID (${handle}) to confirm`} value={confirm} onChangeText={setConfirm} autoCapitalize="none" placeholder={handle} />
            <Btn kind="danger" title={busy ? 'Deleting…' : 'Delete my account'} disabled={busy || confirm.trim().length < 2} onPress={del} />
            {askTeam ? <>
              <Text style={[T.small, { marginVertical: 8 }]}>{$t("app.screens.System.the_vibeloop_team_deletes_your_account_a", "The LoopVib team deletes your account after checking the request. This can’t be undone by you.")}</Text>
              <Btn small kind="danger" title={busy ? 'Sending…' : 'Send deletion request'} disabled={busy || !confirmsHandle(confirm, handle)} onPress={requestDeletion} />
            </> : null}
          </Card>
        )}
      </Screen>
      {toast}
    </View>
  );
}

/** EM-17-044 Take a break: temporary deactivation (the server's POST /me/deactivate). Signing in again brings it back. */
export function DeactivateAccount({ navigation }: any) {
  const canDeactivate = useConfig(c => canServer(c.cfg, 'deactivate'));
  const { toast, show } = useToast(); const [confirm, setConfirm] = useState(''); const [secret, setSecret] = useState(''); const [need, setNeed] = useState(false); const [busy, setBusy] = useState(false);
  const handle = useSession(s => s.accounts.find(a => a.id === s.activeId)?.handle) ?? '';
  const go = async () => {
    setBusy(true);
    try {
      const sec = secret.trim(); const body: any = { confirm: confirm.trim() };
      if (sec) /^\d{6}$/.test(sec) ? (body.totp = sec) : (body.password = sec);
      await call('POST', '/me/deactivate', body);
      await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] });
    } catch (e: any) { if (e?.status === 403 && !/suspended/i.test(String(e.message))) { setNeed(true); show("Confirm it's you with your password or authenticator code", 'err'); } else show(e.message, 'err'); }
    finally { setBusy(false); }
  };
  if (!canDeactivate) return <Screen><Header title={$t("app.screens.Privacy.take_a_break", "Take a break")} /><OffNote text={$t("app.screens.Privacy.taking_a_break_isn_t_available_right_now", "Taking a break isn’t available right now.")} page="deactivate" /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Privacy.take_a_break", "Take a break")} sub={$t("app.screens.Privacy.deactivate_your_account_for_a_while", "Deactivate your account for a while")} />
      <Card>
        <Text style={T.h3}>{$t("app.screens.Privacy.what_happens", "What happens")}</Text>
        <Text style={[T.small, { marginTop: 8 }]}>• Your profile, posts, stories and Moods are hidden from everyone.{'\n'}• People can't message, call or follow you, and you get no notifications.{'\n'}• You're signed out on every device.{'\n'}• Nothing is deleted. Sign in again any time to come back as you were.</Text>
        <Field label={`Type your @ID (${handle}) to confirm`} value={confirm} onChangeText={setConfirm} autoCapitalize="none" placeholder={handle} />
        {need ? <Field label={$t("app.screens.Privacy.password_or_6_digit_authenticator_code", "Password or 6-digit authenticator code")} value={secret} onChangeText={setSecret} secureTextEntry /> : null}
        <Btn kind="ink" title={busy ? 'Working…' : 'Deactivate for now'} disabled={busy || confirm.trim().length < 2} onPress={go} />
        <Btn small kind="ghost" title={$t("app.screens.Privacy.delete_my_account_instead", "Delete my account instead")} style={{ marginTop: 10 }} onPress={() => navigation.navigate('DeleteAccount')} />
      </Card>
    </Screen>{toast}</View>
  );
}

export function MyData() {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [sum, setSum] = useState<string | null>(null);
  const run = async () => {
    setBusy(true);
    try {
      const d = await call<any>('GET', '/me/export', undefined, 60000);
      const json = JSON.stringify(d, null, 2);
      const counts = `${d.posts.length} posts · ${d.comments.length} comments · ${d.chats.length} chats · ${d.media.length} files · ${d.securityEvents.length} security events`;
      setSum(counts);
      if (await saveText(json, `loopvib-${d.account.handle.replace('@', '')}-${new Date().toISOString().slice(0, 10)}`, 'json')) show($t("app.screens.Privacy.data_saved", "Saved your data file"));
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const graphOn = useFeature('graphExport');   // L1650 (OFF)
  const graph = async () => {
    setBusy(true);
    try { const d = await call<any>('GET', '/me/graph', undefined, 60000); await saveText(d.csv, 'loopvib-people', 'csv'); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Privacy.download_my_data", "Download my data")} sub={$t("app.screens.Privacy.a_copy_of_your_data", "A copy of your data")} />
        <Card>
          <Text style={T.small}>{$t("app.screens.Privacy.one_json_file_with_your_account_profile_", "One JSON file with your account, profile, settings, posts, comments, Hush chats (encrypted messages stay encrypted), uploads list, devices, security events and appeals. You can download it 3 times per hour.")}</Text>
          <Btn title={busy ? 'Preparing…' : 'Download my data'} icon="download" disabled={busy} onPress={run} style={{ marginTop: 12 }} />
          {sum ? <Mo motionKey="both.r72_shared_export_ready_tick" now><Text style={[T.small, { marginTop: 10 }]}>{sum}</Text></Mo> : null}
        </Card>
        {graphOn ? <Card style={{ marginTop: 12 }}>
          <Text style={T.small}>{$t('app.screens.Privacy.graph_sub', 'A spreadsheet (CSV) of your followers and the people you follow: handle and name only.')}</Text>
          <Btn kind="ghost" title={$t('app.screens.Privacy.graph_btn', 'Download who I follow')} icon="download" disabled={busy} onPress={graph} style={{ marginTop: 12 }} />
        </Card> : null}
        <DetailsForm savedOnly />
      </Screen>
      {toast}
    </View>
  );
}

type Appeal = { id: string; kind: string; target: string; reason: string; status: string; note: string; at: number };
type Standing = { suspended: boolean; restrictedUntil: number | null; appealsOn: boolean; removedPosts: { id: string; text: string; at: number }[]; removedItems?: { id: string; text: string; at: number }[]; removedReviews?: { id: string; text: string; at: number }[]; heldMedia: { id: string; kind: string; status: string; note: string | null; at: number }[]; appeals: Appeal[];
  limits?: { kind: 'suspended' | 'limited'; until: number | null; works: string[]; paused: string[] } | null };      // UX gap 11 (standingWhatWorks, OFF): from the same marks the server obeys
/** UX gap 11: what the server's limit keys mean, in plain words. */
const WORKS = (k: string): string => ({ standing: $t('app.screens.Privacy.w_standing', 'This page: why, and your appeals'), appeal: $t('app.screens.Privacy.w_appeal', 'Appealing the decision'), export: $t('app.screens.Privacy.w_export', 'Downloading your data'),
  delete: $t('app.screens.Privacy.w_delete', 'Deleting your account'), browse: $t('app.screens.Privacy.w_browse', 'Looking at posts, stories and your chats'), settings: $t('app.screens.Privacy.w_settings', 'Changing your settings and profile') } as Record<string, string>)[k] ?? k;
const PAUSED = (k: string): string => ({ everything: $t('app.screens.Privacy.p_everything', 'Everything else in LoopVib'), posts: $t('app.screens.Privacy.p_posts', 'New posts and stories'), messages: $t('app.screens.Privacy.p_messages', 'Sending messages'),
  live: $t('app.screens.Privacy.p_live', 'Going live'), reposts: $t('app.screens.Privacy.p_reposts', 'Reposting'), orders: $t('app.screens.Privacy.p_orders', 'Shop orders') } as Record<string, string>)[k] ?? k;
const KIND: Record<string, string> = { ban: 'Account suspension', post: 'Removed post', media: 'Removed file', restrict: 'Account limit', item: 'Removed content' };
export function AccountStanding({ navigation }: any) {
  const signedIn = useSession(s => !!s.token);   // a password sign-in is refused before it gives a token
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Standing>('/me/standing');
  const [open, setOpen] = useState<{ kind: string; target: string } | null>(null); const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false);
  const pending = (kind: string, target: string) => d?.appeals.find(a => a.kind === kind && (a.target === target || kind === 'ban' || kind === 'restrict') && a.status === 'open');
  const send = async () => {
    if (!open) return; setBusy(true);
    try { await call('POST', '/appeals', { ...open, reason: reason.trim() }); show('Appeal sent — we\'ll notify you'); setOpen(null); setReason(''); reload(); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const AppealBtn = ({ kind, target = '' }: { kind: string; target?: string }) => !d?.appealsOn ? null : pending(kind, target)
    ? <Tag label={$t("app.screens.Privacy.appeal_open", "APPEAL OPEN")} color={C.tangerine} bg={C.warnSoft} />
    : <Btn small kind="ghost" title={$t("app.screens.Privacy.appeal", "Appeal")} onPress={() => { setOpen({ kind, target }); setReason(''); }} />;
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Privacy.account_standing", "Account standing")} sub={$t("app.screens.Privacy.actions_on_your_account_and_your_appeals", "Actions on your account and your appeals")} back={!d?.suspended && navigation.canGoBack()} />
        {!d ? (err ? <Card><Text style={T.body}>{signedIn ? err : $t("app.screens.Privacy.suspended_sign_in", "This account is suspended. To see why and to appeal, sign in with a code by SMS or email. A password, passkey or Google won’t work.")}</Text>
          {signedIn ? <Btn small kind="ghost" title={$t("app.screens.Privacy.try_again", "Try again")} style={{ marginTop: S.sm }} onPress={reload} />
            : <Btn title={$t("app.screens.Privacy.sign_in_with_a_code", "Sign in with a code to appeal")} style={{ marginTop: S.sm }} onPress={() => { useGate.setState({ kind: null, message: '' }); navigation.reset({ index: 0, routes: [{ name: 'SignIn' }] }); }} />}</Card> : <ListLoading />) : (<>
          <Card style={d.suspended ? { borderColor: C.danger } : undefined}>
            <Ev motionKey="both.r72_shared_standing_status_settle" kind="rise" when={!d.suspended && !d.restrictedUntil}><Row icon={d.suspended || d.restrictedUntil ? 'flag' : 'check'} tint={d.suspended ? C.danger : d.restrictedUntil ? C.tangerine : noGreen('#0D795C')}
              title={d.suspended ? 'Your account is suspended' : d.restrictedUntil ? 'Your account is limited' : 'All good'}
              sub={d.suspended ? 'You broke the House Rules. You can appeal if you think we got it wrong.' : d.restrictedUntil ? `Sending and posting are paused until ${dateTime(new Date(d.restrictedUntil), { day: 'numeric', month: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' })} because of unusual activity.` : 'No actions against your account.'}
              right={d.suspended ? <AppealBtn kind="ban" /> : d.restrictedUntil ? <AppealBtn kind="restrict" /> : undefined} /></Ev>
          </Card>
          {d.limits ? <Card style={{ marginTop: S.sm }}>
            <Text style={T.h3} accessibilityRole="header">{$t('app.screens.Privacy.still_works', 'What still works')}</Text>
            {d.limits.works.map(k => <Row key={k} icon="check" tint={noGreen('#0D795C')} title={WORKS(k)} />)}
            <Text style={[T.h3, { marginTop: S.sm }]} accessibilityRole="header">{$t('app.screens.Privacy.paused_now', 'Paused for now')}</Text>
            {d.limits.paused.map(k => <Row key={k} icon="lock" tint={C.tangerine} title={PAUSED(k)} />)}
            <Text style={[T.small, { marginTop: S.sm }]}>{d.limits.until ? $t('app.screens.Privacy.back_on', 'Everything comes back on {when}.').replace('{when}', dateTime(d.limits.until)) : d.limits.kind === 'suspended' ? $t('app.screens.Privacy.no_end', 'There is no end date. An appeal is the way back.') : ''}</Text>
          </Card> : null}
          {d.suspended ? null : <ShopCasesRow navigation={navigation} />}
          {d.suspended ? null : <ShopAgreementsRow navigation={navigation} />}
          {d.removedPosts.length ? <Section title={$t("app.screens.Privacy.removed_posts", "Removed posts")}><Card>{d.removedPosts.map(p => <Row key={p.id} icon="flag" tint={C.danger} title={p.text || 'Post'} sub={ago(p.at)} right={<AppealBtn kind="post" target={p.id} />} />)}</Card></Section> : null}
          {d.removedItems?.length ? <Section title={$t("app.screens.Privacy.removed_items", "Also taken down")}><Card>{d.removedItems.map(p => <Row key={p.id} icon="flag" tint={C.danger} title={p.text} sub={ago(p.at)} right={<AppealBtn kind="item" target={p.id} />} />)}</Card></Section> : null}
          {d.removedReviews?.length ? <Section title={$t('app.screens.Privacy.removed_reviews', 'Reviews taken down')}><Card>{d.removedReviews.map(p => <Row key={p.id} icon="flag" tint={C.danger} title={p.text} sub={ago(p.at)} right={<AppealBtn kind="review" target={p.id} />} />)}</Card></Section> : null}
          {d.heldMedia.length ? <Section title={$t("app.screens.Privacy.held_or_removed_files", "Held or removed files")}><Card>{d.heldMedia.map(m => <Row key={m.id} icon={m.status === 'pending' ? 'clock' : 'flag'} tint={m.status === 'pending' ? C.tangerine : C.danger} title={m.status === 'pending' ? `${m.kind} waiting for a safety check` : `${m.kind} removed`} sub={`${m.note ?? ''} · ${ago(m.at)}`} right={m.status === 'blocked' ? <AppealBtn kind="media" target={m.id} /> : undefined} />)}</Card></Section> : null}
          {open ? (
            <Card style={{ marginTop: S.md, borderColor: C.violet }}>
              <Text style={T.h3}>{$t("app.screens.Privacy.appeal_2", "Appeal:")} {KIND[open.kind]}</Text>
              <Field label={$t("app.screens.Privacy.tell_us_why_we_should_look_again_10_char", "Tell us why we should look again (10+ characters)")} value={reason} onChangeText={setReason} multiline placeholder={$t("app.screens.Privacy.what_happened_and_why_it_follows_the_rul", "What happened, and why it follows the rules")} />
              <View style={{ flexDirection: 'row', gap: 8 }}><Btn small kind="ghost" title={$t("app.screens.Privacy.cancel", "Cancel")} onPress={() => setOpen(null)} style={{ flex: 1 }} /><Btn small title={busy ? 'Sending…' : 'Send appeal'} disabled={busy || reason.trim().length < 10} onPress={send} style={{ flex: 1 }} /></View>
            </Card>) : null}
          {d.appeals.length ? <Section title={$t("app.screens.Privacy.your_appeals", "Your appeals")}><Card>{d.appeals.map(a => <Row key={a.id} icon={a.status === 'open' ? 'clock' : a.status === 'reversed' ? 'check' : 'close'} tint={a.status === 'reversed' ? noGreen('#0D795C') : a.status === 'open' ? C.tangerine : C.inkSoft}
            title={`${KIND[a.kind] ?? a.kind} · ${a.status === 'open' ? 'under review' : a.status === 'reversed' ? 'reversed' : 'decision kept'}`} sub={[a.note, ago(a.at)].filter(Boolean).join(' · ')} />)}</Card></Section> : null}
          {!d.suspended && !navigation.canGoBack() ? <Btn title={$t("app.screens.Privacy.continue_to_vibeloop", "Continue to LoopVib")} style={{ marginTop: S.lg }} onPress={() => { useGate.setState({ kind: null, message: '' }); navigation.reset({ index: 0, routes: [{ name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' }] }); }} /> : null}
          {d.suspended ? <Btn kind="ghost" title={$t("app.screens.Privacy.sign_out", "Sign out")} style={{ marginTop: S.lg }} onPress={async () => { useGate.setState({ kind: null, message: '' }); await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] }); }} /> : null}
        </>)}
      </Screen>
      {toast}
    </View>
  );
}
