import { PhoneAllows } from '../components/PhoneAllows';
import { AlsoHere } from '../components/AlsoHere';
import { MoneyTop } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import { hueGround } from '../lib/contrast';
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { plainKind } from '../lib/plainState';
import { useSwitch, useConfig } from '../lib/config';
import { QuietHead } from '../engines/QuietLook';
import { goTo } from '../lib/guard';
import { useSectionOn } from '../lib/useSection';
import { liveSheet } from '../theme/liveSheet';
import { sectionOn } from '../lib/sectionSwitches';
import { MoModal } from '../lib/motion';
import { t as $t } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { usePulled } from '../lib/usePulled';
import { CollapsibleSection } from '../components/Collapsible';
// vibeloop3 feature screens: Wellbeing, Blink archive + highlights, Creator insights, Privacy dashboard, Copyright.
// All talk to the server (signed in only); offline they show a short explanation instead of fake data.
import { TravelKept } from './Travel';
import { TrialsRow } from './TrialVideos';
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, Pressable, StyleSheet, Image } from 'react-native';
import { mediaUri } from '../lib/mediaUri';
import { isVideoUrl } from '../lib/uploads';
import { VideoClip } from '../components/VideoClip';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Mo } from '../lib/motionKit';
import { Screen, Header, Card, Btn, Field, Row, Toggle, Chip, Bar, Section, Tag, useToast, LoadError, LoadState } from '../components/UI';
import { call, online } from '../lib/api';
import { useNewest } from '../lib/newest';
import { lexText } from '../lib/lexicon';
import { ago } from '../lib/util';
import { countWord } from '../lib/glowGaps';
import { ActiveHoursCard } from './GlowCreator';
import { date, rupees, num } from '../lib/locale';
import { count } from '../lib/plural';

