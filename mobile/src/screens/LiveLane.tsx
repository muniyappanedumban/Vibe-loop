// Live Lane — upcoming lives & reminders (broadcast itself needs a media server). Admin-switchable.
import { vfs, vsp } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { usePulled } from '../lib/usePulled';
import { Shine, Mo } from '../lib/motionKit';
import React, { useMemo, useState } from 'react';
import { View, Text, Pressable, StyleSheet, TextInput, ScrollView } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Thumb, Avatar, Section, Row, IconBtn, NotReady, useToast, Field, LoadState } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { VIBEMOJI } from '../lib/vibemoji';
import { ALL_FEATURES } from '../data/features';
import { useSocial, creator, compact } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { ago } from '../lib/util';
import { LiveNow } from './LiveRoom';
import { LiveTicket } from '../components/LiveTicket';
import { CurtainDoor } from '../components/engines/live27/shop';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { vibeStageOn } from '../lib/vibeStage';
import { validWhen, canStart, startsIn } from '../lib/scheduledLive';

// (Direct messages live in the Chat module — src/chat/screens. The old Social-side message screens were removed to avoid duplicates.)

export function Live({ navigation }: any) {
  const st = useSocial(); const stageOn = useConfig(c => vibeStageOn(c.cfg.features)); const schedOn = useConfig(c => c.cfg.features.scheduledLive === true);
  const left = (t: number) => { const m = Math.max(0, Math.round((t - Date.now()) / 60000)); return m > 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m}m`; };
  return (
    <Screen>
      <Header title={$t("app.screens.LiveLane.live_lane", "Live Lane")} sub={$t("app.screens.LiveLane.broadcasts_audio_rooms_countdowns", "Broadcasts, audio rooms & countdowns")} />
      <LinearGradient colors={['#D32F45', '#D6146F']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.liveHero}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Shine motionKey="glow.live_badge_discover" loops={6}><View style={s.liveDot} /></Shine><Text style={{ color: '#fff', fontWeight: '700', letterSpacing: 1 }}>{$t("app.screens.LiveLane.go_live", "GO LIVE")}</Text></View>
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(24), marginTop: 10, letterSpacing: -0.6 }}>{$t("app.screens.LiveLane.talk_to_your_circle_in_real_time", "Talk to your Circle in real time")}</Text>
        <Text style={{ color: 'rgba(255,255,255,0.85)', fontWeight: '600', marginTop: 6 }}>{$t("app.screens.LiveLane.live_comments_hearts_q_a_and_host_modera", "Live comments, hearts, Q&A and host moderation.")}</Text>
      </LinearGradient>
      <Section title={$t("app.screens.LiveLane.live_now", "Live now")}><LiveNow navigation={navigation} /></Section>
      {stageOn ? <Row icon="spark" title={$t('app.screens.VibeStage.title', 'VibeStage')} sub={$t('app.screens.VibeStage.sub', 'Plan a live your viewers take part in')} onPress={() => navigation.navigate('VibeStage')} /> : null}
      {schedOn ? <ScheduledLives navigation={navigation} /> : <Section title={$t("app.screens.LiveLane.upcoming_live_countdown", "Upcoming (Live Countdown)")}>
        {st.lives.map(l => { const c = creator(l.by); const on = st.reminders.includes(l.id); return (
          <Card key={l.id} style={{ marginBottom: 10, flexDirection: 'row', alignItems: 'center', gap: 12, padding: vsp(12) }}>
            <Thumb hue={l.hue} w={64} h={84} radius={14} />
            <View style={{ flex: 1 }}><Text style={T.h3}>{l.title}</Text><Text style={T.small}>{c.name} · starts in {left(l.at)}</Text></View>
            <Mo motionKey="glow.r72_glow_live_live_reminder_bell" trigger={on}><Btn small title={on ? 'Reminded' : 'Remind'} kind={on ? 'lime' : 'ghost'} icon="bell" onPress={() => st.remind(l.id)} /></Mo>
          </Card>); })}
      </Section>}
    </Screen>
  );
}


/** Server-filtered upcoming lives (blocks, followers-only) + schedule your own; only when the admin switched it on. */
function ScheduledLives({ navigation }: any) {
  const [list, setList] = useState<any[] | null>(null); const [title, setTitle] = useState(''); const [hours, setHours] = useState('2'); const [busy, setBusy] = useState(false);
  const { toast, show } = useToast();
  const [bad, setBad] = useState<string | null>(null); const load = () => { setBad(null); return call<any[]>('GET', '/live/scheduled').then(setList).catch(e => setBad(e.message)); };
  usePulled(load);
  React.useEffect(() => { load(); }, []);
  const add = () => { const at = Date.now() + Math.round(Number(hours) * 3_600_000); if (busy) return;
    if (title.trim().length < 3) return show('Give your live a title', 'err'); if (!validWhen(at, Date.now())) return show('Pick a time from 5 minutes to 30 days from now', 'err');
    setBusy(true); call('POST', '/live/scheduled', { title: title.trim(), at }).then(() => { setTitle(''); show('Live announced'); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const remind = (v: any) => call<any>('POST', `/live/scheduled/${v.id}/remind?on=${!v.remindMe}`).then(r => setList(l => (l ?? []).map(x => x.id === v.id ? r : x))).catch(e => show(e.message, 'err'));
  const start = (v: any) => call<any>('POST', `/live/scheduled/${v.id}/start`).then(r => navigation.navigate('LiveRoom', { id: r.id, live: r })).catch(e => show(e.message, 'err'));
  const cancel = (v: any) => call('DELETE', `/live/scheduled/${v.id}`).then(load).catch(e => show(e.message, 'err'));
  return <Section title={$t("app.screens.LiveLane.upcoming_lives", "Upcoming lives")}>
    <Card style={{ marginBottom: 10 }}>
      <Field label={$t("app.screens.LiveLane.announce_a_live", "Announce a live")} value={title} onChangeText={setTitle} maxLength={120} placeholder={$t("app.screens.LiveLane.sunday_chai_talk", "Sunday chai talk")} />
      <Field label={$t("app.screens.LiveLane.starts_in_hours", "Starts in (hours)")} value={hours} onChangeText={t => setHours(t.replace(/[^0-9.]/g, ''))} keyboardType="decimal-pad" />
      <Btn small title={busy ? 'Announcing…' : 'Announce'} icon="bell" disabled={busy} onPress={add} />
    </Card>
    {(list ?? []).map(v => <Card key={v.id} style={{ marginBottom: 10, padding: vsp(12) }}>
      <Text style={T.h3}>{v.title}</Text><Ev motionKey="glow.go_live_countdown" kind="pop" trigger={startsIn(v.at, Date.now())}><Text style={T.small}>{v.host?.name ?? ''} {startsIn(v.at, Date.now())} · {v.reminders} {$t("app.screens.LiveLane.reminded", "reminded")}</Text></Ev>
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        {v.mine ? <>{canStart(v.at, Date.now()) ? <Btn small title={$t("app.screens.LiveLane.go_live_2", "Go live")} icon="bolt" onPress={() => start(v)} /> : null}<Btn small kind="ghost" title={$t("app.screens.LiveLane.cancel", "Cancel")} onPress={() => cancel(v)} /></>
          : <Mo motionKey="glow.r72_glow_live_live_reminder_bell" trigger={!!v.remindMe}><Btn small title={v.remindMe ? 'Reminded' : 'Remind me'} kind={v.remindMe ? 'lime' : 'ghost'} icon="bell" onPress={() => remind(v)} /></Mo>}
        <CurtainDoor live={v.id} navigation={navigation} />
      </View><LiveTicket id={v.id} host={v.host?.id} mine={!!v.mine} />
    </Card>)}
    {bad || !list?.length ? <LoadState loading={!list && !bad} err={bad} onRetry={load} empty={$t("app.screens.LiveLane.no_upcoming_lives_yet", "No upcoming lives yet.")} /> : null}
    {toast}
  </Section>;
}

const s = liveSheet(() => StyleSheet.create({
  liveHero: { borderRadius: 28, padding: vsp(20), marginBottom: 6 }, liveDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: '#fff' },
}));
