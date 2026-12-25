import { vsp } from '../theme/tokens';
import { noGreen, noGreenSoft, skyTint } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import { Fx, useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Card, Bar, Btn, Tag } from '../components/UI';
import { Icon } from '../components/Icon';
import { C, T, INK_ON_LIGHT } from '../theme/tokens';
import { useOutbox, retry, discard, flush, pause, resume } from '../lib/outbox';
import { sendHelp } from '../lib/sendError';
import { useSession } from '../lib/api';

export function OutboxScreen() {
  const items = useOutbox(s => s.items); const online = useOutbox(s => s.online); const me = useSession(s => s.activeId);
  const mine = items.filter(i => i.account === me); const [again, setAgain] = React.useState<Record<string, number>>({});
  const had = React.useRef(false); if (mine.length) had.current = true;   // "all sent" moves only when something was waiting here
  return (
    <Screen>
      <Header title={$t("app.screens.OutboxScreen.outbox", "Outbox")} sub={online ? 'Online · sending queued items' : 'Offline · items wait here safely'} right={<Tag label={online ? 'ONLINE' : 'OFFLINE'} color={online ? noGreen('#0D795C') : C.tangerine} bg={online ? C.mintSoft : skyTint('#FFF1E6')} />} />
      {mine.map(i => (
        <Card key={i.id} style={{ marginBottom: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <Ev motionKey="both.r72_shared_outbox_retry_spin" kind="pop" trigger={again[i.id] ?? 0}><Icon name={i.kind === 'msg' ? (i.file ? 'download' : 'chat') : i.kind === 'spark' ? 'clock' : 'image'} color={C.violet} /></Ev>
            <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{i.label}</Text><Text style={T.small}>{i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : i.status === 'paused' ? `Paused${i.progress ? ` at ${Math.round(i.progress * 100)}%` : ''}` : i.status === 'sending' ? 'Sending…' : i.error ?? 'Queued'}{i.file?.size ? ` · ${(i.file.size / 1048576).toFixed(1)} MB` : ''}</Text></View>
          </View>
          {i.file && i.progress != null && i.status !== 'failed' ? <View style={{ marginTop: 10 }}><Bar pct={i.progress * 100} /><Text style={[T.small, { marginTop: 4 }]}>{Math.round(i.progress * 100)}% uploaded · resumes where it stopped</Text></View> : null}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
            {i.status === 'failed' ? <Btn small title={$t("app.screens.OutboxScreen.retry", "Retry")} icon="undo" onPress={() => { setAgain(o => ({ ...o, [i.id]: (o[i.id] ?? 0) + 1 })); retry(i.id); }} style={{ flex: 1 }} /> : null}
            {i.file && i.status !== 'failed' ? (i.status === 'paused' ? <Btn small title={$t("app.screens.OutboxScreen.resume", "Resume")} icon="play" onPress={() => resume(i.id)} style={{ flex: 1 }} /> : <Btn small kind="ghost" title={$t("app.screens.OutboxScreen.pause", "Pause")} icon="pause" onPress={() => pause(i.id)} style={{ flex: 1 }} />) : null}
            <Btn small kind="ghost" title={$t("app.screens.OutboxScreen.discard", "Discard")} icon="trash" onPress={() => discard(i.id)} style={{ flex: 1 }} />
          </View>
        </Card>))}
      {!mine.length ? <Ev motionKey="both.r72_shared_outbox_cleared_fade" kind="rise" when={had.current}><Card style={{ alignItems: 'center', gap: 6 }}><Icon name="check" size={32} color={noGreen('#0D795C')} /><Text style={T.h3}>{$t("app.screens.OutboxScreen.all_sent", "All sent")}</Text><Text style={T.small}>{$t("app.screens.OutboxScreen.anything_you_create_offline_waits_here_a", "Anything you create offline waits here and sends itself.")}</Text></Card></Ev> : null}
      {mine.length ? <Btn kind="ghost" title={$t("app.screens.OutboxScreen.try_sending_now", "Try sending now")} icon="send" style={{ marginTop: 12 }} onPress={() => flush()} /> : null}
    </Screen>
  );
}
export function OutboxBanner({ onPress }: { onPress: () => void }) {
  const items = useOutbox(s => s.items); const online = useOutbox(s => s.online); const me = useSession(s => s.activeId);
  const n = items.filter(i => i.account === me).length;
  const moOff = useMotion('both.offline_banner'); const moBack = useMotion('both.back_online');
  const was = React.useRef(online); const [back, setBack] = React.useState(false);
  React.useEffect(() => { if (online && !was.current) { setBack(true); const t = setTimeout(() => setBack(false), 1800); was.current = online; return () => clearTimeout(t); } was.current = online; }, [online]);
  if (back && !n) return <Fx on={moBack} kind="pop" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12), borderRadius: 16, backgroundColor: noGreenSoft('#E7F8EE'), marginBottom: 12 }}><Icon name="check" size={18} color={C.mint} /><Text style={{ fontWeight: '700', color: INK_ON_LIGHT }}>{$t("app.screens.OutboxScreen.back_online", "Back online")}</Text></Fx>;
  if (!n && online) return null;
  return (
    <Fx on={moOff} kind="drop" trigger={online}><Pressable onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12), borderRadius: 16, backgroundColor: online ? C.violetSoft : skyTint('#FFF1E6'), marginBottom: 12 }} accessibilityRole="button">
      <Icon name={online ? 'send' : 'globe'} size={18} color={online ? C.violet : C.tangerine} />
      <Text style={{ flex: 1, fontWeight: '700', color: C.ink }}>{online ? `${n} item${n === 1 ? '' : 's'} sending…` : `Offline${n ? ` · ${n} waiting to send` : ' · you can still read, write and queue posts'}`}</Text>
      <Icon name="chevron" size={16} color={C.inkSoft} />
    </Pressable></Fx>
  );
}