function useLoad<X>(path: string | null, deps: any[] = []) {
  const [data, setData] = useState<X | null>(null); const [err, setErr] = useState(''); const ask = useNewest();
  const load = useCallback(() => {
    if (!path) return;
    if (!online()) { setErr('Sign in to use this.'); return; }
    ask(call<X>('GET', path), d => { setData(d); setErr(''); }, e => setErr(e.message));
  }, [path, ...deps]);
  usePulled(load);
  useFocusEffect(load);
  return { data, err, reload: load, setData };
}
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: 24 }]}>{text}</Text>;
const fmtMin = (m: number) => (m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${m}m`);
const money = (minor: number, cur = 'INR') => rupees(minor, cur === 'INR' ? '₹' : cur + ' ');
const hhmm = (min: number) => `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;

// ---------------------------------------------------------------- Wellbeing
const LIMITS = [0, 30, 60, 90, 120, 180];
const BREAKS = [0, 20, 30, 45, 60];
const BEDTIMES: { label: string; v: { startMin: number; endMin: number } | null }[] = [
  { label: 'Off', v: null }, { label: '22:00–06:30', v: { startMin: 1320, endMin: 390 } }, { label: '23:00–07:00', v: { startMin: 1380, endMin: 420 } }, { label: '00:00–08:00', v: { startMin: 0, endMin: 480 } },
];
export function Wellbeing() {
  const [span, setSpan] = useState<7 | 30>(7);
  const prefs = useLoad<any>('/me/wellbeing'); const st = useLoad<any>(`/me/wellbeing/status?days=${span}`);
  const { toast, show } = useToast();
  const save = async (patch: any) => {
    try { prefs.setData(await call('PUT', '/me/wellbeing', patch)); st.reload(); show('Saved'); } catch (e: any) { show(e.message, 'err'); }
  };
  const p = prefs.data; const s = st.data;
  if (prefs.err || (st.err && !s)) return <Screen><Header title={$t("app.screens.Insights.wellbeing", "Wellbeing")} /><LoadState err={prefs.err || st.err} onRetry={() => { prefs.reload(); st.reload(); }} /></Screen>;
  if (!p || !s) return <Screen><Header title={$t("app.screens.Insights.wellbeing", "Wellbeing")} /><Empty text="Loading…" /></Screen>;
  const max = Math.max(1, ...s.days.map((d: any) => d.minutes), p.dailyLimitMin || 0);
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.wellbeing", "Wellbeing")} sub={$t("app.screens.Insights.your_time_your_rules_only_you_can_see_th", "Your time, your rules. Only you can see this.")} />
      <Card>
        <Text style={T.tiny}>{$t("app.screens.Insights.today", "TODAY")}</Text>
        <Text style={[T.h1, { marginTop: 4 }]}>{fmtMin(s.minutesToday)}</Text>
        <Text style={T.small}>{p.dailyLimitMin ? `of your ${fmtMin(p.dailyLimitMin)} daily limit` : 'No daily limit set'} · 7-day average {fmtMin(s.averageMin)}</Text>
        {p.dailyLimitMin ? <Mo motionKey="both.r72_shared_screen_time_ring" style={{ marginTop: 10 }}><Bar pct={Math.min(100, (100 * s.minutesToday) / p.dailyLimitMin)} color={s.limitReached ? C.danger : C.violet} /></Mo> : null}
        {s.nudges.map((n: string) => <Mo key={n} motionKey="both.r72_shared_take_a_break_fade"><Text style={[T.body, { marginTop: 8, color: s.limitReached ? C.danger : C.ink }]}>{n}</Text></Mo>)}
        <View style={[st2.chips, { marginTop: 10 }]}>{([7, 30] as const).map(n => <Chip key={n} label={`${n} days`} active={span === n} onPress={() => setSpan(n)} />)}</View>
        {s.split && (s.split.glow || s.split.hush) ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Insights.last", "Last")} {span} {$t("app.screens.Insights.days_glow", "days · Glow")} {fmtMin(s.split.glow)} · Hush {fmtMin(s.split.hush)}{s.busiestDay ? ` · busiest day ${s.busiestDay.slice(5)}` : ''}</Text> : null}
        <View style={st2.week}>
          {s.days.map((d: any) => (
            <View key={d.day} style={{ flex: 1, alignItems: 'center' }} accessibilityLabel={`${d.day}: ${fmtMin(d.minutes)}`}>
              <View style={{ height: 70, justifyContent: 'flex-end' }}><View style={{ width: span === 7 ? 14 : 6, borderRadius: span === 7 ? 7 : 3, height: Math.max(4, (70 * d.minutes) / max), backgroundColor: d.day === s.today ? C.violet : C.line }} /></View>
              {span === 7 || Number(d.day.slice(8)) % 5 === 0 ? <Text style={[T.tiny, { marginTop: 4 }]}>{d.day.slice(8)}</Text> : null}
            </View>
          ))}
        </View>
      </Card>
      <CollapsibleSection screen="Wellbeing" id="daily-limit" index={0} title={$t("app.screens.Insights.daily_limit", "Daily limit")}>
        <View style={st2.chips}>{LIMITS.map(m => <Chip key={m} label={m ? fmtMin(m) : 'Off'} active={p.dailyLimitMin === m} onPress={() => save({ dailyLimitMin: m })} />)}</View>
      </CollapsibleSection>
      <CollapsibleSection screen="Wellbeing" id="take-a-break-reminder" index={1} title={$t("app.screens.Insights.take_a_break_reminder", "Take-a-break reminder")}>
        <View style={st2.chips}>{BREAKS.map(m => <Chip key={m} label={m ? `Every ${m}m` : 'Off'} active={p.breakReminderMin === m} onPress={() => save({ breakReminderMin: m })} />)}</View>
      </CollapsibleSection>
      <CollapsibleSection screen="Wellbeing" id="bedtime" index={2} title={$t("app.screens.Insights.bedtime", "Bedtime")}>
        <View style={st2.chips}>{BEDTIMES.map(b => {
          const active = b.v ? p.bedtime?.startMin === b.v.startMin && p.bedtime?.endMin === b.v.endMin : !p.bedtime;
          return <Chip key={b.label} label={b.label} active={active} onPress={() => save(b.v ? { bedtime: b.v } : { clearBedtime: true })} />;
        })}</View>
        {p.bedtime ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Insights.quiet_from", "Quiet from")} {sayWith($t('app.screens.Insights.to', "{y} to {x}"), hhmm(p.bedtime.endMin), hhmm(p.bedtime.startMin))}{s.bedtimeNow ? ' · on now' : ''}</Text> : null}
      </CollapsibleSection>
      <Card style={{ marginTop: S.md }}>
        <Row title={$t("app.screens.Insights.quiet_mode", "Quiet mode")} sub={$t("app.screens.Insights.hold_notifications_until_you_turn_this_o", "Hold notifications until you turn this off")} right={<Toggle label={$t("app.screens.Insights.quiet_mode", "Quiet mode")} value={!!p.quietMode} onChange={v => save({ quietMode: v })} />} />
        <Row title={$t("app.screens.Insights.daily_digest", "Daily digest")} sub={$t("app.screens.Insights.one_summary_a_day_instead_of_every_notif", "One summary a day instead of every notification")} right={<Toggle label={$t("app.screens.Insights.daily_digest", "Daily digest")} value={p.digest === 'daily'} onChange={v => save({ digest: v ? 'daily' : 'off' })} />} />
      </Card>
      {toast}
    </Screen>
  );
}

// ---------------------------------------------------------------- Blink archive + highlights
export function BlinkArchive({ navigation }: any) {
  const [items, setItems] = useState<any[]>([]); const [next, setNext] = useState<number | null>(null); const [err, setErr] = useState('');
  const [picked, setPicked] = useState<string[]>([]); const [title, setTitle] = useState(''); const { toast, show } = useToast(); const [loading, setLoading] = useState(true);
  const monthsOn = useSwitch('blinkArchiveMonths');   // R72 slice 3: month headers (OFF = one flat grid)
  const load = (before?: number | null) => {
    if (!online()) { setErr('Sign in to see your archive.'); setLoading(false); return; }
    setErr(''); setLoading(true);
    call<any>('GET', `/me/blinks/archive?limit=30${before ? `&before=${before}` : ''}`).then(r => { setItems(x => (before ? [...x, ...r.items] : r.items)); setNext(r.next); setErr(''); }).catch(e => setErr(e.message)).finally(() => setLoading(false));
  };
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  const toggle = (id: string) => setPicked(p => (p.includes(id) ? p.filter(x => x !== id) : [...p, id]));
  const create = async () => {
    try { await call('POST', '/me/highlights', { title: title.trim() || lexText('Highlights'), sparkIds: picked }); setPicked([]); setTitle(''); show(lexText('Highlight saved to your profile')); navigation.navigate('Highlights'); }
    catch (e: any) { show(e.message, 'err'); }
  };
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.blink_archive", "Blink archive")} sub={$t("app.screens.Insights.every_blink_you_posted_even_after_it_exp", "Every Blink you posted, even after it expired. Only you see this.")} right={<Btn small kind="ghost" title={$t("app.screens.Insights.highlights", "Glints")} onPress={() => navigation.navigate('Highlights')} />} />
      {err ? <LoadState err={err} onRetry={online() ? () => load() : undefined} /> : null}
      {picked.length ? (
        <Card style={{ marginBottom: S.md }}>
          <Field label={`New highlight · ${picked.length} selected`} value={title} onChangeText={setTitle} placeholder={$t("app.screens.Insights.name_it_e_g_goa_trip", "Name it (e.g. Goa trip)")} maxLength={40} />
          <Btn title={$t("app.screens.Insights.save_highlight", "Save highlight")} icon="star" onPress={create} />
        </Card>
      ) : null}
      <View style={st2.grid}>
        {items.map((b, bi) => (
          <React.Fragment key={b.id}>{monthsOn && (bi === 0 || monthOf(items[bi - 1].at) !== monthOf(b.at)) ? <Mo motionKey="glow.r72_blinks_stories_archive_calendar_flip" now style={{ width: '100%', marginTop: bi ? 8 : 0 }}><Text accessibilityRole="header" style={T.tiny}>{monthOf(b.at).toUpperCase()}</Text></Mo> : null}
          <Pressable onPress={() => toggle(b.id)} onLongPress={() => { if (sectionOn('BlinkStickersEdit', useConfig.getState().cfg.features as any)) navigation.navigate('BlinkStickersEdit', { id: b.id }); }} accessibilityRole="button" accessibilityLabel={`Story: ${b.text}`}
            style={[st2.tile, { backgroundColor: hueGround(b.hue) }, picked.includes(b.id) && { borderColor: C.ink, borderWidth: 3 }]}>
            <Text style={st2.tileText} numberOfLines={4}>{b.text}</Text>
            <Text style={st2.tileMeta}>{b.expired ? 'expired' : 'live'} · {ago(b.at)}{b.close ? ' · close' : ''}</Text>
          </Pressable></React.Fragment>
        ))}
      </View>
      {loading && !items.length ? <LoadState loading /> : !items.length && !err ? <Empty text="No stories yet." /> : null}
      {next ? <Btn kind="ghost" title={$t("app.screens.Insights.load_older", "Load older")} onPress={() => load(next)} style={{ marginTop: S.md }} /> : null}
      <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Insights.tap_blinks_to_select_them_for_a_highligh", "Tap Blinks to select them for a highlight. Long-press a live Blink to add stickers.")}</Text>
      {toast}
    </Screen>
  );
}

export function Highlights({ navigation, route }: any) {
  const uid = route?.params?.userId;
  const h = useLoad<any[]>(uid ? `/users/${uid}/highlights` : '/me/highlights', [uid]);
  const { toast, show } = useToast(); const mine = !uid;
  const viewOn = useSwitch('highlightsViewer'); const [watch, setWatch] = useState<any>(null);   // R72 slice 3: tap a cover to watch it (OFF = as before)
  const remove = async (id: string) => { try { await call('DELETE', `/me/highlights/${id}`); h.reload(); show('Removed'); } catch (e: any) { show(e.message, 'err'); } };
  const move = async (id: string, position: number) => { try { await call('PATCH', `/me/highlights/${id}`, { position: Math.max(0, position) }); h.reload(); } catch (e: any) { show(e.message, 'err'); } };
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.highlights", "Glints")} sub={mine ? 'Collections of your stories shown on your profile' : 'Pinned stories'} right={mine ? <Btn small title={$t("app.screens.Insights.new", "New")} icon="plus" onPress={() => navigation.navigate('BlinkArchive')} /> : undefined} />
      {h.err ? <LoadError msg={h.err} onRetry={h.reload} /> : !h.data ? <LoadState loading /> : null}
      {(h.data ?? []).map((x: any) => (
        <Card key={x.id} style={{ marginBottom: S.md }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <Pressable disabled={!viewOn || !x.items.length} onPress={() => setWatch(x)} accessibilityRole={viewOn ? 'button' : undefined} accessibilityLabel={viewOn ? $t("app.screens.Insights.open_highlight", "Open {t}").replace('{t}', x.title) : undefined}><Mo motionKey="glow.r72_blinks_stories_add_to_highlight_pulse" trigger={x.count}><View style={[st2.cover, { backgroundColor: hueGround(x.hue) }]}><Text style={st2.coverText} numberOfLines={2}>{x.cover?.text ?? x.title}</Text></View></Mo></Pressable>
            <View style={{ flex: 1 }}><Text style={T.h3}>{x.title}</Text><Text style={T.small}>{count(x.count, $t("app.screens.Insights.blink_one", "Blink"), $t("app.screens.Insights.blink_other", "Blinks"))}</Text></View>
          </View>
          <View style={{ flexDirection: 'row', gap: 6, marginTop: 10, flexWrap: 'wrap' }}>
            {x.items.slice(0, 8).map((b: any) => <View key={b.id} style={[st2.mini, { backgroundColor: hueGround(b.hue) }]}><Text style={st2.miniText} numberOfLines={3}>{b.text}</Text></View>)}
          </View>
          {mine ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
            <Btn small kind="ghost" title={$t("app.screens.Insights.move_up", "Move up")} onPress={() => move(x.id, x.position - 1)} />
            <Btn small kind="ghost" title={$t("app.screens.Insights.move_down", "Move down")} onPress={() => move(x.id, x.position + 1)} />
            <Btn small kind="danger" title={$t("app.screens.Insights.delete", "Delete")} onPress={() => remove(x.id)} />
          </View> : null}
        </Card>
      ))}
      {h.data && !h.data.length ? <Empty text={mine ? 'No highlights yet. Pick stories from your archive.' : 'No highlights.'} /> : null}
      {viewOn && watch ? <HighlightPlayer h={watch} onClose={() => setWatch(null)} /> : null}
      {toast}
    </Screen>
  );
}

// ---------------------------------------------------------------- Creator insights
const WINDOWS = [7, 30, 90];
export function CreatorInsights() {
  const [days, setDays] = useState(30); const a = useLoad<any>(`/me/creator/analytics?days=${days}`, [days]);
  const year = useSectionOn('Growth'); const reachOn = useSwitch('insightsReachBars');   // R72 slice 3 (OFF = as before)
  const d = a.data;
  const stat = (label: string, v: string | number) => <View style={st2.stat}><Text style={T.h3}>{v}</Text><Text style={T.tiny} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8}>{label.toUpperCase()}</Text></View>;
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.creator_insights", "Creator insights")} sub={$t("app.screens.Insights.how_your_glow_posts_are_doing", "How your Glow posts are doing")} />
      <TrialsRow />
      {year ? <Row icon="chart" title={$t("app.screens.Insights.year_places", "Your year, best times and places")} onPress={() => goTo('Growth')} /> : null}
      <View style={st2.chips}>{WINDOWS.map(w => <Chip key={w} label={`${w} days`} active={days === w} onPress={() => setDays(w)} />)}</View>
      {a.err ? <LoadError msg={a.err} onRetry={a.reload} style={{ marginTop: 24 }} /> : !d ? <LoadState loading /> : (<>
        <View style={{ marginTop: S.md }}><QuietHead who="numbers" big={num(d.totals.views, 0)} line={$t("app.engines.QuietLook.looked", "times people looked at your posts")} small={$t("app.engines.QuietLook.in_days", "In the last {n} days").replace('{n}', String(days))} /></View>
        <Card style={{ marginTop: S.md }}>
          <View style={st2.stats}>{stat('Posts', d.totals.posts)}{stat('Views', d.totals.views)}{d.totals.reach != null ? stat('Reach', d.totals.reach) : stat('Reactions', d.totals.reactions)}</View>
          <View style={st2.stats}>{d.totals.reach != null ? stat('Reactions', d.totals.reactions) : null}{stat('Comments', d.totals.comments)}{stat('Shares', d.totals.shares)}{stat('Saves', d.totals.saves)}</View>
          {d.totals.reach != null ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Insights.reach_different_people_who_opened_your_p", "Reach = different people who opened your posts; views count every open.")}</Text> : null}
          <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Insights.engagement_rate", "Engagement rate")} {d.totals.engagementRate == null ? '—' : `${(d.totals.engagementRate * 100).toFixed(1)}%`}</Text>
        </Card>
        <CollapsibleSection screen="CreatorInsights" id="followers" index={0} title={$t("app.screens.Insights.followers", "Followers")}>
          <Card><Text style={T.h3}>{d.followers.total} {$t("app.screens.Insights.followers_2", "followers")}</Text><Text style={T.small}>+{d.followers.new} {$t("app.screens.Insights.in_the_last", "in the last")} {days} {$t("app.screens.Insights.days", "days")}</Text></Card>
        </CollapsibleSection>
        <CollapsibleSection screen="CreatorInsights" id="earnings" index={1} title={$t("app.screens.Insights.earnings", "Earnings")}>
          <Card>
            <MoneyTop who="creator earnings" label={$t("app.screens.Insights.earnings", "Earnings")} amount={money(d.earnings.net, d.earnings.currency)}><Text style={T.h3}>{money(d.earnings.net, d.earnings.currency)} {$t("app.screens.Insights.net", "net")}</Text></MoneyTop>
            <Text style={T.small}>{money(d.earnings.gross)} {$t("app.screens.Insights.gross", "gross ·")} {money(d.earnings.fees)} {$t("app.screens.Insights.fees", "fees ·")} {count(d.earnings.orders, $t("app.screens.Insights.paid_order_one", "paid order"), $t("app.screens.Insights.paid_order_other", "paid orders"))}</Text>
          </Card>
        </CollapsibleSection>
        <CollapsibleSection screen="CreatorInsights" id="top-posts" index={2} title={$t("app.screens.Insights.top_posts", "Top posts")}>
          {reachOn && d.topPosts.length ? <ReachBars posts={d.topPosts} /> : null}
          {d.topPosts.length ? <Mo motionKey="glow.r72_profile_creator_top_post_rank_shift">{d.topPosts.map((p: any) => <Row key={p.id} onPress={() => goTo('PostDetail', { id: p.id })} icon={p.kind === 'motion' ? 'film' : p.kind === 'thought' ? 'text' : 'image'} title={p.text || '(no caption)'} sub={`${countWord(p.views, $t("app.glowGaps.view", "view"), $t("app.glowGaps.views", "views"))}${p.reach != null ? ` · ${p.reach} reached` : ''} · ${p.engagement} engagements · ${ago(p.at)}`} />)}</Mo> : <Empty text="No posts in this window." />}
        </CollapsibleSection>
        <ActiveHoursCard />
        <Text style={[T.small, { marginTop: S.md }]}>{d.note}</Text>
      </>)}
    </Screen>
  );
}

