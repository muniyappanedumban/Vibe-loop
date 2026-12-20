// Level Up — short lessons with "Try it" buttons that open the real feature. Admin-switchable.
import { vfs, vsp } from '../theme/tokens';
import { glowShown, hushShown, routeShown } from '../lib/sides';
import { noGreen, sparkOnHero } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import React from 'react';
import { LENSES } from '../components/Lens';
import { View, Text, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, Section, Bar } from '../components/UI';
import { useSocial } from '../store/useSocial';
const ALL_LESSONS: { id: string; track: string; t: string; d: string; mins: number; icon: string; route?: string; params?: any }[] = [
  { id: 's1', track: 'Start here', t: 'Your @ID', d: 'Sign in with a one-time code; keep up to 5 accounts', mins: 2, icon: 'fingerprint', route: 'Accounts' },
  { id: 's2', track: 'Start here', t: 'Glow \u21c4 Hush in one tap', d: 'D-Switch, swipe the switch, Chat Bubble, Dual Pulse, Hop Back', mins: 2, icon: 'chat', route: 'Main' },
  { id: 's3', track: 'Start here', t: 'Two Faces profile', d: 'Separate photo & bio for Glow and Hush', mins: 2, icon: 'user', route: 'EditProfile' },
  { id: 'c1', track: 'Create', t: 'Make your first post', d: `Photo or video, ${LENSES.length} tints, tags, place, sound`, mins: 3, icon: 'image', route: 'NewPost' },
  { id: 'c2', track: 'Create', t: 'Auto Edit a video', d: '15s hook, speed, timed captions with alignment', mins: 3, icon: 'film', route: 'NewPost' },
  { id: 'c3', track: 'Create', t: 'Stories with a timer', d: 'Gone after 1, 6, 12 or 24 hours, Circle only', mins: 2, icon: 'clock', route: 'NewPost', params: { mode: 'story' } },
  { id: 'c4', track: 'Create', t: 'Test in the Loop Lab first', d: 'Real reactions \u2192 Loop Score \u2192 Go-Live Gate', mins: 4, icon: 'loops', route: 'Loops' },
  { id: 'h1', track: 'Hush', t: 'Chat power moves', d: 'Reply, star, pin, edit (15m), unsend (60m), view once, polls, send later, slash commands', mins: 4, icon: 'send', route: 'ChatMain' },
  { id: 'h2', track: 'Hush', t: 'Works offline', d: 'Read saved chats, queue messages & 1 GB files \u2014 Outbox sends them later', mins: 2, icon: 'download', route: 'Outbox' },
  { id: 'h3', track: 'Hush', t: 'Friends & streaks', d: 'Requests, besties, Inner Circle, Friend chain, Wave', mins: 2, icon: 'users', route: 'ChatMain' },
  { id: 'p1', track: 'Safety & privacy', t: 'Privacy Split & last seen', d: 'Who can message you, hidden identity, Ghost Hours', mins: 2, icon: 'lock', route: 'ChatMain' },
  { id: 'p2', track: 'Safety & privacy', t: 'Staying safe in Glow', d: 'Comment Guard, restrict, block, Speak Up', mins: 2, icon: 'shield', route: 'Trust' },
  { id: 'm1', track: 'Earn', t: 'Stash, Backstage Pass & Props', d: 'When LoopVib switches money on in your region', mins: 3, icon: 'wallet', route: 'CashFlow' },
];
export function Learn({ navigation }: any) {
  const both = hushShown() && glowShown(); const LESSONS = ALL_LESSONS.filter(l => (both || !['s2', 's3'].includes(l.id)) && (hushShown() || l.track !== 'Hush') && (glowShown() || l.id !== 'p2') && (hushShown() || l.id !== 'p1') && (!l.route || routeShown(l.route)));
  const st = useSocial(); const done = LESSONS.filter(l => st.lessons.includes(l.id)).length; const tracks = Array.from(new Set(LESSONS.map(l => l.track)));
  return (
    <Screen>
      <Header title={$t("app.screens.LevelUp.level_up", "Level Up")} sub={$t("app.screens.LevelUp.short_lessons", "Short lessons · tap Try it to open the real feature")} />
      <LinearGradient colors={PRISM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.hero}>
        <Ev motionKey="both.r72_shared_lesson_progress_dots" kind="pop" trigger={done}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(22) }}>{done}/{LESSONS.length} {$t("app.screens.LevelUp.lessons_done", "lessons done")}</Text></Ev>
        <View style={{ marginTop: 10 }}><Bar pct={(done / LESSONS.length) * 100} color={sparkOnHero(C.lime)} bg="rgba(255,255,255,0.3)" /></View>
      </LinearGradient>
      {tracks.map(tr => (
        <Section key={tr} title={tr}>
          {LESSONS.filter(l => l.track === tr).map(l => { const on = st.lessons.includes(l.id); return (
            <Card key={l.id} style={{ marginBottom: 8, padding: vsp(10) }}>
              <Row icon={l.icon as any} tint={on ? noGreen('#0D795C') : C.violet} title={l.t} sub={`${l.d} \u00b7 ${l.mins} min`} />
              <View style={{ flexDirection: 'row', gap: 8 }}>
                {l.route ? <Btn small title={$t("app.screens.LevelUp.try_it", "Try it")} icon="play" style={{ flex: 1 }} onPress={() => navigation.navigate(l.route!, l.params)} /> : null}
                <Btn small kind={on ? 'lime' : 'ghost'} icon={on ? 'check' : undefined} title={on ? 'Done' : 'Mark done'} style={{ flex: 1 }} onPress={() => st.doneLesson(l.id)} />
              </View>
            </Card>); })}
        </Section>))}
    </Screen>
  );
}
const s = liveSheet(() => StyleSheet.create({ hero: { borderRadius: 24, padding: vsp(20), marginBottom: 16 } }));
