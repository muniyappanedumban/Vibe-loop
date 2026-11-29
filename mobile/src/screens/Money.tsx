import React, { useEffect, useState } from 'react';
import { useFocusEffect } from '@react-navigation/native';
import { call } from '../lib/api';
import { isVideoUrl, posterOf } from '../lib/uploads';
import { View, Text, StyleSheet, Pressable, ScrollView } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Rect } from 'react-native-svg';
import { C, PRISM, R, S, T, VIVID } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, ScoreRing, Thumb, Avatar, Section, Row, Field, Toggle, NotReady, useToast, IconBtn, Segmented, LoadState } from '../components/UI';
import { ProfileHero } from '../components/ProfileHero';
import { GetStartedCard } from './GetStarted';
import { Icon } from '../components/Icon';
import { useStore, balanceOf, PLATFORM_FEE } from '../store/useStore';
import { loopScore } from '../lib/score';
import { useSocial, compact } from '../store/useSocial';
import { VibeMoji } from '../components/VibeMoji';
import { ago, money, DAY } from '../lib/util';
import { online } from '../lib/api';
import { switchModule } from '../components/ModuleSwitch';
import { useMoney } from './Money2';
import { openLink } from '../lib/guard';
import { useConfig, useFeature } from '../lib/config';
import { Media } from '../components/Lens';
import { mediaUri } from './Studio';
import { useChat } from '../chat/useChat';
import { Image, Linking } from 'react-native';
import { useSession as useSess } from '../lib/api';
import { publishOnline, payoutOnline } from '../lib/sync';

/** Hold-to-sign: the explicit human approval step that mints a one-time token. */
function SignButton({ title, onSigned, disabled }: { title: string; onSigned: () => void; disabled?: boolean }) {
  const [holding, setHolding] = useState(false);
  return (
    <Pressable disabled={disabled} delayLongPress={900} onPressIn={() => setHolding(true)} onPressOut={() => setHolding(false)} onLongPress={() => { setHolding(false); onSigned(); }} accessibilityRole="button" accessibilityLabel={title} style={{ opacity: disabled ? 0.4 : 1 }}>
      <LinearGradient colors={holding ? ['#2FB67C', '#2FB67C'] : (PRISM as any)} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.sign}>
        <Icon name="fingerprint" color={holding ? C.ink : '#fff'} size={22} />
        <Text style={{ color: holding ? C.ink : '#fff', fontWeight: '700', fontSize: 15 }}>{holding ? 'Keep holding…' : title}</Text>
      </LinearGradient>
    </Pressable>
  );
}