// ---------------------------------------------------------------- Privacy dashboard
const DATA_LABELS: Record<string, string> = { posts: 'Posts', comments: 'Comments', blinks: 'Stories', chatMessages: 'Chat messages', uploads: 'Uploads', following: 'Following', followers: 'Fans', blocked: 'Blocked', notifications: 'Notifications', payments: 'Payments' };
export function PrivacyDashboard({ navigation }: any) {
  const d = useLoad<any>('/me/privacy/dashboard'); const x = d.data;
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.privacy_dashboard", "Privacy dashboard")} sub={$t("app.screens.Insights.what_we_hold_about_you_and_who_can_see_w", "What we hold about you, and who can see what")} />
      <PhoneAllows />
      {d.err ? <LoadError msg={d.err} onRetry={d.reload} style={{ marginTop: 24 }} /> : !x ? <LoadState loading /> : (<>
        <Ev motionKey="hush.r72_hush_safety_privacy_checkup_progress_fill" kind="rise"><CollapsibleSection screen="PrivacyDashboard" id="your-data" index={0} title={$t("app.screens.Insights.your_data", "Your data")}>
          <Card><View style={st2.dataGrid}>{Object.entries(x.data).map(([k, v]) => <View key={k} style={st2.dataCell}><Text style={T.h3}>{String(v)}</Text><Text style={[T.tiny, { letterSpacing: 0 }]} numberOfLines={2}>{DATA_LABELS[k] ?? k}</Text></View>)}</View></Card>
        </CollapsibleSection></Ev>
        <Card style={{ marginBottom: 12 }} onPress={() => navigation.navigate('Consents')}><Row icon="check" title={$t("app.screens.Insights.consents", "Consents")} sub={$t("app.screens.Insights.terms_privacy_and_offers_you_agreed_to_r", "Terms, Privacy and offers you agreed to — review or withdraw")} /></Card>
        <CollapsibleSection screen="PrivacyDashboard" id="your-privacy-settings" index={1} title={$t("app.screens.Insights.your_privacy_settings", "Your privacy settings")}>
          <Card>{x.settings.map((s: any) => <Row key={s.key} title={s.label} right={<Tag label={String(s.value).toUpperCase()} />} />)}</Card>
          <Btn kind="ghost" title={$t("app.screens.Insights.change_privacy_settings", "Change privacy settings")} onPress={() => navigation.navigate('Settings', { section: 'privacy' })} style={{ marginTop: 8 }} />
        </CollapsibleSection>
        <CollapsibleSection screen="PrivacyDashboard" id="signed-in-devices" index={2} title={$t("app.screens.Insights.signed_in_devices", "Signed-in devices")}>
          <Card>{x.sessions.map((s: any) => <Row key={s.id} icon="fingerprint" title={s.device} sub={`Last active ${ago(s.lastSeen)}`} />)}</Card>
          <Btn kind="ghost" title={$t("app.screens.Insights.manage_devices", "Manage devices")} onPress={() => navigation.navigate('Devices')} style={{ marginTop: 8 }} />
        </CollapsibleSection>
        {x.blinkViews.length ? <CollapsibleSection screen="PrivacyDashboard" id="who-saw-your-blinks-last-days" index={3} title={$t("app.screens.Insights.who_saw_your_blinks_last_7_days", "Who saw your Blinks (last 7 days)")}>
          <Card>{x.blinkViews.map((b: any) => <Row key={b.id} icon="eye" title={b.text || 'Story'} sub={`${count(b.viewers, $t("app.screens.Insights.viewer_one", "viewer"), $t("app.screens.Insights.viewer_other", "viewers"))} · ${ago(b.at)}`} />)}</Card>
        </CollapsibleSection> : null}
        {x.securityEvents.length ? <CollapsibleSection screen="PrivacyDashboard" id="recent-account-activity" index={4} title={$t("app.screens.Insights.recent_account_activity", "Recent account activity")}>
          <Card>{x.securityEvents.map((e: any, i: number) => <Row key={i} icon="shield" title={plainKind(e.kind, $t)} sub={`${e.detail} · ${ago(e.at)}`} />)}</Card>
        </CollapsibleSection> : null}
        <AlsoHere routes={['PrivacyCheckup', 'DataUse', 'RetentionView']} navigation={navigation} />
        <CollapsibleSection screen="PrivacyDashboard" id="your-controls" index={5} title={$t("app.screens.Insights.your_controls", "Your controls")}>
          <Card>
            <Row icon="download" title={$t("app.screens.Insights.download_my_data", "Download my data")} onPress={() => navigation.navigate('MyData')} />
            <Row icon="trash" tint={C.danger} title={$t("app.screens.Insights.delete_my_account", "Delete my account")} onPress={() => navigation.navigate('DeleteAccount')} />
            <Row icon="clock" title={$t("app.screens.Insights.wellbeing", "Wellbeing")} sub={$t("app.screens.Insights.daily_limit_bedtime_quiet_mode", "Daily limit, bedtime, quiet mode")} onPress={() => navigation.navigate('Wellbeing')} />
          </Card>
        </CollapsibleSection>
        {x.notes.map((n: string) => <Text key={n} style={[T.small, { marginTop: 8 }]}>{n}</Text>)}
      </>)}
      <TravelKept navigation={navigation} />
    </Screen>
  );
}

