import { vsp } from '../theme/tokens';
import { noGreen, noGreenSoft, skyTint } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import { useNavigation } from '@react-navigation/native';
import { Fx, useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Card, Bar, Btn, Tag, ToggleRow, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { RoundPart } from '../components/MoneyTop';
import { C, T, INK_ON_LIGHT } from '../theme/tokens';
import { useOutbox, retry, discard, flush, heldForWifi, pause, resume, setWifiBig } from '../lib/outbox';
import { bannerOf } from '../lib/backPost';
import { sendHelp } from '../lib/sendError';
import { useSession, call, online as netOnline } from '../lib/api';
import { useSwitch } from '../lib/config';
import { canOpenQueued } from '../lib/queuedDraft';

/** UX gap 18 (features.postDidntGo, OFF): posts that failed on our side (GET /me/posts/didnt-go): a planned post that couldn't go out at its time,
 *  or a video whose voice effect didn't work. Try again, open it, or (effect) post it without the effect. Only the person's own. */
type Stuck = { id: string; label: string; why: 'publish' | 'effect'; at: number; tries?: number };
function useStuck(on: boolean) {
  const me = useSession(s => s.activeId); const [items, setItems] = React.useState<Stuck[] | null>(null); const [err, setErr] = React.useState(false);
  const load = React.useCallback(() => { if (!on || !netOnline()) return; setErr(false); call<{ items: Stuck[] }>('GET', '/me/posts/didnt-go').then(r => setItems(r.items ?? [])).catch(() => setErr(true)); }, [on, me]);
  React.useEffect(() => { setItems(null); load(); }, [load]);
  return { items, err, load, drop: (id: string) => setItems(x => (x ?? []).filter(i => i.id !== id)) };
}
const isPostItem = (i: { kind: string }) => i.kind === 'post' || i.kind === 'spark';
function StuckList({ on, st }: { on: boolean; st: ReturnType<typeof useStuck> }) {
  const nav = useNavigation<any>(); const [busy, setBusy] = React.useState<string | null>(null); const { toast, show } = useToast();
  if (!on || (!st.items?.length && !st.err)) return null;
  const act = async (id: string, path: string, ok: string) => {
    if (busy) return; setBusy(id);
    try { await call('POST', path); st.drop(id); show(ok); } catch (e: any) { show(e?.message ?? $t('app.screens.OutboxScreen.still_not', 'It still didn\'t go out. Try again later'), 'err'); } finally { setBusy(null); }
  };
  return <View style={{ marginBottom: 12 }}>
    {st.err ? <Card style={{ marginBottom: 10 }}><Text style={T.small}>{$t('app.screens.OutboxScreen.stuck_err', 'Could not check for posts that didn\'t go out.')}</Text><Btn small kind="ghost" title={$t('app.screens.OutboxScreen.try_again', 'Try again')} onPress={st.load} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card> : null}
    {(st.items ?? []).map(i => <Card key={i.id} style={{ marginBottom: 10, borderColor: C.danger }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <Icon name="flag" color={C.danger} />
        <View style={{ flex: 1 }}><Text style={[T.h3, { color: C.danger }]}>{$t('app.screens.OutboxScreen.didnt_go', 'Didn\'t go out')}</Text>
          <Text style={T.body} numberOfLines={2}>{i.label || $t('app.screens.OutboxScreen.a_post', 'Your post')}</Text>
          <Text style={T.small}>{i.why === 'effect' ? $t('app.screens.OutboxScreen.why_effect', 'The voice effect on the video didn\'t work. Nobody else has seen it.') : $t('app.screens.OutboxScreen.why_publish', 'It couldn\'t go out at its time. We keep trying by ourselves every few minutes.')}</Text></View>
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
        <Btn small title={busy === i.id ? $t('app.screens.OutboxScreen.trying', 'Trying…') : $t('app.screens.OutboxScreen.try_again', 'Try again')} icon="undo" disabled={!!busy} onPress={() => act(i.id, `/me/posts/${i.id}/try-again`, i.why === 'effect' ? $t('app.screens.OutboxScreen.effect_again', 'Making the effect again. We tell you when it is out') : $t('app.screens.OutboxScreen.went_out', 'It went out'))} style={{ flex: 1 }} />
        {i.why === 'effect' ? <Btn small kind="ghost" title={$t('app.screens.OutboxScreen.no_effect', 'Post without the effect')} disabled={!!busy} onPress={() => act(i.id, `/posts/${i.id}/voice-off`, $t('app.screens.OutboxScreen.went_out', 'It went out'))} style={{ flex: 1 }} /> : null}
        <Btn small kind="ghost" title={$t('app.screens.OutboxScreen.open', 'Open')} icon="eye" disabled={!!busy} onPress={() => nav.navigate('PostDetail', { id: i.id })} style={{ flex: 1 }} />
      </View>
    </Card>)}
    {toast}
  </View>;
}

export function OutboxScreen() {
  const looped = useSwitch('loopLook'); const didntOn = useSwitch('postDidntGo'); const nav = useNavigation<any>(); const stuck = useStuck(didntOn);
  const items = useOutbox(s => s.items); const online = useOutbox(s => s.online); const me = useSession(s => s.activeId);
  const wifiOn = useSwitch('bigOnWifi'), wifiBig = useOutbox(s => s.wifiBig === true); useOutbox(s => s.net);      // drawn again when the net changes
  const mine = items.filter(i => i.account === me); const [again, setAgain] = React.useState<Record<string, number>>({});
  const had = React.useRef(false); if (mine.length) had.current = true;   // "all sent" moves only when something was waiting here
  return (
    <Screen>
      <Header title={$t("app.screens.OutboxScreen.outbox", "Outbox")} sub={online ? 'Online · sending queued items' : 'Offline · items wait here safely'} right={<Tag label={online ? 'ONLINE' : 'OFFLINE'} color={online ? noGreen('#0D795C') : C.tangerine} bg={online ? C.mintSoft : skyTint('#FFF1E6')} />} />
      {wifiOn ? <Card style={{ marginBottom: 12 }}><ToggleRow label={$t('app.screens.OutboxScreen.wifi_big', 'Big posts only on Wi-Fi')} value={wifiBig} onChange={setWifiBig} /><Text style={T.small}>{$t('app.screens.OutboxScreen.wifi_big_sub', 'Posts here with a file over 5 MB wait for Wi-Fi. Messages and small things go at once.')}</Text></Card> : null}
      <StuckList on={didntOn} st={stuck} />
      {mine.map(i => (
        <Card key={i.id} style={{ marginBottom: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            {looped && i.file && i.progress != null && i.status !== 'failed' ? <View accessible accessibilityRole="progressbar" accessibilityLabel={i.label} accessibilityValue={{ min: 0, max: 100, now: Math.round(i.progress * 100) }} style={{ width: 64, height: 64, alignItems: 'center', justifyContent: 'center' }}><RoundPart part={i.progress} size={64} /><Text style={[T.small, { position: 'absolute', color: C.ink, fontWeight: '800' }]}>{Math.round(i.progress * 100)}</Text></View>
              : <Ev motionKey="both.r72_shared_outbox_retry_spin" kind="pop" trigger={again[i.id] ?? 0}><Icon name={i.kind === 'msg' ? (i.file ? 'download' : 'chat') : i.kind === 'spark' ? 'clock' : 'image'} color={C.violet} /></Ev>}
            <View style={{ flex: 1 }}>{didntOn && i.status === 'failed' && isPostItem(i) ? <Text style={[T.small, { color: C.danger, fontWeight: '800' }]}>{$t('app.screens.OutboxScreen.didnt_go', 'Didn\'t go out')}</Text> : null}<Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{i.label}</Text><Text style={T.small}>{i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : i.status === 'paused' ? `Paused${i.progress ? ` at ${Math.round(i.progress * 100)}%` : ''}` : i.status === 'sending' ? 'Sending…' : heldForWifi(i) ? $t('app.screens.OutboxScreen.waits_wifi', 'Waits for Wi-Fi') : i.error ?? 'Queued'}{i.file?.size ? ` · ${(i.file.size / 1048576).toFixed(1)} MB` : ''}</Text></View>
          </View>
          {i.file && i.progress != null && i.status !== 'failed' ? <View style={{ marginTop: 10 }}>{looped ? null : <Bar pct={i.progress * 100} />}<Text style={[T.small, { marginTop: 4 }]}>{Math.round(i.progress * 100)}% uploaded · resumes where it stopped</Text></View> : null}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
            {i.status === 'failed' ? <Btn small title={didntOn && isPostItem(i) ? $t('app.screens.OutboxScreen.try_again', 'Try again') : $t("app.screens.OutboxScreen.retry", "Retry")} icon="undo" onPress={() => { setAgain(o => ({ ...o, [i.id]: (o[i.id] ?? 0) + 1 })); retry(i.id); }} style={{ flex: 1 }} /> : null}
            {didntOn && i.status === 'failed' && canOpenQueued(i) ? <Btn small kind="ghost" title={$t('app.screens.OutboxScreen.open_draft', 'Open draft')} onPress={() => nav.navigate('NewPost', { queued: i.id })} style={{ flex: 1 }} /> : null}
            {i.file && i.status !== 'failed' ? (i.status === 'paused' ? <Btn small title={$t("app.screens.OutboxScreen.resume", "Resume")} icon="play" onPress={() => resume(i.id)} style={{ flex: 1 }} /> : <Btn small kind="ghost" title={$t("app.screens.OutboxScreen.pause", "Pause")} icon="pause" onPress={() => pause(i.id)} style={{ flex: 1 }} />) : null}
            <Btn small kind="ghost" title={$t("app.screens.OutboxScreen.discard", "Discard")} icon="trash" onPress={() => discard(i.id)} style={{ flex: 1 }} />
          </View>
        </Card>))}
      {!mine.length && !stuck.items?.length ? <Ev motionKey="both.r72_shared_outbox_cleared_fade" kind="rise" when={had.current}><Card style={{ alignItems: 'center', gap: 6 }}><Icon name="check" size={32} color={noGreen('#0D795C')} /><Text style={T.h3}>{$t("app.screens.OutboxScreen.all_sent", "All sent")}</Text><Text style={T.small}>{$t("app.screens.OutboxScreen.anything_you_create_offline_waits_here_a", "Anything you create offline waits here and sends itself.")}</Text></Card></Ev> : null}
      {mine.length ? <Btn kind="ghost" title={$t("app.screens.OutboxScreen.try_sending_now", "Try sending now")} icon="send" style={{ marginTop: 12 }} onPress={() => flush()} /> : null}
    </Screen>
  );
}
export function OutboxBanner({ onPress }: { onPress: () => void }) {
  const items = useOutbox(s => s.items); const online = useOutbox(s => s.online); const me = useSession(s => s.activeId);
  const mine = items.filter(i => i.account === me); const n = mine.length; const says = bannerOf(mine, online);
  const didntOn = useSwitch('postDidntGo'); const [far, setFar] = React.useState(0);      // UX gap 18: posts that didn't go out, ours and the server's
  React.useEffect(() => { setFar(0); if (!didntOn || !netOnline()) return; let live = true; call<{ items: unknown[] }>('GET', '/me/posts/didnt-go').then(r => { if (live) setFar(r.items?.length ?? 0); }).catch(() => {}); return () => { live = false; }; }, [didntOn, me]);
  const stuckN = didntOn ? mine.filter(i => i.status === 'failed' && isPostItem(i)).length + far : 0;
  const moOff = useMotion('both.offline_banner'); const moBack = useMotion('both.back_online');
  const was = React.useRef(online); const [back, setBack] = React.useState(false);
  React.useEffect(() => { if (online && !was.current) { setBack(true); const t = setTimeout(() => setBack(false), 1800); was.current = online; return () => clearTimeout(t); } was.current = online; }, [online]);
  if (back && !n) return <Fx on={moBack} kind="pop" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12), borderRadius: 16, backgroundColor: noGreenSoft('#E7F8EE'), marginBottom: 12 }}><Icon name="check" size={18} color={C.mint} /><Text style={{ fontWeight: '700', color: INK_ON_LIGHT }}>{$t("app.screens.OutboxScreen.back_online", "Back online")}</Text></Fx>;
  if (stuckN && online) return (
    <Pressable onPress={onPress} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12), borderRadius: 16, backgroundColor: C.warnSoft, marginBottom: 12, minHeight: 44 }}>
      <Icon name="flag" size={18} color={C.danger} />
      <Text style={{ flex: 1, fontWeight: '700', color: C.ink }}>{(stuckN === 1 ? $t('app.screens.OutboxScreen.one_didnt', '1 post didn\'t go out') : $t('app.screens.OutboxScreen.n_didnt', '{n} posts didn\'t go out').replace('{n}', String(stuckN)))} · {$t('app.screens.OutboxScreen.tap_see', 'tap to see')}</Text>
      <Icon name="chevron" size={16} color={C.inkSoft} />
    </Pressable>);
  if (!says) return null;
  const good = says.is === 'sending', num = (s: string) => s.replace('{n}', String(says.n));
  const words = says.is === 'offline' ? (n ? num($t('app.screens.OutboxScreen.b_waiting', 'Offline · {n} waiting to send')) : $t('app.screens.OutboxScreen.b_offline', 'Offline · you can still read, write and queue posts'))
    : says.is === 'failed' ? num($t('app.screens.OutboxScreen.b_failed', 'Not sent: {n}. Tap to see why.')) : says.is === 'paused' ? num($t('app.screens.OutboxScreen.b_paused', 'Paused: {n}. Tap to go on.'))
      : says.n > 1 ? num($t('app.screens.OutboxScreen.b_many', 'Sending {n} things…')) : says.kind === 'post' ? $t('app.screens.OutboxScreen.b_post', 'Sending your post…') : says.kind === 'spark' ? $t('app.screens.OutboxScreen.b_story', 'Sending your story…') : $t('app.screens.OutboxScreen.b_one', 'Sending…');
  return (
    <Fx on={moOff} kind="drop" trigger={online}><Pressable onPress={onPress} style={{ padding: vsp(12), borderRadius: 16, backgroundColor: good ? C.violetSoft : skyTint('#FFF1E6'), marginBottom: 12 }} accessibilityRole="button" accessibilityLiveRegion={says.is === 'failed' ? 'polite' : 'none'}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><Icon name={good ? 'send' : says.is === 'offline' ? 'globe' : says.is === 'paused' ? 'pause' : 'undo'} size={18} color={good ? C.violet : C.tangerine} />
        <Text style={{ flex: 1, fontWeight: '700', color: C.ink }}>{words}</Text>
        {says.pct != null ? <Text style={{ fontWeight: '700', color: C.inkSoft }}>{says.pct}%</Text> : null}<Icon name="chevron" size={16} color={C.inkSoft} /></View>
      {says.pct != null ? <View style={{ marginTop: 8 }}><Bar pct={says.pct} /></View> : null}
    </Pressable></Fx>
  );
}
