import { useSearchRoute } from '../lib/searchPage';
import { LoopPrint } from '../engines/LoopPrint';
import { MoneyTop, useMoneyTop } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { skyHero, noGreen, onSpark, sparkOnHero } from '../theme/skylineTheme';
import { Ev } from '../lib/motionEvent';
import { EmptyArt } from '../components/EmptyArt';
import { hushShown } from '../lib/sides';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';
import { Lx } from '../lib/lexicon';
import { t as $t } from '../lib/config';
import { greeting } from '../lib/delight';
import { sectionOn } from '../lib/sectionSwitches';
import React, { useEffect, useMemo, useState } from 'react';
import { View, Text, ScrollView, Pressable, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, IconBtn, Card, ScoreRing, Avatar, Thumb, Section, Tag, DemoTag, Bar } from '../components/UI';
import { Icon, IconName } from '../components/Icon';
import { Vibe } from '../components/Vibe';
import { Fx, useMotion } from '../lib/motion';
import { useStore } from '../store/useStore';
import { loopScore, breakdown } from '../lib/score';
import { ago, money } from '../lib/util';
import { DSwitch, openNotice, switchModule } from '../components/ModuleSwitch';
import { useFeature, useT, useConfig, loadConfig, langPacksOn, useShownLang } from '../lib/config';
import { Header } from '../components/UI';
import { call, online } from '../lib/api';
import { scope, same } from '../lib/accountScope';
import { glowUnread } from '../lib/counts';
import { CreatorHubCards } from './CreatorHubCards';   // creatorHubCards (OFF): week, failed posts, brand work due, money
import { HandyRow } from '../handy/Row';