// ---------------------------------------------------------------- Copyright
const STATUS: Record<string, string> = { open: 'Under review', taken_down: 'Removed', rejected: 'Rejected', countered: 'Counter-notice sent', restored: 'Restored' };
export function Copyright({ navigation }: any) {
  const d = useLoad<any>('/me/copyright'); const { toast, show } = useToast();
  const [counterFor, setCounterFor] = useState<string | null>(null); const [stmt, setStmt] = useState(''); const [sig, setSig] = useState('');
  const sendCounter = async () => {
    try { await call('POST', `/copyright/notices/${counterFor}/counter`, { statement: stmt, signature: sig, consent: true }); setCounterFor(null); setStmt(''); setSig(''); d.reload(); show('Counter-notice sent'); }
    catch (e: any) { show(e.message, 'err'); }
  };
  const x = d.data;
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.copyright", "Copyright")} sub={$t("app.screens.Insights.notices_you_filed_and_notices_about_your", "Notices you filed and notices about your posts")} right={<Btn small title={$t("app.screens.Insights.report", "Report")} icon="flag" onPress={() => navigation.navigate('CopyrightReport')} />} />
      {d.err ? <LoadError msg={d.err} onRetry={d.reload} style={{ marginTop: 24 }} /> : !x ? <LoadState loading /> : (<>
        <CollapsibleSection screen="Copyright" id="about-your-posts" index={0} title={$t("app.screens.Insights.about_your_posts", "About your posts")}>
          {x.againstMe.length ? x.againstMe.map((n: any) => (
            <Card key={n.id} style={{ marginBottom: S.sm }}>
              <Mo motionKey="both.r72_shared_claim_status_steps" trigger={n.status}><Text style={T.h3}>{STATUS[n.status] ?? n.status}</Text></Mo>
              <Text style={T.small}>{sayWith($t('app.screens.Insights.claim_by', "Claim by {x}"), n.claimantName)} · {ago(n.at)}</Text>
              <Text style={[T.body, { marginTop: 6 }]} numberOfLines={3}>{n.work}</Text>
              {n.decisionNote ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Insights.note", "Note:")} {n.decisionNote}</Text> : null}
              {n.status === 'taken_down' ? <Btn small kind="ghost" title={$t("app.screens.Insights.send_a_counter_notice", "Send a counter-notice")} onPress={() => setCounterFor(n.id)} style={{ marginTop: 8 }} /> : null}
              {counterFor === n.id ? <View style={{ marginTop: 10 }}>
                <Field label={$t("app.screens.Insights.why_the_removal_was_a_mistake", "Why the removal was a mistake")} value={stmt} onChangeText={setStmt} multiline maxLength={2000} placeholder={$t("app.screens.Insights.i_made_this_myself_i_have_permission_bec", "I made this myself / I have permission because…")} />
                <Field label={$t("app.screens.Insights.your_full_name_as_signature", "Your full name as signature")} value={sig} onChangeText={setSig} maxLength={120} />
                <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Insights.by_sending_you_state_in_good_faith_that_", "By sending, you state in good faith that the post was removed by mistake and agree to be contacted about this claim.")}</Text>
                <Btn title={$t("app.screens.Insights.send_counter_notice", "Send counter-notice")} disabled={stmt.trim().length < 20 || sig.trim().length < 2} onPress={sendCounter} />
              </View> : null}
            </Card>
          )) : <Empty text="No copyright notices about your posts." />}
        </CollapsibleSection>
        <CollapsibleSection screen="Copyright" id="notices-you-filed" index={1} title={$t("app.screens.Insights.notices_you_filed", "Notices you filed")}>
          {x.filed.length ? x.filed.map((n: any) => <Row key={n.id} icon="flag" title={STATUS[n.status] ?? n.status} sub={`${n.work.slice(0, 80)} · ${ago(n.at)}`} />) : <Empty text="You haven't filed any." />}
        </CollapsibleSection>
      </>)}
      {toast}
    </Screen>
  );
}