// EM-04 variants.profile: grid (3 across, default) · cover (2 across, bigger) · list (one per row)
const PROFILE_W = (() => { try { const v = require('../theme/applyTheme').TOKENS.social?.variants?.profile; return v === 'list' ? '100%' : v === 'cover' ? '49%' : '32%'; } catch { return '32%'; } })() as any;
export function Profile({ navigation }: any) {
  const st = useStore(); const so = useSocial(); const moneyOn = useMoney(); const adsOn = useMoney('ads'); const prof = useChat(s => s.profile); const base = useSess(s => s.apiUrl); const screensCfg = useConfig(s => s.cfg.screens); const scr = (k: string) => screensCfg[k] !== false; const feats = useConfig(s => s.cfg.features);
  const menuCfg = useConfig(s => (s.cfg as any).menus?.profile) as any[] | undefined; const strings = useConfig(s => (s.cfg as any).languages?.strings) as Record<string, string> | undefined;
  // same switches the hard-coded rows use: money for Cash Flow, screen switches, follow requests and live camera features
  const gateRoute = (it: any) => !it.route ? true : it.route === 'CashFlow' ? moneyOn : it.route === 'FollowRequests' ? feats.followRequests !== false : it.route === 'LiveCamera' ? feats.liveCamera !== false : scr(it.route);
  const released = st.loops.filter(l => l.status === 'released').length; const personasOn = useFeature('personas'); const reelOn = useFeature('lifeReel');
  // Signed in: the Drops grid + counts come from the server (/users/me/posts), not the local feed cache.
  const [srv, setSrv] = useState<{ items: any[]; user: any } | null>(null);
  const [postsLoading, setPostsLoading] = useState(false); const [postsErr, setPostsErr] = useState<string | null>(null);
  const loadPosts = React.useCallback(() => { if (!online()) return; setPostsLoading(true); call<any>('GET', '/users/me/posts').then(r => { setSrv(r); setPostsErr(null); }).catch((e: any) => setPostsErr(e?.message || 'Could not load your Drops')).finally(() => setPostsLoading(false)); }, []);
  useFocusEffect(React.useCallback(() => { loadPosts(); }, [so.posts.length, loadPosts]));
  const local = so.posts.filter(p => p.mine);
  const mine = srv ? srv.items : local;
  const [tab, setTab] = useState<'all' | 'motion' | 'photo'>('all');
  const grid = tab === 'all' ? mine : mine.filter((p: any) => (tab === 'motion' ? p.kind === 'motion' || p.mediaKind === 'video' : p.kind === 'photo' || p.kind === 'carousel')); const dropCount = srv?.user?.posts ?? mine.length;
  const acct = useSess(x => x.accounts.find(a => a.id === x.activeId));
  const [hl, setHl] = useState<any[]>([]);  // real highlights (saved Blinks); the old hard-coded "Forever Sparks" row is gone
  const [hlErr, setHlErr] = useState<string | null>(null);
  const loadHl = React.useCallback(() => { if (online()) call<any[]>('GET', '/users/me/highlights').then(r => { setHl((r ?? []).filter(h => h.count > 0)); setHlErr(null); }).catch((e: any) => setHlErr(e?.message || 'Could not load Glints')); }, []);
  useFocusEffect(React.useCallback(() => { loadHl(); }, [loadHl]));  // refresh after saving a highlight elsewhere
  const pullMe = async () => {   // rejects if your Drops can't load; Glints are optional (switch may be off)
    if (!online()) return;
    const [r, h] = await Promise.all([call<any>('GET', '/users/me/posts'), call<any[]>('GET', '/users/me/highlights').catch(() => null)]);
    setSrv(r); setPostsErr(null); if (h) { setHl(h.filter(x => x.count > 0)); setHlErr(null); }
  };
  return (
    <Screen pad={false} onRefresh={pullMe}>
      <ProfileHero tag="CREATOR" onStat={k => navigation.navigate('FollowList', { uid: useSess.getState().activeId, tab: k === 'following' ? 'following' : 'followers', name: 'You' })}
        user={{ name: prof?.name ?? acct?.name ?? st.user.name, handle: prof?.handle ?? acct?.handle ?? st.user.handle, hue: acct?.hue ?? 280, avatar: prof?.avatar_social ?? srv?.user?.avatar, cover: prof?.cover ?? srv?.user?.cover,
          profileVideo: prof?.profile_video ?? srv?.user?.profileVideo, pronouns: prof?.pronouns, posts: dropCount, followers: srv?.user?.followers ?? 0, following: srv?.user?.following ?? so.following.length }}
        top={<><IconBtn dark name="search" label="Search" onPress={() => navigation.navigate('Search')} /><IconBtn dark name="gear" label="Settings" onPress={() => navigation.navigate('SettingsHub')} /></>} />
      <View style={{ paddingHorizontal: 20 }}>
        <Text style={[T.body, { marginTop: 8, lineHeight: 20 }]}>{prof?.social_bio || so.bio}</Text>
        {(prof?.links?.length || (moneyOn && feats.store)) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
          {(prof?.links ?? []).map((l: string) => <Chip key={l} icon="link" label={l.replace(/^https?:\/\//, '').slice(0, 28)} onPress={() => Linking.openURL(/^https?:/.test(l) ? l : 'https://' + l).catch(() => {})} />)}
          {moneyOn && feats.store ? <Chip icon="shop" label="My Stash" onPress={() => navigation.navigate('Stash')} /> : null}</View> : null}
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 14 }}>
          <Btn small title="Edit profile" kind="ink" style={{ flex: 1 }} onPress={() => navigation.navigate('EditProfile')} />
          {personasOn && online() ? <IconBtn name="users" label="Personas" onPress={() => navigation.navigate('Personas')} /> : null}
          {reelOn && online() ? <IconBtn name="spark" label="LifeReel" onPress={() => navigation.navigate('LifeReel')} /> : null}
          {adsOn && online() ? <IconBtn name="chart" label="Promote my profile" onPress={() => navigation.navigate('BusinessCampaignNew', { kind: 'profile_promotion' })} /> : null}
          <Btn small title="New Drop" icon="plus" style={{ flex: 1 }} onPress={() => navigation.navigate('NewPost')} />
        </View>
        <GetStartedCard navigation={navigation} />
        {hl.length ? <Section title="Highlights" action="Manage" onAction={() => navigation.navigate('Highlights')}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 14 }}>{hl.map(h => (
            <Pressable key={h.id} style={{ alignItems: 'center', width: 72 }} onPress={() => navigation.navigate('Highlights')} accessibilityRole="button" accessibilityLabel={`Highlight ${h.title}`}>
              <LinearGradient colors={VIVID as any} style={{ width: 66, height: 66, borderRadius: 33, padding: 3 }}><View style={{ flex: 1, borderRadius: 30, backgroundColor: `hsl(${h.hue ?? 260}, 60%, 55%)`, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: C.bg }}><Icon name="star" size={20} color="#fff" /></View></LinearGradient>
              <Text style={{ fontSize: 11, fontWeight: '700', marginTop: 4 }} numberOfLines={1}>{h.title}</Text></Pressable>))}</ScrollView>
        </Section> : hlErr ? <LoadState err={hlErr} onRetry={loadHl} /> : online() ? <Pressable onPress={() => navigation.navigate('Highlights')} style={{ marginTop: S.lg }} accessibilityRole="button"><Text style={{ color: C.violet, fontWeight: '700' }}>+ Save your Blinks as Glints</Text></Pressable> : null}
        <Segmented style={{ marginTop: S.lg }} options={[{ key: 'all', label: 'Drops' }, { key: 'motion', label: 'Flicks' }, { key: 'photo', label: 'Photos' }]} value={tab} onChange={setTab} />
        <Section title={`${tab === 'motion' ? 'Flicks' : tab === 'photo' ? 'Photos' : 'Drops'} · ${tab === 'all' ? dropCount : grid.length}`}>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{grid.map(p => (
            <Pressable key={p.id} style={{ width: PROFILE_W }} accessibilityRole="button" accessibilityLabel={`Open Drop ${p.text.slice(0, 20)}`} onPress={() => online() && navigation.navigate('Comments', { id: p.id })}>{p.kind === 'thought' ? <View style={[s.gridT, { backgroundColor: p.bg ?? C.violet }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: 11 }} numberOfLines={5}>{p.text}</Text></View> : <View><Media uri={(p as any).mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? posterOf(p) : mediaUri(p.mediaUrl)} hue={p.hue} lens={p.lens} h={150} radius={6} />{(p as any).mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? <View style={s.play}><Icon name="play" size={12} color="#fff" /></View> : null}</View>}</Pressable>))}</View>
          {postsErr ? <LoadState err={postsErr} onRetry={loadPosts} /> : !srv && postsLoading ? <LoadState loading /> : !mine.length ? <Text style={T.small}>Your Drops show up here. Tap + to make your first one.</Text> : null}
        </Section>
        {menuCfg?.length ? <Card style={{ marginTop: S.lg }}>
          {/* EM-05 #354: the admin's profile menu (same rows as below by default); per-item switches still apply */}
          {menuCfg.filter((it: any) => it.enabled !== false && gateRoute(it)).sort((a: any, b: any) => (a.order ?? 0) - (b.order ?? 0)).map((it: any) =>
            <Row key={it.key} icon={(it.icon as any) || 'spark'} title={strings?.[`menu.profile.${it.key}`] ?? it.label} tint={it.route === 'SettingsHub' ? C.inkSoft : C.violet}
              onPress={() => it.action === 'openHush' ? switchModule(navigation, 'chat') : it.url ? openLink(it.url) : it.route && navigation.navigate(it.route)} />)}
        </Card> : <Card style={{ marginTop: S.lg }}>
          {moneyOn ? <Row icon="cash" title="Cash Flow" sub="Kiosk · Backstage Pass · Props" onPress={() => navigation.navigate('CashFlow')} tint={C.violet} /> : null}
          {scr('CreatorHub') ? <Row icon="wand" title="Creator Studio" sub="Loop Lab, Cut Room, Brain Map, Bag Check & more" onPress={() => navigation.navigate('CreatorHub')} tint={C.violet} /> : null}
          <Row icon="chart" title="Insights" sub="Views, reactions & shares on your Drops" onPress={() => navigation.navigate('Growth')} tint="#2B7BF0" />
          <Row icon="chat" title="Open Hush" sub="Your messages live in Hush" onPress={() => switchModule(navigation, 'chat')} tint="#0D795C" />
          <Row icon="clock" title="Scheduled" sub="Drops set to go live later" onPress={() => navigation.navigate('Scheduled')} tint={C.violet} />
          <Row icon="bookmark" title="Saved" sub="Saved Drops & collections" onPress={() => navigation.navigate('SaveStack')} />
          {scr('Vault') ? <Row icon="bookmark" title="Keepers" sub="Quick-saved Drops" onPress={() => navigation.navigate('Vault')} /> : null}
          {feats.followRequests !== false ? <Row icon="users" title="Follow Knocks" sub="Approve followers for your private profile" onPress={() => navigation.navigate('FollowRequests')} /> : null}
          {feats.liveCamera !== false ? <Row icon="camera" title="Live Lens" sub="Live camera with lenses" onPress={() => navigation.navigate('LiveCamera')} /> : null}
          <Row icon="heart" title="Love Trail" sub="Everything you reacted to" onPress={() => navigation.navigate('LoveTrail')} tint={C.pink} />
          <Row icon="smile" title="Mood Drop" sub="Today's vibe · 24h" onPress={() => navigation.navigate('MoodDrop')} tint={C.tangerine} />
          <Row icon="shield" title="Privacy & Safety" onPress={() => navigation.navigate('Trust')} tint={C.danger} />
          {scr('Learn') ? <Row icon="book" title="Level Up" sub="Short lessons" onPress={() => navigation.navigate('Learn')} tint="#0D795C" /> : null}
          {scr('Features') ? <Row icon="star" title="What's In" sub="Every feature and its status" onPress={() => navigation.navigate('Features')} /> : null}
          <Row icon="bulb" title="Help & Support" sub="Help Hub, House Rules, Privacy Promise, SOS Lane" onPress={() => navigation.navigate('ContentHub')} />
          <Row icon="gear" title="Control Room" onPress={() => navigation.navigate('SettingsHub')} tint={C.inkSoft} />
        </Card>}
      </View>
    </Screen>
  );
}

const s = StyleSheet.create({
  sign: { height: 60, borderRadius: 999, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10 },
  prof: { borderRadius: 32, padding: 18, overflow: 'hidden' },
  glow: { position: 'absolute', width: 260, height: 260, borderRadius: 130, backgroundColor: C.pink, opacity: 0.22, left: -80, bottom: -120 },
  cover: { height: 170, paddingTop: 50, paddingHorizontal: 20 },
  mood: { position: 'absolute', right: -6, bottom: -4, backgroundColor: C.bg, borderRadius: 20, padding: 2 },
  hl: { width: 64, height: 64, borderRadius: 32, borderWidth: 2, borderColor: C.line, backgroundColor: C.surface, alignItems: 'center', justifyContent: 'center' },
  play: { position: 'absolute', top: 6, right: 6, backgroundColor: 'rgba(0,0,0,0.5)', borderRadius: 10, padding: 4 },
  gridT: { height: 150, borderRadius: 14, padding: 10, justifyContent: 'center' },
  go: { width: 52, height: 52, borderRadius: 18, backgroundColor: C.lime, alignItems: 'center', justifyContent: 'center' },
  bal: { borderRadius: 30, padding: 20 },
});