/** Creator Studio dashboard (the original LoopVib command centre). Every tile respects admin Screen Switches. */
export default function CreatorHub({ navigation }: any) {
  const looped = useMoneyTop();
  const sky = useSkyline('glow');   // Skyline: the lime label turns accent blue and vanished on the blue hero; OFF = C.lime
  const moEnter = useMotion('both.r132_screen_creator_dashboard_enter');   // R132 (OFF until the admin)
  const screensCfg = useConfig(s => s.cfg.screens); const feats = useConfig(s => s.cfg.features); const on = (k: string) => screensCfg[k] !== false && sectionOn(k, feats as any);
  const st = useStore(); const showSwitch = useFeature('dswitch'); const tr = useT(); const banner = useConfig(s => s.cfg.banner); const lang = useShownLang();
  const unread = glowUnread(st.notices as any);
  const live = st.loops.filter(l => l.status === 'testing');
  const hero = live[0];
  const sc = hero ? loopScore(hero) : null;
  const b = hero ? breakdown(hero) : null;
  const ready = st.loops.filter(l => l.status === 'testing' && (loopScore(l) ?? 0) >= l.minScore);
  const [bal, setBal] = useState<number | null>(null);   // the server's ledger, in rupees; hidden until it answers
  useEffect(() => { if (!online()) return; let alive = true; const who = scope(); call<any>('GET', '/me/earnings').then(r => { if (alive && same(who) && typeof r?.available === 'number') setBal(r.available / 100); }).catch(() => {}); return () => { alive = false; }; }, []);
  const hr = new Date().getHours();
  const [greetKey, greet] = greeting(hr, Math.floor(Date.now() / 86_400_000), useFeature('delight'));   // M87: varied while features.delight is on
  const quick0: { icon: IconName; label: string; route: string; colors: [string, string] }[] = [
    { icon: 'loops', label: 'New Loop', route: 'NewLoop', colors: skyHero(['#5B4CF5', '#4A3CE0']) },
    { icon: 'wand', label: 'Idea Engine', route: 'Copilot', colors: skyHero(['#1B2F86', '#0E1838']) },
    { icon: 'mic', label: 'Sound Booth', route: 'Audio', colors: skyHero(['#1B2F86', '#0E1838']) },
  ];
  const quick = quick0.filter(q => on(q.route));
  const find = useSearchRoute();
  const more: { icon: IconName; label: string; route: string }[] = ([
    { icon: 'loops', label: 'Loop Lab', route: 'Loops' }, { icon: 'library', label: 'Locker', route: 'Library' }, { icon: 'graph', label: 'Brain Map', route: 'Memory' },
    { icon: 'archive', label: 'Flop Files', route: 'Archive' }, { icon: 'wallet', label: 'Bag Check', route: 'Earnings' }, { icon: 'spark', label: 'Tools', route: on('StudioHub') ? 'StudioHub' : 'CreateHub' },
    { icon: 'live', label: 'Live Lane', route: 'Live' }, { icon: 'chart', label: 'Insights', route: on('CreatorInsights') ? 'CreatorInsights' : 'Growth' }, { icon: 'smile', label: 'VibeMoji', route: 'Emoji' },
    ...((feats as any).stickerStore === true ? [{ icon: 'layers', label: 'Sticker packs', route: 'StickerStore' }] : []), { icon: 'book', label: 'Level Up', route: 'Learn' }, { icon: 'star', label: "What's In", route: 'Features' },
  ] as { icon: IconName; label: string; route: string }[]).filter(m => on(m.route));
  return (
    <Screen>
      <Fx on={moEnter} kind="rise"><Header title={$t("app.screens.CreatorHub.creator_studio", "Creator Studio")} sub={$t("app.screens.CreatorHub.test_edit_learn_and_earn", "Test, edit, learn and earn")} /></Fx>
      {banner && typeof banner !== 'string' && banner.suggestLang !== lang ? (
        <Card style={{ marginBottom: 14, flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: C.violetSoft, borderColor: C.violetSoft }}>
          <Icon name="globe" color={C.violet} /><Text style={[T.body, { flex: 1 }]}>{banner.text}</Text>
          {banner.suggestLang && online() && langPacksOn(useConfig.getState().cfg.features as any) ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => call('PATCH', '/me/profile', { lang: banner.suggestLang }).then(loadConfig)} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.CreatorHub.switch", "Switch")}</Text></Pressable> : null}
        </Card>) : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Avatar name={st.user.name} hue={280} size={46} ring />
        <View style={{ flex: 1 }}>
          <Text style={T.small}>{tr(greetKey, greet)},</Text>
          <Text style={[T.h3, { fontSize: vfs(19) }]}>{st.user.name.split(' ')[0]} </Text>
        </View>
        <IconBtn name="search" label={$t("app.screens.CreatorHub.search", "Search")} onPress={() => navigation.navigate(find)} />
        <IconBtn name="bell" label={$t("app.screens.CreatorHub.notifications", "Notifications")} badge={unread} onPress={() => navigation.navigate('Notifications')} />
      </View>

      {hero ? (
        <Pressable accessibilityRole="button" onPress={() => navigation.navigate('LoopDetail', { id: hero.id })} style={{ marginTop: S.xl }}>
          <LinearGradient colors={skyHero(['#1B2F86', '#0E1838'])} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.hero}>
            {looped ? <><LoopPrint who={hero.title} set="loopvib" /><View style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(10,15,30,0.86)' }]} /></> : <View style={s.heroGlow} />}
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <View style={s.liveDot} /><Text style={{ color: sky ? sky.c.onAccent : C.lime, fontWeight: '700', fontSize: vfs(12), letterSpacing: 1 }}>{$t("app.screens.CreatorHub.live_loop", "LIVE LOOP")}</Text>
              <View style={{ flex: 1 }} />{hero.demo ? <DemoTag /> : null}
            </View>
            <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: 14, gap: 16 }}>
              <View style={{ flex: 1 }}>
                <Text style={{ color: '#fff', fontSize: vfs(22), fontWeight: '700', letterSpacing: -0.6 }} numberOfLines={2}>{hero.title}</Text>
                <Text style={{ color: 'rgba(255,255,255,0.6)', marginTop: 6, fontWeight: '600' }}>{hero.members.length} {$t("app.screens.CreatorHub.members_opened", "members · opened")} {ago(hero.openedAt)}</Text>
                <View style={{ flexDirection: 'row', gap: 6, marginTop: 14 }}>
                  {(['share', 'forme', 'work', 'skip'] as const).map(k => (
                    <View key={k} style={s.vibeCount}><Vibe kind={k} size={22} /><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{b?.[k] ?? 0}</Text></View>
                  ))}
                </View>
              </View>
              <ScoreRing score={sc} size={112} dark target={hero.minScore} />
            </View>
            <View style={{ marginTop: 16 }}>
              <Bar pct={((b?.total ?? 0) / Math.max(1, hero.members.length)) * 100} color={sparkOnHero(C.lime)} bg="rgba(255,255,255,0.12)" />
              <Text style={{ color: 'rgba(255,255,255,0.6)', fontSize: vfs(12), fontWeight: '700', marginTop: 6 }}>{sayWith($t('app.screens.CreatorHub.of_x', "{y} of {x} members reacted · target"), hero.members.length, b?.total ?? 0)} {hero.minScore}</Text>
            </View>
          </LinearGradient>
        </Pressable>
      ) : (
        <Card style={{ marginTop: S.xl }} onPress={() => navigation.navigate('NewLoop')}><EmptyArt k="both.r132_screen_creator_dashboard_empty_art" icon="spark" /><Text style={T.h3}>{$t("app.screens.CreatorHub.no_live_loop", "No live Loop")}</Text><Text style={T.small}>{$t("app.screens.CreatorHub.start_one_to_collect_real_reactions", "Start one to collect real reactions.")}</Text></Card>
      )}

      <View style={{ flexDirection: 'row', gap: 10, marginTop: S.lg }}>
        {quick.filter(q => on(q.route)).map(q => (
          <Pressable key={q.label} onPress={() => navigation.navigate(q.route)} style={{ flex: 1, alignItems: 'center' }} accessibilityRole="button" accessibilityLabel={q.label}>
            <LinearGradient colors={q.colors} style={s.quick}><Icon name={q.icon} size={24} color="#fff" /></LinearGradient>
            <Text style={{ fontWeight: '700', fontSize: vfs(12), marginTop: 6, color: C.ink }}><Lx s={q.label} /></Text>
          </Pressable>
        ))}
      </View>

      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.lg }}>
        {more.filter(m => on(m.route) && (!m.route.startsWith('__') || hushShown())).map(m => (
          <Pressable key={m.label} onPress={() => (m.route === '__chat' ? switchModule(navigation, 'chat') : m.route === '__hoods' ? switchModule(navigation, 'chat', { screen: 'ChatMain' }) : navigation.navigate(m.route))} style={s.more} accessibilityRole="button" accessibilityLabel={m.label}>
            <Icon name={m.icon} size={18} color={C.violet} /><Text style={{ fontWeight: '700', fontSize: vfs(11), color: C.ink, marginTop: 4 }}><Lx s={m.label} /></Text>
          </Pressable>))}
      </View>

      <CreatorHubCards navigation={navigation} />

      {ready.length || st.notices.some(n => n.kind === 'approval' && !n.read) ? <Section title={$t("app.screens.CreatorHub.on_your_plate", "On your plate")} action={`${ready.length + st.notices.filter(n => n.kind === 'approval' && !n.read).length} items`}>
        {ready.map(l => (
          <Card key={l.id} style={{ marginBottom: 10, flexDirection: 'row', alignItems: 'center', gap: 12 }} onPress={() => navigation.navigate('ReleaseGate', { id: l.id })}>
            <View style={[s.pendIcon, { backgroundColor: C.mintSoft }]}><Icon name="shield" color={noGreen('#0D795C')} /></View>
            <View style={{ flex: 1 }}><Text style={T.h3}>{$t("app.screens.CreatorHub.ready_for_release_gate", "Ready to publish")}</Text><Text style={T.small}>{l.title} {$t("app.screens.CreatorHub.cleared", "cleared")} {l.minScore}</Text></View>
            <Icon name="chevron" color={C.inkSoft} />
          </Card>
        ))}
        {st.notices.filter(n => n.kind === 'approval' && !n.read).slice(0, 2).map(n => (
          <Card key={n.id} style={{ marginBottom: 10, flexDirection: 'row', alignItems: 'center', gap: 12 }} onPress={() => { st.readNotice(n.id); if (n.route) openNotice(navigation, n as any); }}>
            <View style={[s.pendIcon, { backgroundColor: C.violetSoft }]}><Icon name="fingerprint" color={C.violet} /></View>
            <View style={{ flex: 1 }}><Text style={T.h3}>{n.title}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{n.body}</Text></View>
            <Icon name="chevron" color={C.inkSoft} />
          </Card>
        ))}
      </Section> : null}

      {st.loops.length ? <Section title={$t("app.screens.CreatorHub.drafts_in_the_lab", "Drafts in the Lab")} action="Loop Lab" onAction={() => navigation.navigate('Loops')}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 12 }} style={{ marginHorizontal: -20 }}>
          <View style={{ width: 8 }} />
          {st.loops.flatMap(l => l.drafts.map(d => ({ l, d }))).slice(0, 6).map(({ l, d }) => {
            const v = loopScore(l, d.version);
            return (
              <Pressable accessibilityRole="button" key={l.id + d.version} onPress={() => navigation.navigate('LoopDetail', { id: l.id })}>
                <Thumb hue={d.hue} w={132} h={196} label={d.title}>
                  <View style={s.thumbTop}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(11) }}>{d.version}</Text></View>
                  <View style={s.thumbScore}><Text style={{ fontWeight: '700', fontSize: vfs(12), color: onSpark(C.ink) }}>{v ?? '—'}</Text></View>
                </Thumb>
              </Pressable>
            );
          })}
          <View style={{ width: 8 }} />
        </ScrollView>
      </Section> : null}

      {st.insights.length ? <Section title={$t("app.screens.CreatorHub.brain_map_nudge", "Brain Map nudge")}>
        <Card style={{ flexDirection: 'row', gap: 12 }} onPress={on('Memory') ? () => navigation.navigate('Memory') : undefined}>
          <LinearGradient colors={skyHero(PRISM as any)} style={s.ai}><Icon name="spark" size={20} color="#fff" /></LinearGradient>
          <View style={{ flex: 1 }}>
            <Text style={[T.body, { lineHeight: 20 }]}>{st.insights[0]?.text}</Text>
            <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CreatorHub.from_your_own_loop_history", "From your own Loop history ·")} {st.insights[0]?.source}</Text>
          </View>
        </Card>
      </Section> : null}

      {bal !== null ? <Section title={$t("app.screens.CreatorHub.bag_check", "Bag Check")} action="Open" onAction={() => navigation.navigate('Earnings')}>
        <MoneyTop who="earn" label={$t("app.screens.CreatorHub.available_balance", "Available balance")} amount={money(bal!)}><Card style={{ flexDirection: 'row', alignItems: 'center' }}>
          <View style={{ flex: 1 }}><Text style={T.small}>{$t("app.screens.CreatorHub.available_balance", "Available balance")}</Text><Ev motionKey="glow.r132_creators_dash_earn_count" kind="rise"><Text style={[T.h1, { marginTop: 2 }]}>{money(bal!)}</Text></Ev></View>
        </Card></MoneyTop>
      </Section> : null}
      <HandyRow sec="creator" ids={['what-my-work-costs', 'good-partner', 'when-do-i-reach-it', 'contract-red-pen']} navigation={navigation} />
    </Screen>
  );
}
const s = liveSheet(() => StyleSheet.create({
  hero: { borderRadius: 30, padding: vsp(20), overflow: 'hidden' },
  heroGlow: { position: 'absolute', right: -60, top: -60, width: 220, height: 220, borderRadius: 110, backgroundColor: C.pink, opacity: 0.25 },
  liveDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: sparkOnHero(C.lime) },
  vibeCount: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: 'rgba(255,255,255,0.08)', borderRadius: 999, paddingRight: vsp(9), paddingLeft: vsp(3), paddingVertical: vsp(3) },
  quick: { width: 64, height: 64, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
  pendIcon: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center' },
  thumbTop: { position: 'absolute', top: 10, left: 10, backgroundColor: 'rgba(18,15,36,0.5)', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(3) },
  thumbScore: { position: 'absolute', top: 10, right: 10, backgroundColor: C.lime, borderRadius: 10, paddingHorizontal: vsp(8), paddingVertical: vsp(3) },
  more: { width: '23%', alignItems: 'center', paddingVertical: vsp(10), borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },
  ai: { width: 42, height: 42, borderRadius: 14, alignItems: 'center', justifyContent: 'center' },
}));