export function CopyrightReport({ navigation, route }: any) {
  const [postId, setPostId] = useState(route?.params?.postId ?? ''); const [name, setName] = useState(''); const [email, setEmail] = useState('');
  const [work, setWork] = useState(''); const [sig, setSig] = useState(''); const [gf, setGf] = useState(false); const [acc, setAcc] = useState(false);
  const { toast, show } = useToast();
  const ok = postId.trim() && name.trim().length >= 2 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()) && work.trim().length >= 10 && sig.trim().length >= 2 && gf && acc;
  const send = async () => {
    try {
      await call('POST', '/copyright/notices', { postId: postId.trim(), claimantName: name.trim(), claimantEmail: email.trim(), work: work.trim(), goodFaith: gf, accurate: acc, signature: sig.trim() });
      show('Notice filed. Our team will review it.'); setTimeout(() => navigation.goBack(), 900);
    } catch (e: any) { show(e.message, 'err'); }
  };
  return (
    <Screen>
      <Header title={$t("app.screens.Insights.report_copyright", "Report copyright")} sub={$t("app.screens.Insights.for_your_own_original_work_only_false_cl", "For your own original work only. False claims can be penalised.")} />
      <Field label={$t("app.screens.Insights.post_id", "Post ID")} value={postId} onChangeText={setPostId} autoCapitalize="none" placeholder={$t("app.screens.Insights.from_the_post_s_menu_copy_id", "From the post's ⋯ menu → Copy ID")} />
      <Field label={$t("app.screens.Insights.your_full_name", "Your full name")} value={name} onChangeText={setName} maxLength={120} />
      <Field label={$t("app.screens.Insights.contact_email_seen_by_our_team_only", "Contact email (seen by our team only)")} value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" maxLength={200} />
      <Field label={$t("app.screens.Insights.your_original_work", "Your original work")} value={work} onChangeText={setWork} multiline maxLength={2000} placeholder={$t("app.screens.Insights.describe_it_and_link_to_where_it_was_fir", "Describe it and link to where it was first published")} />
      <Card>
        <Row title={$t("app.screens.Insights.i_believe_in_good_faith_this_use_isn_t_a", "I believe in good faith this use isn't authorised by me, my agent or the law")} right={<Toggle label={$t("app.screens.Insights.good_faith", "Good faith")} value={gf} onChange={setGf} />} />
        <Row title={$t("app.screens.Insights.this_notice_is_accurate_and_i_own_or_may", "This notice is accurate, and I own (or may act for the owner of) the work")} right={<Toggle label={$t("app.screens.Insights.accurate", "Accurate")} value={acc} onChange={setAcc} />} />
      </Card>
      <Field label={$t("app.screens.Insights.signature_type_your_full_name", "Signature (type your full name)")} value={sig} onChangeText={setSig} maxLength={120} style={{ marginTop: S.md }} />
      <Btn title={$t("app.screens.Insights.file_notice", "File notice")} icon="flag" disabled={!ok} onPress={send} />
      {toast}
    </Screen>
  );
}

const st2 = liveSheet(() => StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  week: { flexDirection: 'row', marginTop: 14, gap: 4 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  tile: { width: '31%', aspectRatio: 9 / 14, borderRadius: 16, padding: vsp(8), justifyContent: 'space-between', borderWidth: 3, borderColor: 'transparent' },
  tileText: { color: '#fff', fontWeight: '700', fontSize: vfs(13) },
  tileMeta: { color: '#fff', fontWeight: '700', fontSize: vfs(10) },
  cover: { width: 64, height: 64, borderRadius: 32, alignItems: 'center', justifyContent: 'center', padding: vsp(6) },
  coverText: { color: '#fff', fontWeight: '700', fontSize: vfs(10), textAlign: 'center' },
  mini: { width: 48, height: 72, borderRadius: 10, padding: vsp(4) },
  miniText: { color: '#fff', fontSize: vfs(8), fontWeight: '700' },
  stats: { flexDirection: 'row', marginBottom: 10, gap: 8 },   // R187/Skyline #4: labels kept apart at 360
  stat: { flex: 1, minWidth: 0 },
  dataGrid: { flexDirection: 'row', flexWrap: 'wrap', rowGap: 12 },
  dataCell: { width: '33%', paddingRight: vsp(4) },
}));

// ---- R72 slice 3 parts (each OFF until the admin turns its switch on) ----
const monthOf = (at: number) => date(new Date(at), { month: 'long', year: 'numeric' });
/** insightsReachBars: each top post's reach (or views when reach is not counted) as a bar. */
function ReachBars({ posts }: { posts: any[] }) {
  const val = (p: any) => Number(p.reach ?? p.views ?? 0); const max = Math.max(1, ...posts.map(val));
  return <Mo motionKey="glow.r72_profile_creator_reach_bars_grow"><Card style={{ marginBottom: S.sm }}>
    <Text style={T.tiny}>{posts.some(p => p.reach != null) ? $t("app.screens.Insights.reach_by_post", "PEOPLE REACHED, BY POST") : $t("app.screens.Insights.views_by_post", "VIEWS, BY POST")}</Text>
    {posts.map(p => <View key={p.id} style={{ marginTop: 8 }} accessible accessibilityLabel={`${p.text || 'Post'}: ${val(p)}`}>
      <Text style={T.small} numberOfLines={1}>{p.text || $t("app.screens.Insights.no_caption", "(no caption)")} · {val(p)}</Text>
      <View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: 3 }}><View style={{ height: 8, borderRadius: 4, backgroundColor: C.violet, width: `${Math.max(2, (val(p) / max) * 100)}%` }} /></View>
    </View>)}
  </Card></Mo>;
}
/** highlightsViewer: a highlight's Blinks full screen, one after another (tap = next; a picture stays 5 s, a video plays to its end). */
function HighlightPlayer({ h, onClose }: { h: any; onClose: () => void }) {
  const [i, setI] = useState(0); const b = h.items[i];
  const film = isVideoUrl(b?.mediaUrl); const next = () => (i + 1 < h.items.length ? setI(i + 1) : onClose());
  useEffect(() => { if (film) return; const t = setTimeout(next, 5000); return () => clearTimeout(t); }, [i]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!b) return null;
  return <MoModal visible transparent={false} animationType="fade" onRequestClose={onClose}>
    <Pressable style={{ flex: 1, backgroundColor: hueGround(b.hue), padding: vsp(24), justifyContent: 'center' }} onPress={next} accessibilityRole="button" accessibilityLabel={$t("app.screens.Insights.next_blink", "Next Blink")}>
      <Mo motionKey="glow.r72_blinks_stories_highlight_cover_morph" now trigger={i} key={i}>
        {film ? <View style={{ height: 360, borderRadius: 16, overflow: 'hidden' }}><VideoClip uri={mediaUri(b.mediaUrl)!} h={360} once sound onEnd={next} onError={next} /></View> : b.mediaUrl ? <Image source={{ uri: mediaUri(b.mediaUrl)! }} style={{ width: '100%', height: 360, borderRadius: 16 }} resizeMode="cover" /> : null}
        <Text style={{ color: '#fff', fontSize: vfs(22), fontWeight: '800', marginTop: 12 }}>{b.text}</Text>
      </Mo>
      <Text style={{ position: 'absolute', top: topEdge(50), left: 24, color: '#fff', fontWeight: '700' }}>{h.title} · {i + 1}/{h.items.length}</Text>
    </Pressable>
    <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.screens.Insights.close", "Close")} style={{ position: 'absolute', top: topEdge(44), right: 20, padding: vsp(8) }}><Text style={{ color: '#fff', fontWeight: '800' }}>{$t("app.screens.Insights.close", "Close")}</Text></Pressable>
  </MoModal>;
}
