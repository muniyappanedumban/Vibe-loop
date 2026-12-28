import { sayWith } from '../lib/sayWith';
import { isSupport } from '../lib/ticketCategory';
import { AlsoHere } from '../components/AlsoHere';
import { hueGround } from '../lib/contrast';
import { linkInk } from '../lib/linkInk';
import { vfs, vsp } from '../theme/tokens';
import { TellUsRows } from '../components/FeedbackPrompt';
import { plainState, plainKind } from '../lib/plainState';
import { ProfileMore } from '../components/ProfilePostMore';
import { ChannelTrailer } from '../components/VideoMore';
import { tabAlias } from '../lib/tabs';
import { payTitle, usePayShown } from '../lib/payShown';
import { MomentArt } from '../components/MomentArt';
import { CodePosts } from './SocialMore'; import { PostAlertRow } from './MoreParts'; import { FanNameRow } from '../components/engines/live27/city';
import { ProfileTabs } from '../components/ProfileTabs';
import { SkylineButton } from '../components/SkylineButtons';
import { PromoSlot } from '../components/PromoSlot';
import { SkyGlyph, SkyStars } from '../components/SkyGlyph';
import { CreatorCards } from '../components/CreatorCards';
import { useSkyline } from '../theme/skylineHooks';
import { SkylinePills } from '../components/SkylinePills';
import { FeeLine } from '../components/FeeLine';
import { useSectionOn } from '../lib/useSection';
import { ProductHeart, ProductSwatches, ZoomablePicture, useReadProgress } from '../components/HubParts';
import { Presentation } from '../lib/multiIdentity';
import { plain, useSwitch } from '../lib/config';
import { QuietHead } from '../engines/QuietLook';
import { flash } from '../lib/flash';
import { WaOnProfile } from '../ideas/Hooks';
import { glowShown, hushShown, pageSideOpen } from '../lib/sides';
import { speakUp } from '../lib/speakUp';
import { t as $t } from '../lib/config';
import { FinishedButton } from './GuideDone';
import { count } from '../lib/plural';
import { PassportRow } from './Competitions';
import { LoopPassportRow } from './LoopPassport';
import { usePulled } from '../lib/usePulled';
import { linkKey } from '../lib/linkKey';
import { block, restrict } from '../lib/blocked';   // R114 port (hood-revoke): the wanted state is sent; shown only after the server's yes
import { chatbotOn } from '../lib/saathi';
import { date, dateTime, rupees } from '../lib/locale';
import { twoLines } from '../lib/tall';
import { CollapsibleSection } from '../components/Collapsible';
import { ContactRows, type Channels } from '../components/ContactRows';
import { Fx, useMotion } from '../lib/motion';
// Content hub (admin-managed CMS): Help Hub, House Rules, Privacy Promise, Data Receipt, Our Story, SOS Lane, Hit Us Up,
// Glow/Hush Guide, Get the Apps, The Loopdown / Hush Notes (blog), Fresh Wire (news). Plus Speak Up, Vouches, Real Talk.
import { Swing, PriceChange, Drop, Stamp } from '../lib/motionKit';
import { Pop, Rise, Mo } from '../lib/motionKit';
import { lensOf } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { GrievanceOfficerCard } from './Dpdp';
import { MadeBy } from '../components/MadeBy';
import { View, Text, Pressable, Linking, Image, ScrollView } from 'react-native';
import { HubTiles } from '../components/HubTiles';
import { C, S, T } from '../theme/tokens';
import { HowItWorks, TOUR_MODULES } from '../components/Tour';
import { Screen, Header, Card, Btn, Chip, Field, Row, Tag, Avatar, useToast, Section, NotReady, IconBtn, LoadState } from '../components/UI';
import { ProfileHero } from '../components/ProfileHero';
import { dropHeight, dropWidth } from '../lib/profileTheme';
import { Icon, IconName } from '../components/Icon';
import { ShortIdChip } from '../components/ShortIdChip';
import { call, online, useSession } from '../lib/api'; import { ProfileNote } from '../components/ProfileNote'; import { SharedFriends } from '../components/FoundParts';
import { MoreRows } from '../components/ShowMore';
import { useConfig, useFeature } from '../lib/config';
import { VoiceAsk } from './Saathi';
import { readNext } from '../lib/learnNext';
import { useViewer, useViewerOn } from '../components/MediaViewer';
import { gridSet, postOf, videoPost } from '../lib/viewerSet';
import { pictureLabel } from '../lib/pictureLabel';
import { creator, useSocial, followLabel } from '../store/useSocial';
import { isVideoUrl, pictureOf, posterOf } from '../lib/uploads';
import { Media } from '../components/Lens';
import { VideoClip } from '../components/VideoClip';
import { mediaUri } from '../lib/mediaUri';
import { ago } from '../lib/util';
import { switchModule } from '../components/ModuleSwitch';
import { chat, useChat } from '../chat/useChat';
import { checkout, openPurchase } from './Money2';
import { JoinTiers, MembersJoinCard } from './Memberships';
import { Support } from './EarnTools';
import { CreatorShelf } from './CreatorSales';
import { RefundRule } from '../components/RefundRule';
import { PartsOffer } from '../components/PayParts';
import { VoiceIntroPlayer } from '../components/VoiceBits';
import { ContactNoteRow } from './GlowCreator';
import { SearchEntry } from '../components/SearchEntry';

const plainPage = (p: Page): Page => ({ ...p, title: plain(p.title), summary: p.summary && plain(p.summary), body: p.body && plain(p.body) });   // help articles use the app's own names
type Page = { slug: string; module: string; kind: string; title: string; summary?: string; body?: string; coverUrl?: string | null; items?: any[]; updatedAt?: number; version?: number };
const ICON: Record<string, IconName> = { 'help-hub': 'bulb', 'hit-us-up': 'chat', 'house-rules': 'book', 'privacy-promise': 'lock', 'data-receipt': 'archive', 'our-story': 'star', 'sos-lane': 'shield', 'glow-guide': 'spark', 'hush-guide': 'chat', 'get-the-apps': 'download' };

/** Minimal, safe markdown: headings, bullets, **bold**, [links](https://…). No HTML is ever rendered. */
export function Prose({ body }: { body: string }) {
  return (<View>{body.split('\n').map((line, i) => {
    if (line.startsWith('## ')) return <Text key={i} style={[T.h3, { marginTop: 14, marginBottom: 4 }]}>{line.slice(3)}</Text>;
    if (line.startsWith('# ')) return <Text key={i} style={[T.h2, { marginTop: 16, marginBottom: 6 }]}>{line.slice(2)}</Text>;
    const bullet = line.startsWith('- '); const raw = bullet ? line.slice(2) : line;
    const parts = raw.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^)]+\))/g).filter(Boolean);
    return (<Text key={i} style={{ fontSize: vfs(15), lineHeight: 22, color: C.ink, marginLeft: bullet ? 12 : 0, marginBottom: line.trim() ? 4 : 8 }}>{bullet ? '•  ' : ''}{parts.map((p, j) => {
      const b = /^\*\*(.+)\*\*$/.exec(p); if (b) return <Text key={j} style={{ fontWeight: '700' }}>{b[1]}</Text>;
      const l = /^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/.exec(p); if (l) return <Text key={j} style={{ color: linkInk(), fontWeight: '700' }} onPress={() => Linking.openURL(l[2])}>{l[1]}</Text>;
      return <Text key={j}>{p}</Text>; })}</Text>);
  })}</View>);
}

export function ContentHub({ navigation, route }: any) {
  const blogOn = useSectionOn('Blog');
  const module: 'glow' | 'hush' = route?.params?.module === 'hush' ? 'hush' : 'glow'; const f = useConfig(s => s.cfg.features);
  const [pages, setPages] = useState<Page[]>([]); const [err, setErr] = useState<string | null>(null);
  const [tab, setTab] = useState<'all' | 'glow' | 'hush'>('all'); const [inMod, setInMod] = useState<Record<string, string[]>>({});   // features.hubTabs (OFF)
  useEffect(() => { Promise.all([call<Page[]>('GET', '/pages?module=glow'), call<Page[]>('GET', '/pages?module=hush')]).then(([a, b]) => { const seen = new Set<string>(); setInMod({ glow: a.map(p => p.slug), hush: b.map(p => p.slug) }); setPages([...a, ...b].filter(p => (seen.has(p.slug) ? false : (seen.add(p.slug), true))).map(plainPage)); }).catch(e => setErr(e.message)); }, []);
  const info = pages.filter(p => pageSideOpen(p.module) && !['blog', 'news'].includes(p.kind) && (p.kind !== 'links' || f.appLinks !== false));
  return (
    <Screen>
      <Header title={$t("app.screens.Hub.help_support", "Help & Support")} sub={$t("app.screens.Hub.help_hub_rules_privacy_guides_support_up", "Help Hub, rules, privacy, guides, support & updates")} />
      <HelpCentreTop module={module} navigation={navigation} />
      <HowToVideos />
      {err ? <NotReady always feature="Content Hub" why={err} /> : null}
      <Card style={{ marginBottom: 12 }} onPress={() => navigation.navigate('ServiceStatus')}><Row icon="bolt" title={$t("app.screens.Hub.service_status", "Service status")} sub={$t("app.screens.Hub.is_something_down_right_now_check_here_f", "Is something down right now? Check here first")} /></Card>
      <TellUsRows navigation={navigation} app={module === 'hush' ? 'hush' : 'glow'} />
      <View style={{ marginTop: -S.md, marginBottom: 12 }}><AlsoHere routes={['SafetyCentre', 'FeatureTour', 'Learn']} navigation={navigation} /></View>
      <Card style={{ marginBottom: 12, borderColor: C.danger }} onPress={() => navigation.navigate('PageView', { slug: 'sos-lane' })}>
        <Row icon="shield" tint={C.danger} title={$t("app.screens.Hub.sos_lane", "SOS Lane")} sub={$t("app.screens.Hub.in_danger_call_112_cyber_crime_1930_wome", "In danger? Call 112 · Cyber crime 1930 · Women helpline 181")} />
      </Card>
      {(f as any).hubTabs === true && hushShown() && glowShown() ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{([['all', 'All'], ['glow', 'Glow'], ['hush', 'Hush']] as const).map(([k, l]) => <Chip key={k} label={l} active={tab === k} onPress={() => setTab(k)} />)}</View> : null}
      <Mo motionKey="glow.r72_glow_extras_hub_tabs_slide" trigger={tab}><Card>{info.filter(p => (f as any).hubTabs !== true || !hushShown() || !glowShown() || tab === 'all' || (inMod[tab] ?? []).includes(p.slug)).map(p => <Row key={p.slug} icon={ICON[p.slug] ?? 'book'} title={p.title} sub={p.summary} onPress={() => navigation.navigate('PageView', { slug: p.slug })} />)}</Card></Mo>
      <CollapsibleSection screen="ContentHub" id="speak-up" index={0} title={$t("app.screens.Hub.speak_up", "Speak Up")}>
        <Card><Row icon="flag" tint={C.danger} title={$t("app.screens.Hub.report_something", "Report something")} sub={$t("app.screens.Hub.harassment_violations_scams_collab_dispu", "Harassment, violations, scams, collab disputes")} onPress={() => navigation.navigate('SpeakUp')} />
          <Row icon="clock" title={$t("app.screens.Hub.my_tickets", "My tickets")} sub={$t("app.screens.Hub.track_what_happened_to_your_reports", "Track what happened to your reports")} onPress={() => navigation.navigate('SpeakUp', { tab: 'mine' })} /></Card>
      </CollapsibleSection>
      {f.blog !== false || f.news !== false ? <CollapsibleSection screen="ContentHub" id="news" index={1} title={module === 'glow' ? 'The Loopdown & Fresh Wire' : 'Hush Notes & Fresh Wire'}>
        {blogOn ? <Btn kind="ghost" icon="book" title={$t("app.screens.Hub.read_posts_news", "Read posts & news")} onPress={() => navigation.navigate('Blog', { module })} /> : null}
      </CollapsibleSection> : null}
    </Screen>
  );
}

/** The help lines are part of the app: they show offline, and when the page itself was never written. */
function SosLines() {
  const lines = [['112', $t("app.screens.Hub.call_emergency", "Call 112 for emergencies")], ['1930', $t("app.screens.Hub.call_cyber", "Call 1930 for cyber crime")], ['181', $t("app.screens.Hub.call_women", "Call 181, the women helpline")]];
  return <View style={{ gap: 8, marginTop: 12 }}>{lines.map(([n, title]) => <Btn key={n} kind="danger" icon="shield" title={title} onPress={() => { Linking.openURL(`tel:${n}`).catch(() => {}); }} />)}</View>;
}

export function PageView({ navigation, route }: any) {
  const moFaq = useMotion('both.faq_expand');
  const slug = route?.params?.slug; const [p, setP] = useState<Page | null>(null); const [open, setOpen] = useState<number | null>(0); const [err, setErr] = useState<string | null>(null);
  const followOn = useConfig(c => (c.cfg.features as any).pageFollow === true); const [follows, setFollows] = useState<boolean | null>(null);   // features.pageFollow (OFF)
  useEffect(() => { setFollows(null); if (followOn && slug && online()) call<any>('GET', `/pages/${slug}/follow`).then(r => setFollows(!!r.on)).catch(() => setFollows(null)); }, [slug, followOn]);
  const flipFollow = () => { const want = !follows; call<any>(want ? 'POST' : 'DELETE', `/pages/${slug}/follow`).then(r => setFollows(!!r.on)).catch((e: any) => flash(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err')); };
  const readOn = useSwitch('blogReadProgress'); const rp = useReadProgress(readOn && !!p && ['blog', 'news'].includes(p.kind));   // R72 slice 3 (OFF = as before)
  const [missing, setMissing] = useState(false); const load = () => { setErr(null); setMissing(false); call<Page>('GET', `/pages/${slug}`).then(x => setP(plainPage(x))).catch(e => { setMissing(e?.status === 404); setErr(e.message); }); }; useEffect(load, [slug]);
  if (slug === 'sos-lane' && !p) return (
    <Screen>
      <Header title={$t("app.screens.Hub.sos_lane", "SOS Lane")} />
      <SosLines />
      <Btn icon="flag" title={$t("app.screens.Hub.open_a_speak_up_ticket", "Open a Speak Up ticket")} style={{ marginTop: 12 }} onPress={() => navigation.navigate('SpeakUp')} />
    </Screen>);
  if (err) return <Screen><Header title={$t("app.screens.Hub.page", "Page")} />{missing ? <NotReady always feature="This page" why={err} /> : <LoadState err={err} onRetry={load} />}</Screen>;
  if (!p) return <Screen><Header title={$t("app.screens.Hub.loading", "Loading…")} /></Screen>;
  return (<View style={{ flex: 1 }}>
    <Screen onScrollY={rp.onScrollY}>
      <Header title={p.title} sub={p.updatedAt ? `Updated ${date(p.updatedAt)}${p.version ? ` · v${p.version}` : ''}` : undefined} />
      {follows !== null ? <Mo motionKey="glow.r72_glow_extras_page_follow_pop" trigger={follows}><Btn small kind={follows ? 'ghost' : 'prism'} icon="bell" title={follows ? 'Following this page' : 'Tell me when this page changes'} onPress={flipFollow} style={{ alignSelf: 'flex-start', marginBottom: 10 }} /></Mo> : null}
      {p.coverUrl ? <Image source={{ uri: mediaUri(p.coverUrl)! }} style={{ height: 160, borderRadius: 18, marginBottom: 12, backgroundColor: C.line }} /> : null}
      {p.kind === 'faq' && p.items ? p.items.map((it: any, i: number) => (
        <Card key={i} style={{ marginBottom: 8 }} onPress={() => setOpen(open === i ? null : i)}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text style={[T.h3, { flex: 1 }]}>{it.q}</Text><Fx on={moFaq} kind="spin" trigger={open === i}><Text style={{ color: C.inkSoft, fontSize: vfs(16) }} accessibilityElementsHidden importantForAccessibility="no">{open === i ? '▴' : '▾'}</Text></Fx></View>
          {open === i ? <Fx on={moFaq} kind="rise"><Text style={{ marginTop: 6, lineHeight: 21, color: C.ink }}>{it.a}</Text></Fx> : null}
        </Card>)) : null}
      {p.body ? <Prose body={p.body} /> : null}
      {p.kind === 'links' && p.items ? p.items.map((l: any, i: number) => <Btn key={i} kind="ink" icon="download" title={l.label} style={{ marginTop: 8 }} onPress={() => Linking.openURL(l.url)} />) : null}
      {p.items && p.slug === 'hit-us-up' ? p.items.map((c: any, i: number) => <Row key={i} icon={c.type === 'email' ? 'send' : c.type === 'phone' ? 'chat' : 'link'} title={c.label} sub={c.value} onPress={() => Linking.openURL(c.type === 'email' ? `mailto:${c.value}` : c.type === 'phone' ? `tel:${c.value}` : c.value)} />) : null}
      {p.slug === 'sos-lane' ? <SosLines /> : null}
      {p.slug === 'hit-us-up' || p.slug === 'sos-lane' ? <Btn icon="flag" title={$t("app.screens.Hub.open_a_speak_up_ticket", "Open a Speak Up ticket")} style={{ marginTop: 12 }} onPress={() => navigation.navigate('SpeakUp')} /> : null}
      {p.slug === 'help-hub' ? <NotHappy navigation={navigation} /> : null}
      {p.slug === 'help-hub' ? <GrievanceOfficerCard /> : null}
      {p.slug === 'help-hub' ? <MadeBy style={{ marginTop: 16 }} /> : null}
    </Screen>{rp.bar}</View>
  );
}

export function Blog({ navigation, route }: any) {
  const module = route?.params?.module ?? 'glow'; const [items, setItems] = useState<Page[] | null>(null); const [err, setErr] = useState<string | null>(null); const [again, setAgain] = useState(0); const [kind, setKind] = useState<'blog' | 'news'>('blog');
  useEffect(() => { let live = true; setItems(null); setErr(null); call<Page[]>('GET', `/pages?module=${module}&kind=${kind}`).then(l => { if (live) setItems(l.map(plainPage)); }).catch(e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [module, kind, again]);
  return (
    <Screen>
      <Header title={kind === 'blog' ? (module === 'hush' ? 'Hush Notes' : 'The Loopdown') : 'Fresh Wire'} sub={kind === 'blog' ? 'Notes from the LoopVib team' : 'Product news & updates'} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}><Chip label={module === 'hush' ? 'Hush Notes' : 'The Loopdown'} active={kind === 'blog'} onPress={() => setKind('blog')} /><Chip label={$t("app.screens.Hub.fresh_wire", "Fresh Wire")} active={kind === 'news'} onPress={() => setKind('news')} /></View>
      {(items ?? []).map(p => <Card key={p.slug} style={{ marginBottom: 10 }} onPress={() => navigation.navigate('PageView', { slug: p.slug })}><Text style={T.h3}>{p.title}</Text>{p.summary ? <Text style={[T.small, { marginTop: 4 }]}>{p.summary}</Text> : null}{p.updatedAt ? <Text style={[T.small, { marginTop: 6, fontSize: vfs(11) }]}>{date(p.updatedAt)}</Text> : null}</Card>)}
      {!items?.length ? <LoadState loading={!items && !err} err={err} onRetry={() => setAgain(n => n + 1)} empty={$t("app.screens.Hub.nothing_here_yet", "Nothing here yet.")} /> : null}
    </Screen>
  );
}

const CATS: [string, string][] = [['child_safety', 'Child safety'], ['harassment', 'Harassment'], ['violation', 'Rule violation'], ['scam', 'Scam / fraud'], ['impersonation', 'Impersonation'], ['collab_dispute', 'Collab dispute'], ['complaint', 'Complaint'], ['self_harm', 'Someone may be at risk'], ['intimate_imagery', 'Private or morphed images of me'], ['grievance', 'Grievance (to the Grievance Officer)'], ['other', 'Other']];
/** Two steps when an answer did not help (the new look only): the same ticket again, then the Grievance Officer, whose times stand on the card below. */
function NotHappy({ navigation }: any) {
  if (!useSwitch('loopLook')) return null;
  return <Section title={$t("app.screens.Hub.not_happy", "Not happy with an answer?")}><Card>
    <Row icon="clock" title={$t("app.screens.Hub.first_same_ticket", "First: open your ticket again")} sub={$t("app.screens.Hub.first_same_ticket_sub", "Reopen it, or ask for a senior person after 48 hours")} onPress={() => navigation.navigate('SpeakUp', { tab: 'mine' })} />
    <Row icon="flag" title={$t("app.screens.Hub.then_grievance", "Then: the Grievance Officer")} sub={$t("app.screens.Hub.then_grievance_sub", "When the first step did not help")} onPress={() => navigation.navigate('SpeakUp', { category: 'grievance' })} />
  </Card></Section>;
}
export function SpeakUp({ route, navigation }: any) {
  const sky = useSkyline('glow');      // R190 Skyline: category pills; null (switch OFF) = today's chips
  const deepfakeOn = useConfig(c => (c.cfg.features as any).reportDeepfake === true);   // L1484 (OFF)
  const cats: [string, string][] = deepfakeOn ? [...CATS.slice(0, CATS.findIndex(c => c[0] === 'intimate_imagery') + 1), ['deepfake', $t("app.screens.Hub.deepfake", "A made-up picture, video or voice of a real person")], ...CATS.slice(CATS.findIndex(c => c[0] === 'intimate_imagery') + 1)] : CATS;
  const moSent = useMotion('both.ticket_sent'); const [sent, setSent] = useState(0); const voiceOn = useConfig(c => (c.cfg.features as any).speakUpVoice === true);   // features.speakUpVoice (OFF; also needs speechInput): say it instead of typing, checked before sending
  const [tab, setTab] = useState<'new' | 'mine'>(route?.params?.tab === 'mine' || route?.params?.id ? 'mine' : 'new'); const [cat, setCat] = useState(route?.params?.category ?? 'harassment');
  const [details, setDetails] = useState<string>(route?.params?.details ?? ''); const [urgent, setUrgent] = useState(false); const [mine, setMine] = useState<any[]>([]); const { toast, show } = useToast();
  const target = route?.params?.target as { type: string; id: string } | undefined;
  const [sending, setSending] = useState(false); const [bad, setBad] = useState(''); const [sos, setSos] = useState<{ ticket: string; lines: { label: string; value: string }[] } | null>(null);
  const person = target?.type === 'user' ? target.id : null; const isBlocked = useSocial(s => !!person && s.blocked.includes(person)); const [blockSure, setBlockSure] = useState(false);
  const loud = urgent || cat === 'self_harm' || cat === 'child_safety'; const dial = (n: string) => { Linking.openURL(`tel:${n}`).catch(() => show($t('app.screens.Hub.no_call', "This device can't place a call. Dial {n} from a phone.").replace('{n}', n), 'err')); };
  const send = () => { if (sending) return; if (details.trim().length < (loud ? 1 : 10)) return show($t('app.screens.Hub.more_details', 'Add a few more details'), 'err'); setSending(true); setBad('');      // in a bad moment "help me" is enough
    speakUp(call, useSession.getState().activeId, { category: cat, targetType: target?.type ?? 'none', targetId: target?.id, details: details.trim(), urgent: loud }).then(r => { show(`Ticket ${r.ticket} opened`); setSent(x => x + 1); setDetails(''); setSos(r.sos?.lines?.length ? { ticket: r.ticket, lines: r.sos.lines } : null); setTab('mine'); })
      .catch(e => setBad(e?.message || $t('app.screens.Hub.not_sent_try', 'Please try again.'))).finally(() => setSending(false)); };
  const [mineSt, setMineSt] = useState<{ loading: boolean; err: string | null; done: boolean }>({ loading: false, err: null, done: false });
  const loadMine = () => { if (!online()) return; setMineSt(x => ({ ...x, loading: true, err: null })); call<any[]>('GET', '/speakup/mine').then(r => { const about = r.find(t => t.id === route?.params?.id); setMine(about ? [about, ...r.filter(t => t !== about)] : r); /* opened from a notification: that ticket first */ setMineSt({ loading: false, err: null, done: true }); }).catch((e: any) => setMineSt({ loading: false, err: e?.message || 'Could not load your tickets', done: false })); };
  useEffect(() => { if (tab === 'mine') loadMine(); }, [tab]);
  return (
    <View style={{ flex: 1 }}><Screen>{sent ? <Fx on={moSent} kind="rise" trigger={sent} style={{ position: 'absolute', right: 24, top: 90, zIndex: 9 }}><View accessibilityElementsHidden importantForAccessibility="no"><Icon name="send" size={30} color={C.violet} /></View></Fx> : null}
      <Header title={$t("app.screens.Hub.speak_up", "Speak Up")} sub={$t("app.screens.Hub.reports_are_private_a_person_on_our_team", "Reports are private. A person on our team reviews them.")} />
      <AvailabilityBadge />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}><Chip label={$t("app.screens.Hub.new_report", "New report")} active={tab === 'new'} onPress={() => setTab('new')} /><Chip label={$t("app.screens.Hub.my_tickets", "My tickets")} active={tab === 'mine'} onPress={() => setTab('mine')} /></View>
      {tab === 'new' ? (<>
        <Text style={T.tiny}>{$t("app.screens.Hub.what_s_happening", "WHAT'S HAPPENING")}</Text>
        {sky ? <View style={{ marginVertical: 8 }}><SkylinePills sky={sky} options={cats.map(([k, l]) => ({ key: k, label: l }))} value={cat} onChange={setCat} /></View> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{cats.map(([k, l]) => <Chip key={k} label={l} active={cat === k} onPress={() => setCat(k)} />)}</View>}
        {cat === 'self_harm' ? <Card style={{ borderColor: C.danger, marginBottom: 10 }}><Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.Hub.if_someone_is_in_immediate_danger_call_1", "If someone is in immediate danger, call 112 now.")}</Text><Btn small kind="danger" title={$t("app.screens.Hub.call_112", "Call 112")} style={{ marginTop: 8 }} onPress={() => dial('112')} /></Card> : null}
        {cat === 'child_safety' ? <Card style={{ borderColor: C.danger, marginBottom: 10 }}><Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.Hub.if_a_child_is_in_danger_now_call_112_in_", "If a child is in danger now, call 112. In India you can also call Childline on 1098.")}</Text><Text style={T.small}>{$t("app.screens.Hub.please_don_t_download_copy_or_send_the_i", "Please don’t download, copy or send the images or videos. Tell us the @ID and where you saw it.")}</Text><Btn small kind="danger" title={$t("app.screens.Hub.call_112", "Call 112")} style={{ marginTop: 8 }} onPress={() => dial('112')} /></Card> : null}
        {target ? <Tag label={`ABOUT ${target.type.toUpperCase()}`} /> : null}
        <View style={{ marginTop: 8 }}><Field label={$t("app.screens.Hub.details", "Details")} value={details} onChangeText={setDetails} multiline maxLength={2000} placeholder={$t("app.screens.Hub.what_happened_include_ids_dates_anything", "What happened? Include @IDs, dates, anything that helps.")} /></View>
        {voiceOn ? <VoiceAsk onText={v => setDetails(x => (x ? x + ' ' : '') + v)} levelsKey="glow.r72_glow_extras_speak_up_mic_levels" /> : null}
        <Row icon="bolt" title={$t("app.screens.Hub.mark_as_urgent", "Mark as urgent")} right={<Pressable onPress={() => setUrgent(!urgent)} accessibilityRole="switch" accessibilityState={{ checked: urgent }} aria-checked={urgent}><Tag label={urgent ? 'URGENT' : 'NORMAL'} color={urgent ? '#fff' : C.inkSoft} bg={urgent ? C.danger : C.line} /></Pressable>} />
        <Btn title={$t("app.screens.Hub.send_report", "Send report")} icon="flag" disabled={sending} onPress={send} />
        {bad ? <Card style={{ borderColor: C.danger, marginTop: 10 }}><Text accessibilityRole="alert" style={{ fontWeight: '700', color: C.ink }}>{$t('app.screens.Hub.not_sent', 'Your report was not sent.')} {bad}</Text>{loud ? <Btn small kind="danger" title={$t("app.screens.Hub.call_112", "Call 112")} style={{ marginTop: 8 }} onPress={() => dial('112')} /> : null}</Card> : null}
        {person ? <Card style={{ marginTop: 10 }}><Row icon="shield" tint={C.danger} title={isBlocked ? $t('app.screens.Hub.blocked', 'Blocked') : blockSure ? $t('app.screens.Hub.block_sure', 'Tap again to block') : $t('app.screens.Hub.block_too', 'Block this person')} sub={isBlocked ? $t('app.screens.Hub.block_undo', 'You can undo it in Muted & blocked. You can still send the report.') : $t('app.screens.Hub.block_too_sub', 'They can’t message or call you. They aren’t told.')}
          onPress={isBlocked ? undefined : () => { if (!blockSure) return setBlockSure(true); setBlockSure(false); block(person, true).then(() => show($t('app.screens.Hub.blocked', 'Blocked'))).catch(e => show(e.message, 'err')); }} /></Card> : null}
      </>) : (<>
        {sos ? <Card style={{ borderColor: C.danger, marginBottom: 10 }}><Text accessibilityRole="alert" style={{ fontWeight: '700', color: C.ink }}>{$t('app.screens.Hub.urgent_in', 'Your urgent report {t} is with our team. If somebody is in danger now, do not wait for us: call 112.').replace('{t}', sos.ticket)}</Text>
          {sos.lines.map(l => <Row key={l.value} icon="bell" title={l.value} sub={l.label} onPress={() => dial(l.value)} />)}</Card> : null}
        {mine.map(t => <Card holds key={t.id} style={{ marginBottom: 8 }} onPress={isSupport(t.category) ? () => navigation.navigate('SupportTicket', { id: t.id }) : undefined}><Row icon="flag" title={`${t.ticket} · ${plainKind(t.category, $t)}`} sub={`${plainState(t.status, $t)}${t.sla?.resolveDueAt && !t.sla?.resolvedAt ? ` · we'll reply by ${date(new Date(t.sla.resolveDueAt), { day: 'numeric', month: 'short' })}${t.sla.resolveOverdue ? ' (overdue)' : ''}` : ''} · ${ago(t.at)}`} right={t.priority === 'urgent' ? <Tag label={$t("app.screens.Hub.urgent", "URGENT")} color="#fff" bg={C.danger} /> : undefined} />
          {t.updates?.length ? <Text style={[T.body, { marginTop: 4 }]}>{t.updates[t.updates.length - 1].message}</Text> : null}
          {['actioned', 'closed'].includes(t.status) ? (t.rating ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Hub.you_rated_this", "You rated this")} <SkyStars n={t.rating.stars} size={13} /></Text>
            : <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4, marginTop: 6 }}><Text style={T.small}>{$t("app.screens.Hub.how_did_we_do", "How did we do?")}</Text>
              {[1, 2, 3, 4, 5].map(n => <Pressable key={n} accessibilityRole="button" accessibilityLabel={`${count(n, $t("app.screens.Hub.star_one", "star"), $t("app.screens.Hub.star_other", "stars"))}`} hitSlop={6}
                onPress={() => call<any>('POST', `/speakup/${t.id}/rate`, { stars: n }).then(r => setMine(m => m.map(x => (x.id === t.id ? r : x)))).catch((e: any) => show(e?.message ?? 'Not sent. Please try again.', 'err'))}><Text style={{ fontSize: vfs(22), color: C.violet }}><SkyGlyph name="star" off="☆" size={22} tone="accent" /></Text></Pressable>)}</View>) : null}
        </Card>)}
        {!mine.length || mineSt.err ? <LoadState loading={mineSt.loading && !mine.length} err={mineSt.err} onRetry={loadMine} empty={mineSt.done && !mine.length ? 'No tickets yet.' : null} /> : null}
      </>)}
    </Screen>{toast}</View>
  );
}

/** Public creator profile — the missing "other people's profile" screen. Vouches, Props, Stash, follow, message. */
import { LocalHeroButton } from './GlowNearby';
import { RateRing } from '../components/RateRing';
export function CreatorProfile(props: any) {
  const gone = useSocial(s => s.blocked.includes(props.route?.params?.id));
  // your own link, or your own name in a list: your own page, never one with Follow and Message to yourself
  const own = useSession(s => !!s.activeId && s.activeId === props.route?.params?.id);
  useEffect(() => { if (own) props.navigation.popTo('Main', { screen: tabAlias('Profile') }); }, [own]);
  if (own) return <Screen><Header title={$t("app.screens.Hub.profile", "Profile")} /></Screen>;
  return gone ? <Screen><Header title={$t("app.screens.Hub.profile", "Profile")} /><Card><Text style={T.small}>{$t("app.screens.Hub.you_blocked_this_account_you_can_undo_it", "You blocked this account. You can undo it in Muted & blocked.")}</Text></Card></Screen> : <CreatorProfileShown {...props} />;
}
function CreatorProfileShown({ navigation, route }: any) {
  const sky = useSkyline('glow');      // R190 Skyline: Follow and Message as the profile's two buttons; null (switch OFF) = today's buttons
  const id = route?.params?.id; const so = useSocial(); const c0 = creator(id); const f = useConfig(s => s.cfg.features); const tipOn = usePayShown('tip'), sellOn = usePayShown('product');
  const [v, setV] = useState<any>({ avg: null, count: 0, items: [] }); const [rating, setRating] = useState(5); const [txt, setTxt] = useState(''); const { toast, show } = useToast();
  const load = () => call<any>('GET', `/users/${id}/vouches`).then(setV).catch((e: any) => show(e?.message || 'Could not load vouches', 'err'));
  useEffect(() => { if (online() && f.vouches !== false) load(); }, [id]);
  // Signed in: profile header, follow state and the full Drops grid come from /users/{id}/posts.
  const [srv, setSrv] = useState<{ user: any; items: any[]; locked: boolean } | null>(null);
  const [srvErr, setSrvErr] = useState<string | null>(null);   // a profile that didn't load says so, instead of looking like an empty one
  const loadSrv = () => { if (online() && id) call<any>('GET', `/users/${id}/posts`).then(r => { setSrv(r); setSrvErr(null); }).catch((e: any) => setSrvErr(e?.message || 'Could not load posts')); };
  const ready = useSession(s => s.mode === 'online' && !!s.token);      // opened from a link: the sign-in can come after the page
  useEffect(loadSrv, [id, ready, so.following, so.requested]);      // the lists, not their length: read again when the server has answered, else the number of followers stays the old one
  const posts: any[] = srv ? srv.items : so.posts.filter(p => p.by === id);
  const nv = useViewer(); const nvOn = useViewerOn(); const openDrop = (p: any) => { const set = nvOn || videoPost(p) ? gridSet(posts, p.id, x => mediaUri(x)!) : null; if (!set) return navigation.navigate('PostDetail', { id: p.id }); nv.open({ ...set, actions: it => { nv.close(); navigation.navigate('PostDetail', { id: postOf(it.key) }); } }); };
  const c = (srv?.user ?? c0) as typeof c0;
  // Highlights row (saved Blinks), admin switch features.highlights
  const [hl, setHl] = useState<any[]>([]);
  useEffect(() => { if (online() && id && f.highlights !== false) call<any[]>('GET', `/users/${id}/highlights`).then(r => setHl((r ?? []).filter(h => h.count > 0))).catch(() => setHl([])); }, [id]);
  // Personas: the name + bio this viewer is meant to see (Inner Circle / work / public face).
  const personasOn = f.personas !== false; const [face, setFace] = useState<{ face: string; name: string; bio: string } | null>(null);
  const [work, setWork] = useState<{ ids: string[]; all: any } | null>(null);
  useEffect(() => { if (online() && id && personasOn) { call<any>('GET', `/users/${id}/face`).then(setFace).catch((e: any) => { if (e?.status !== 404) show(e?.message || 'Could not load profile', 'err'); }); call<any>('GET', '/me/personas').then(r => setWork({ ids: r.workIds, all: r })).catch(() => {}); } }, [id]);
  const multiOn = (f as any).multiIdentity === true; const [ident, setIdent] = useState<(Presentation & { active: 'personal' | 'creator' }) | null>(null);
  useEffect(() => { setIdent(null); if (online() && id && multiOn) call<any>('GET', `/users/${id}/identity`).then(setIdent).catch(() => setIdent(null)); }, [id, multiOn]);
  const creatorOn = ident?.active === 'creator';
  const shown = creatorOn ? { name: ident!.name, bio: ident!.bio } : { name: face?.name ?? c.name, bio: face ? face.bio : c.bio };
  const shownLinks: string[] = creatorOn ? ident!.links : (srv?.user?.links ?? []);
  const inWork = !!work?.ids.includes(id);
  // Asked only once the menu is open: the server answers 404 unless they are a verified professional with services.
  const jobsOn = useConfig(x => (x.cfg as any).addons?.glow?.jobs !== false); const [books, setBooks] = useState(false); const bookAs = c?.handle;
  const toggleWork = () => { if (!work) return; const ids = inWork ? work.ids.filter(x => x !== id) : [...work.ids, id];
    call<any>('PUT', '/me/personas', { close: work.all.close, work: work.all.work, workIds: ids }).then(r => { setWork({ ids: r.workIds, all: r }); show(inWork ? 'They now see your public face' : work.all.work ? 'They now see your work face' : 'Added — set up your work face in Personas'); }).catch(e => show(e.message, 'err')); };
  const bothOn = useConfig(x => (x.cfg.features as any).connectionsCenter === true) && online(); const [both, setBoth] = useState(false);
  const [more, setMore] = useState(false); const [dmGate, setDmGate] = useState<null | 'ask' | 'sent'>(null); const [blockSure, setBlockSure] = useState(false); const [restricted, setRestricted] = useState(false);
  useEffect(() => { setRestricted(!!srv?.user?.restricted); }, [srv?.user?.restricted]);
  useEffect(() => { setBooks(false); if (!more || !jobsOn || !bookAs || !online()) return; let live = true;
    call<any>('GET', `/users/${bookAs}/services`).then(r => { if (live) setBooks(!!r?.items?.some((i: any) => i.canBook !== false)); }).catch(() => {}); return () => { live = false; }; }, [more, jobsOn, bookAs]);
  const message = () => dmGate === 'ask' ? chat.friendRequest(c.handle).then(() => { setDmGate('sent'); show('Friend request sent — you can chat once they accept'); }).catch(e => show(e.message, 'err'))
            : chat.newConv([id], undefined, 'glow').then(cv => navigation.navigate('ChatRoom', { id: cv.id })).catch(e => { if (e.status === 403 && /friends/i.test(e.message ?? '')) { setDmGate('ask'); show(e.message); } else show(e.message, 'err'); });      // Message, or ask to be friends first; the same for both looks
  // Below the fold (Tagged, Kiosk, Passport, memberships, tip jar, shelf, cards: ~12 calls) mounts once the page is scrolled, or after a short pause.
  const [near, setNear] = useState(false); useEffect(() => { setNear(false); const t = setTimeout(() => setNear(true), 1500); return () => clearTimeout(t); }, [id]);
  const tabsOn = useSwitch('profileTabs'); const lineOn = useSwitch('profileLine');      // our own layout and the 24-hour line (OFF)
  const fl0 = followLabel(so, id); const fl = fl0 === 'Follow' && srv?.user?.followState === 'requested' ? 'Requested' : fl0; const following = fl !== 'Follow';
  return (
    <View style={{ flex: 1 }}><Screen pad={false} onScrollY={y => { if (y > 40 && !near) setNear(true); }}>
      <View style={{ alignItems: 'flex-end', paddingHorizontal: vsp(20), paddingTop: vsp(8) }}><SearchEntry navigation={navigation} from="profile" who={{ id: srv?.user?.id ?? id, name: shown.name }} /></View>
      <ProfileHero ours={tabsOn} line={lineOn ? srv?.user?.moodDrop?.text : undefined} onMutuals={bothOn ? () => setBoth(v => !v) : undefined} tag={srv?.user?.tagline ? String(srv.user.tagline).toUpperCase() : undefined} onStat={k => navigation.push('FollowList', { uid: srv?.user?.id ?? id, tab: k === 'following' ? 'following' : 'followers', name: shown.name })}
        user={{ name: shown.name, handle: `${c.handle}${c.city ? ` · ${c.city}` : ''}${face && face.face !== 'public' ? ` · ${face.face === 'close' ? 'Inner Circle face' : 'Work face'}` : ''}`, hue: c.hue, avatar: creatorOn && ident!.avatar ? ident!.avatar : (c as any).avatar, cover: srv?.user?.cover,
          profileVideo: srv?.user?.profileVideo, movingFace: srv?.user?.movingFace, theme: srv?.user?.theme, thanksFrame: srv?.user?.thanksFrame, aiPerson: srv?.user?.aiPerson, numbers: srv?.user?.parts?.numbers, song: srv?.user?.song, pronouns: srv?.user?.pronouns, ...(srv || !online() ? { posts: srv?.user?.posts ?? posts.length, followers: srv?.user?.followers ?? 0, following: srv?.user?.following ?? 0 } : {}), mutuals: srv?.user?.mutuals, mutualFriends: srv?.user?.mutualFriends }}
        top={<View style={{ flex: 1, flexDirection: 'row', justifyContent: 'space-between' }}><IconBtn dark name="back" label={$t("app.screens.Hub.back", "Back")} onPress={() => navigation.goBack()} /><IconBtn dark name="more" label={$t("app.screens.Hub.more_options", "More options")} onPress={() => setMore(m => !m)} /></View>} />
      <View style={{ paddingHorizontal: vsp(20) }}>
      <ShortIdChip id={srv?.user?.shortId} onCopied={() => show('ID copied')} />
      <VoiceIntroPlayer uid={srv?.user?.id ?? id} />
      {both && bothOn ? <SharedFriends uid={srv?.user?.id ?? id} navigation={navigation} /> : null}
      {more ? <Card style={{ marginTop: S.md }}>
        <Row icon="eye" title={restricted ? 'Unrestrict' : 'Restrict'} sub={restricted ? 'Their comments show to everyone again' : "Their comments only show to them; they aren't told"} onPress={() => { const want = !restricted; restrict(id, want).then(() => { setRestricted(want); setMore(false); show(want ? 'Restricted' : 'Unrestricted'); }).catch(e => show(e.message, 'err')); }} />
        <Row icon="close" tint={C.danger} title={blockSure ? 'Tap again to block' : 'Block'} sub={$t("app.screens.Hub.they_can_t_find_you_follow_you_or_messag", "They can't find you, follow you or message you")} onPress={() => { if (!blockSure) return setBlockSure(true); block(id, true).then(() => { show('Blocked'); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err')); }} />
        {books ? <Row icon="clock" title={$t("app.screens.Hub.book_a_session", "Book a session")} sub={$t("app.screens.Hub.book_a_session_sub", "Choose a service and a time. They confirm it.")} onPress={() => { setMore(false); navigation.navigate('BookService', { handle: bookAs }); }} /> : null}
        {id ? <LocalHeroButton uid={id} /> : null}
        {require('../lib/config').feature('brandEnquiries') ? <Row icon="send" title={$t("app.screens.Hub.work_with_me", "Work with me")} sub={$t("app.screens.Hub.send_a_brand_enquiry_em_13_112", "Send a brand enquiry")} onPress={() => { setMore(false); navigation.navigate('WorkWithMe', { userId: id }); }} /> : null}
        {(f as any).duoFeed === true && online() ? <Row icon="users" title={$t("app.screens.SocialMore.duo", "Videos for two")} sub={$t("app.screens.SocialMore.duo_row", "For friends: videos that suit you both")} onPress={() => { setMore(false); navigation.navigate('DuoFeed', { id }); }} /> : null}
        <PostAlertRow uid={id} show={show} /><FanNameRow uid={id} />
        <ProfileNote uid={id} />
        <ContactNoteRow userId={id} name={shown.name} navigation={navigation} />
        <Row icon="flag" tint={C.danger} title={$t("app.screens.Hub.report", "Report")} sub={$t("app.screens.Hub.harassment_impersonation_spam", "Harassment, impersonation, spam")} onPress={() => { setMore(false); navigation.navigate('SpeakUp', { target: { type: 'user', id } }); }} />
      </Card> : null}
      {shown.bio ? <Text style={{ lineHeight: 20, marginTop: S.md, ...(sky ? { color: sky.c.ink } : null) }}>{shown.bio}</Text> : null}
      {creatorOn && ident!.category ? <Text style={[T.small, { marginTop: 6, color: linkInk(), fontWeight: '700' }]}>{$t("app.screens.Hub.creator_category", "Creator · {c}").replace('{c}', ident!.category)}</Text> : null}
      {shownLinks.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginTop: 6 }}>{shownLinks.filter(l => /^https?:\/\//i.test(l)).map(l => <Text key={l} style={{ color: linkInk(), fontWeight: '700' }} {...linkKey(() => { Linking.openURL(l).catch(() => {}); })} onPress={() => Linking.openURL(l).catch(() => {})} accessibilityRole="link" numberOfLines={1}>{l.replace(/^https?:\/\/(www\.)?/i, '').replace(/\/$/, '')}</Text>)}</View> : null}
      {v.count ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Hub.vouched", "Vouched")} {Number(v.avg).toFixed(1)}<SkyGlyph name="star" off="★" size={12} /> {$t('app.screens.Hub.by_n', 'by {n}').replace('{n}', () => String(v.count))}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 14 }}>
        <Pop motionKey="glow.follow_button" trigger={fl} style={{ flex: 1 }}>{sky ? <SkylineButton sky={sky} title={following ? `✓ ${fl}` : fl} outline={following} onPress={() => so.follow(id)} /> : <Btn small icon={following ? 'check' : undefined} title={fl} kind={following ? 'ghost' : 'prism'} onPress={() => so.follow(id)} />}</Pop>
        {online() ? (sky ? <SkylineButton sky={sky} outline title={dmGate === 'sent' ? 'Friend request sent' : dmGate === 'ask' ? 'Send friend request' : 'Message'} disabled={dmGate === 'sent'} onPress={message} />
          : <Btn small kind="ink" title={dmGate === 'sent' ? 'Friend request sent' : dmGate === 'ask' ? 'Send friend request' : 'Message'} icon={dmGate ? 'user' : 'chat'} disabled={dmGate === 'sent'} style={{ flex: 1 }}
          onPress={message} />) : null}
      </View>
      <WaOnProfile id={id} />{/* ideas26 #17 (waTaps, OFF) */}
      {online() && (f as any).creatorRequests === true ? <Btn small kind="ghost" icon="bulb" title={$t("app.screens.Hub.request_a_drop", "Request a Drop")} style={{ marginTop: 8 }} onPress={() => navigation.navigate('Asks', { kind: 'request', creatorId: id, creatorName: shown.name })} /> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
        {f.money && f.tips && tipOn ? <Btn small kind="ghost" title={$t("app.screens.Hub.send_props", "Send Props")} icon="star" style={{ flex: 1 }} onPress={() => navigation.navigate('Props', { to: id })} /> : null}
        {f.money && f.store && sellOn ? <Btn small kind="ghost" title={$t("app.screens.Hub.their_kiosk", "Their Kiosk")} icon="shop" style={{ flex: 1 }} onPress={() => navigation.navigate('Stash', { creator: id })} /> : null}
      </View>
      {personasOn && work && online() ? <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={toggleWork} accessibilityRole="switch" accessibilityState={{ checked: inWork }} aria-checked={inWork} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 10 }}>
        <Icon name="shop" size={16} color={inWork ? C.violet : C.inkSoft} /><Text style={{ fontWeight: '700', color: inWork ? linkInk() : C.inkSoft }}>{inWork ? 'They see your work face · tap to undo' : 'Show them my work face'}</Text></Pressable> : null}
      <CodePosts uid={srv?.user?.id ?? ''} navigation={navigation} show={show} />
      {hl.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 14, paddingVertical: vsp(4) }} style={{ marginTop: S.lg }}>
        {hl.map(h => <Pressable key={h.id} onPress={() => navigation.navigate('Highlights', { userId: id })} style={{ alignItems: 'center', width: 70 }} accessibilityRole="button" accessibilityLabel={`Highlight ${h.title}`}>
          <View style={{ width: 64, height: 64, borderRadius: 32, padding: vsp(3), borderWidth: 2, borderColor: C.line }}>
            {h.cover?.mediaUrl ? <Media uri={pictureOf(h.cover)} hue={h.hue ?? h.cover.hue ?? 260} h={54} radius={27} /> : <View style={{ flex: 1, borderRadius: 27, backgroundColor: hueGround(h.hue), alignItems: 'center', justifyContent: 'center' }}><Icon name="star" size={20} color="#fff" /></View>}
          </View>
          <Text style={{ fontSize: vfs(11), fontWeight: '700', marginTop: 4, color: C.ink }} numberOfLines={1}>{h.title}</Text>
        </Pressable>)}
      </ScrollView> : null}
      {tabsOn ? <>{nv.viewer}<ProfileTabs uid={srv?.user?.id ?? id} name={shown.name} posts={posts} parts={srv?.user?.parts} navigation={navigation} open={openDrop} empty={$t('app.components.ProfileTabs.no_posts', 'No posts yet.')}
        state={!srv && online() ? <LoadState loading={!srvErr} err={srvErr} onRetry={loadSrv} /> : srv?.locked ? <Text style={T.small}>{$t("app.screens.Hub.this_profile_is_private_follow_to_see_th", "This profile is private — follow to see their Drops.")}</Text> : null} /></> :
      <CollapsibleSection screen="CreatorProfile" id="drops" index={0} title={`Posts · ${srv?.user?.posts ?? posts.length}`}>
        {!srv && online() ? <LoadState loading={!srvErr} err={srvErr} onRetry={loadSrv} /> : null}
        {srv?.locked ? <Text style={T.small}>{$t("app.screens.Hub.this_profile_is_private_follow_to_see_th", "This profile is private — follow to see their Drops.")}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{nv.viewer}{posts.map((p, gi) => <Rise motionKey="glow.grid_load" index={gi} key={p.id} style={{ width: dropWidth(srv?.user?.theme, gi, '32%') as any }}>{p.pinned ? <Drop motionKey="glow.pinned_post" style={{ position: 'absolute', top: 4, left: 4, zIndex: 2 }}><View accessible accessibilityLabel={$t("app.screens.Hub.pinned", "Pinned")}><Icon name="pin" size={16} color={C.ink} /></View></Drop> : null}<Pressable accessibilityRole="button" accessibilityLabel={pictureLabel(p as any, creator(p.by, p.authors).name)} style={{ width: '100%' }} onPress={() => openDrop(p)}><Media uri={p.mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? posterOf(p) : mediaUri(p.mediaUrl)} hue={p.hue} lens={lensOf(p)} h={dropHeight(srv?.user?.theme, gi, 130)} radius={12}>{p.mediaKind === 'video' || isVideoUrl(p.mediaUrl) ? <Icon name="play" size={18} color="#fff" /> : null}</Media></Pressable></Rise>)}</View>
      </CollapsibleSection>}
      {near ? <>
      {tabsOn && srv?.user?.parts?.together ? null : <TaggedShelf id={id} navigation={navigation} />}{/* with the new layout it is the Together tab */}
      <ShopShelf creatorId={id} navigation={navigation} />
      {!srv?.locked ? <><LoopPassportRow id={id} navigation={navigation} /><PassportRow id={id} navigation={navigation} /></> : null}
      {online() && !srv?.locked ? <MembersJoinCard creatorId={id} show={show} /> : null}
      {online() && !srv?.locked ? <JoinTiers creatorId={id} show={show} /> : null}
      {online() && !srv?.locked ? <Support creatorId={id} name={shown.name} show={show} /> : null}
      {online() && !srv?.locked ? <CreatorShelf creatorId={id} show={show} navigation={navigation} /> : null}
      <CreatorCards handle={c?.handle} navigation={navigation} />
      </> : null}
      {c?.handle ? <ChannelTrailer handle={c.handle} /> : null}
      {c?.handle ? <ProfileMore handle={c.handle} show={show} /> : null}
      {f.vouches !== false ? <CollapsibleSection screen="CreatorProfile" id="vouches" index={1} title={`Vouches · ${v.count}`}>
        {v.items.map((x: any) => <Card key={x.id} style={{ marginBottom: 8 }}><Text style={{ fontWeight: '700', color: C.ink }}><SkyStars n={x.rating} /> · {(x.author ?? x.by)?.handle ?? ''}</Text><Text style={{ marginTop: 4, color: C.ink }}>{x.text}</Text><Text style={[T.small, { marginTop: 4 }]}>{x.context === 'collab' ? 'Collab' : 'Creator'} · {ago(x.at)}</Text></Card>)}
        {online() ? <Card><Text style={T.tiny}>{sayWith($t('app.screens.Hub.vouch_for', "VOUCH FOR {x}"), c.name.split(' ')[0].toUpperCase())}</Text>
          <RateRing value={rating} onPick={setRating}><View style={{ flexDirection: 'row', gap: 4, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n => <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} accessibilityRole="button" key={n} onPress={() => setRating(n)} accessibilityLabel={`${n} stars`}><Text style={{ fontSize: vfs(26), color: n <= rating ? C.violet : C.line }}><SkyGlyph name="star" off="★" size={24} tone={n <= rating ? 'accent' : 'dim'} /></Text></Pressable>)}</View></RateRing>
          <Field value={txt} onChangeText={setTxt} placeholder={$t("app.screens.Hub.what_was_it_like_to_collab_follow_them", "What was it like to collab / follow them?")} maxLength={500} multiline />
          <Btn small title={$t("app.screens.Hub.post_vouch", "Post vouch")} onPress={() => call('POST', '/vouches', { userId: id, rating, text: txt.trim(), context: 'collab' }).then(() => { setTxt(''); show('Vouch posted'); load(); }).catch(e => show(e.message, 'err'))} />
          <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Hub.only_people_who_ve_actually_interacted_w", "Only people who've actually interacted with them can vouch.")}</Text></Card> : null}
      </CollapsibleSection> : null}
      </View>
      <View style={{ marginTop: 28 }}><PromoSlot placement="profile" /></View>
    </Screen>{toast}</View>
  );
}

/** Product detail with Real Talk (verified-purchase reviews). */
export function ProductView({ navigation, route }: any) {
  const id = route?.params?.id; const f = useConfig(s => s.cfg.features); const sellOn = usePayShown('product'); const [p, setP] = useState<any>(route?.params?.product ?? null); const [r, setR] = useState<any>({ avg: null, count: 0, items: [] });
  const [rating, setRating] = useState(5); const [txt, setTxt] = useState(''); const { toast, show } = useToast(); const [buyTap, setBuyTap] = useState(0); const [colour, setColour] = useState<{ id: string; name: string; price?: number | null; stock?: number | null } | null>(null);   // R72 productVariants  // glow.add_to_cart = the Buy tap
  const storeOn = useSwitch('store');
  const skyP = useSkyline('glow');      // R190 Skyline: price in the accent, reviews as divider rows; null (switch OFF) = today's look
  const [revErr, setRevErr] = useState<string | null>(null); const [pSt, setPSt] = useState<{ loading: boolean; err: string | null }>({ loading: !p, err: null });
  const load = () => call<any>('GET', `/store/products/${id}/reviews`).then(x => { setR(x); setRevErr(null); }).catch((e: any) => setRevErr(e?.message || 'Could not load reviews'));
  const loadProduct = () => { setPSt({ loading: true, err: null }); call<any[]>('GET', '/store').then(xs => { const hit = xs.find(x => x.id === id); setP(hit ?? null); setPSt({ loading: false, err: hit ? null : 'This product is no longer available.' }); }).catch((e: any) => setPSt({ loading: false, err: e?.message || 'Could not load this product' })); };
  const loadAll = () => { if (!p) loadProduct(); if (f.productReviews !== false) load(); };
  useEffect(() => { loadAll(); }, [id]);
  if (!storeOn) return <Screen><Header title={$t("app.screens.Hub.product", "Product")} /><NotReady always feature={$t("app.screens.Hub.product", "Product")} why={$t("app.screens.Hub.store_off", "The shop is turned off right now.")} /></Screen>;   // features.store (a money switch, admin)
  if (!p) return <Screen><Header title={$t("app.screens.Hub.product", "Product")} /><LoadState loading={pSt.loading} err={pSt.err} onRetry={loadAll} /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={p.title} sub={`by ${creator(p.creatorId).name}`} />
      <ZoomablePicture uri={p.mediaUrl ? mediaUri(p.mediaUrl) : null}><Media uri={mediaUri(p.mediaUrl)} hue={(p.title.length * 37) % 360} h={200} radius={18} /></ZoomablePicture>
      <MomentArt motionKey="both.moment_worthit_50" trigger={p.id} size={28} />
      <ProductHeart id={p.id} />
      <ProductSwatches id={p.id} mine={p.creatorId === useSession.getState().activeId} onPick={setColour} />
      {sellOn || (colour?.price ?? p.price.amount) === 0 ? <Swing motionKey="glow.shop_item" style={{ alignSelf: 'flex-start', marginTop: 12 }}><Text style={skyP ? [T.h1, { color: skyP.c.accent, fontFamily: skyP.font.heading }] : T.h1}>{colour?.price != null ? (colour.price === 0 ? 'Free' : rupees(colour.price)) : p.price.amount === 0 ? 'Free' : p.price.display}</Text></Swing> : null}
      {sellOn && p.compareAt && p.compareAt.display !== p.price.display ? <PriceChange motionKey="glow.price_change" oldText={p.compareAt.display} newText={p.price.display} style={T.body} /> : null}
      <Text style={{ marginTop: 6, lineHeight: 21, color: C.ink }}>{p.desc}</Text>
      {p.owned ? <Drop motionKey="glow.file_download" style={{ marginTop: 12 }}><Btn title={$t("app.screens.Hub.open_your_file", "Open your file")} icon="download" onPress={() => openPurchase(p.id, show)} /></Drop>
        : <>{p.price.amount > 0 && sellOn ? <><RefundRule creatorId={p.creatorId} /><FeeLine kind="product" amount={p.price.amount} creatorId={p.creatorId} /></> : null}{sellOn || p.price.amount === 0 ? <Pop motionKey="glow.add_to_cart" trigger={buyTap} style={{ marginTop: 12 }}><Btn title={(colour?.price ?? p.price.amount) === 0 ? 'Get it' : payTitle(colour?.price != null ? rupees(colour.price) : p.price.display)} onPress={() => { setBuyTap(n => n + 1); checkout('/store/orders', colour ? { productId: p.id, variantId: colour.id } : { productId: p.id }, show); }} /></Pop> : null}{sellOn ? <PartsOffer kind="product" amount={colour?.price ?? p.price.amount} path="/store/orders" body={colour ? { productId: p.id, variantId: colour.id } : { productId: p.id }} show={show} /> : null}</>}
      {sellOn && p.kind === 'physical' && typeof p.stock === 'number' && p.stock > 0 && p.stock <= 5 ? <Mo motionKey="glow.r72_kiosk_shop_paid_files_stock_low_pulse" style={{ marginTop: 6, alignSelf: 'flex-start' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.screens.Hub.only_n_left", "Only {n} left").replace('{n}', String(p.stock))}</Text></Mo> : null}
      {p.locked && sellOn ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Hub.the_file_unlocks_after_your_payment_is_c", "The file unlocks after your payment is confirmed.")}</Text> : null}
      {p.owned ? <Stamp motionKey="glow.buy_unlock" style={{ marginTop: 6, alignSelf: 'flex-start' }}><Text style={T.small} accessibilityLabel={$t("app.screens.Hub.unlocked", "Unlocked")}>{$t("app.screens.Hub.unlocked_it_s_yours", "Unlocked — it's yours")}</Text></Stamp> : null}
      {f.productReviews !== false ? <Section title={`Real Talk · ${r.count}${r.avg ? ` · ${Number(r.avg).toFixed(1)}${skyP ? ' stars' : '★'}` : ''}`}>
        {revErr ? <LoadState err={revErr} onRetry={load} /> : null}
        {r.items.map((x: any) => <Card key={x.id} style={skyP ? { marginBottom: 0, backgroundColor: 'transparent', borderWidth: 0, borderBottomWidth: 1, borderColor: skyP.c.line, borderRadius: 0, paddingHorizontal: 0 } : { marginBottom: 8 }}>{skyP ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 2 }} accessibilityLabel={`${x.rating} / 5`}>{[1, 2, 3, 4, 5].map(n => <Icon key={n} name="star" size={14} color={n <= x.rating ? skyP.c.accent : skyP.c.line} />)}<Text style={{ fontWeight: '700', color: skyP.c.ink, marginLeft: 4 }}>{x.verifiedPurchase ? '· Verified buyer' : ''}</Text></View> : <Text style={{ fontWeight: '700', color: C.ink }}>{'★'.repeat(x.rating)}{'☆'.repeat(5 - x.rating)} {x.verifiedPurchase ? '· Verified buyer' : ''}</Text>}<Text style={{ marginTop: 4, color: C.ink }}>{x.text}</Text></Card>)}
        <Card><RateRing value={rating} onPick={setRating}><View style={{ flexDirection: 'row', gap: 4, marginBottom: 8 }}>{[1, 2, 3, 4, 5].map(n => <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={n} accessibilityRole="button" accessibilityLabel={`${n} / 5`} accessibilityState={{ selected: n <= rating }} onPress={() => setRating(n)}><Text style={{ fontSize: vfs(24), color: n <= rating ? C.violet : C.line }}><SkyGlyph name="star" off="★" size={24} tone={n <= rating ? 'accent' : 'dim'} /></Text></Pressable>)}</View></RateRing>
          <Field value={txt} onChangeText={setTxt} placeholder={$t("app.screens.Hub.honest_thoughts_after_using_it", "Honest thoughts after using it")} maxLength={500} multiline />
          <Btn small title={$t("app.screens.Hub.post_review", "Post review")} onPress={() => call('POST', `/store/products/${id}/reviews`, { rating, text: txt.trim() }).then(() => { setTxt(''); show('Review posted'); load(); }).catch(e => show(e.message, 'err'))} />
          <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Hub.only_verified_buyers_can_post_real_talk", "Only verified buyers can post Real Talk.")}</Text></Card>
      </Section> : null}
    </Screen>{toast}</View>
  );
}


// ---------------- Helpdesk (EM-06 / EM-08, vibeloop3's #343): search, categories, availability, articles + votes ----------------
type HelpItem = { slug: string; title: string; summary?: string; category?: string; helpful?: number; unhelpful?: number };
type Avail = { status: 'available' | 'limited' | 'closed' | 'holiday' | 'temporarily_closed'; opens?: string; closes?: string; nextOpen?: string | number; ai?: boolean; emergency?: boolean; estimatedResponseHours?: number; message?: string };
const AVAIL_TEXT: Record<string, string> = { available: 'Support is available now', limited: 'Limited support right now', closed: 'Support is closed now', holiday: 'Holiday support schedule', temporarily_closed: 'Support is temporarily closed' };

export function AvailabilityBadge({ department }: { department?: string }) {
  const moHours = useMotion('both.support_hours');
  const sky = useSkyline('glow');   // Skyline: the clock already marks the state (no extra dot) and a server time string reads as a day and time
  const [a, setA] = useState<Avail | null>(null);
  useEffect(() => { call<Avail>('GET', `/support/availability${department ? `?department=${department}` : ''}`).then(setA).catch(() => setA(null)); }, [department]);
  if (!a) return null;
  const on = a.status === 'available';
  return (
    <Card style={{ marginBottom: 12, borderColor: on ? C.mint : C.line }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Fx on={moHours} kind="sway"><View accessibilityElementsHidden importantForAccessibility="no"><Icon name="clock" size={18} color={C.ink} /></View></Fx><Text style={[T.h3, { color: C.ink }]}>{sky ? '' : on ? '● ' : '○ '}{AVAIL_TEXT[a.status] ?? a.status}</Text></View>
      <Text style={T.small}>{[a.opens && a.closes ? `Hours ${a.opens}–${a.closes} IST` : '', a.nextOpen && !on ? `Opens ${typeof a.nextOpen === 'number' || (sky && /^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(a.nextOpen)) ? dateTime(new Date(typeof a.nextOpen === 'number' ? a.nextOpen : /(Z|[+-]\d\d:?\d\d)$/.test(a.nextOpen) ? a.nextOpen : a.nextOpen + '+05:30'), { weekday: 'short', hour: 'numeric', minute: '2-digit' }) : sky && !isNaN(Date.parse(a.nextOpen)) ? dateTime(new Date(a.nextOpen), { weekday: 'short', hour: 'numeric', minute: '2-digit' }) : a.nextOpen}` : '', a.estimatedResponseHours ? `Usual reply within ${a.estimatedResponseHours} h` : '', a.message ?? ''].filter(Boolean).join(' · ') || 'You can leave a ticket any time — we reply in order.'}</Text>
    </Card>
  );
}

// Verified support channels (#343); ?state= uses the state's own channels where an admin set them. Works signed out.
function SupportContacts({ module }: { module: 'glow' | 'hush' }) {
  const state = useChat(s => (s.profile as any)?.state) as string | undefined;
  const [ch, setCh] = useState<Channels | null>(null);
  useEffect(() => { call<any>('GET', `/support/contacts?module=${module}${state ? `&state=${encodeURIComponent(state)}` : ''}`).then(r => setCh(r.channels ?? {})).catch(() => setCh(null)); }, [module, state]);
  if (!ch || !Object.keys(ch).length) return null;
  return <CollapsibleSection screen="AvailabilityBadge" id="contact-us" index={0} title={$t("app.screens.Hub.contact_us", "Contact us")}><Card><ContactRows channels={ch} /></Card></CollapsibleSection>;
}

function HelpCentreTop({ module, navigation }: { module: 'glow' | 'hush'; navigation: any }) {
  const moHelp = useMotion('both.help_search_help'); const loop = useSwitch('loopLook');      // the new look: four tiles first (package, care.tsx)
  const [home, setHome] = useState<{ welcome?: string; categories: { id: string; name: string; articles: HelpItem[] }[]; popular: HelpItem[] } | null>(null);
  const botOn = useConfig(x => chatbotOn(x.cfg.features));   // R44 #10 (OFF)
  const rajiA = useSwitch('raji01'), rajiB = useSwitch('rji'); const rajiOn = rajiA && rajiB;      // RAJI 1.0: Ask RAJI from Help (owner 15 Dec), only while RAJI is on
  const [q, setQ] = useState(''); const [res, setRes] = useState<{ items: HelpItem[]; contactSupport: boolean } | null>(null); const [failed, setFailed] = useState(false), [tries, setTries] = useState(0); const [open, setOpen] = useState<string | null>(null);
  const [down, setDown] = useState(false); const [again, setAgain] = useState(0);      // Help did not open: say so, and keep the way to a person
  useEffect(() => { let live = true; call<any>('GET', `/support/help/home?module=${module}`).then(r => { if (live) { setHome(r); setDown(false); } }, e => { if (live) { setHome(null); setDown(e?.status !== 404); } }); return () => { live = false; }; }, [module, again]);
  useEffect(() => { const k = q.trim(); setFailed(false); if (k.length < 2) { setRes(null); return; } let live = true; const t = setTimeout(() => call<any>('GET', `/support/help/search?q=${encodeURIComponent(k)}`).then(r => { if (live) setRes(r); }, () => { if (live) { setRes(null); setFailed(true); } }), 300); return () => { live = false; clearTimeout(t); }; }, [q, tries]);
  if (!home && down) return (<View>
    <LoadState err={$t('app.screens.Hub.home_failed', 'Help did not open. Check your internet and try again.')} onRetry={() => setAgain(n => n + 1)} />
    <Btn icon="chat" title={$t("app.screens.Hub.contact_support", "Contact support")} style={{ marginBottom: 12 }} onPress={() => navigation.navigate('ContactSupport', { module })} />
  </View>);
  if (!home) return null;  // older server: the Content Hub pages below still work
  const go = (slug: string) => navigation.navigate('HelpArticle', { slug });
  return (
    <View>
      <QuietHead who="help" line={$t("app.engines.QuietLook.wrong", "What went wrong?")} small={$t("app.engines.QuietLook.wrong_small", "Say it in your own words, or write to a person.")} />
      {home.welcome ? <Text style={[T.small, { marginBottom: 8 }]}>{home.welcome}</Text> : null}
      <Field value={q} onChangeText={setQ} placeholder={$t("app.screens.Hub.search_help_short", "Search help")} />
      {rajiOn && !loop ? <Btn small icon="spark" title={$t("app.screens.Hub.ask_raji", "Ask RAJI")} onPress={() => navigation.navigate('RajiAsk', q.trim().length >= 2 ? { text: q.trim() } : undefined)} style={{ alignSelf: 'flex-start', marginBottom: 8 }} /> : null}
      {failed ? <LoadState err={$t('app.screens.Hub.search_failed', 'Search did not work. Check your internet and try again.')} onRetry={() => setTries(n => n + 1)} /> : null}
      {q.trim().length >= 2 && !res && !failed ? <Fx on={moHelp} kind="nudge" style={{ alignSelf: 'flex-start', marginBottom: 8 }}><Text style={{ color: C.inkSoft, fontWeight: '900', letterSpacing: 2 }} accessibilityLabel={$t("app.screens.Hub.searching", "Searching")}>•••</Text></Fx> : null}
      {res ? <Card style={{ marginBottom: 12 }}>{res.items.length ? res.items.map(i => <Row key={i.slug} icon="book" title={i.title} sub={i.summary} onPress={() => go(i.slug)} />)
        : <Text style={T.small}>{$t("app.screens.Hub.no_articles_matched", "No articles matched.")}</Text>}
        {res.contactSupport ? <Btn small kind="ghost" icon="flag" title={$t("app.screens.Hub.contact_support", "Contact support")} onPress={() => navigation.navigate('ContactSupport', { module, ...(q.trim().length >= 4 ? { subject: q.trim().slice(0, 120) } : {}) })} style={{ marginTop: 8 }} /> : null}</Card> : null}
      {loop ? <View style={{ marginBottom: S.md }}><HubTiles doors={[...(rajiOn ? [{ key: 'raji', icon: 'spark' as const, title: $t("app.screens.Hub.ask_raji", "Ask RAJI"), open: () => navigation.navigate('RajiAsk', q.trim().length >= 2 ? { text: q.trim() } : undefined) }] : []),
        { key: 'write', icon: 'chat' as const, title: $t("app.screens.Hub.contact_support", "Contact support"), sub: $t("app.screens.Hub.a_person_reads_it", "A person reads it"), open: () => navigation.navigate('ContactSupport', { module }) },
        { key: 'safe', icon: 'shield' as const, title: $t("app.screens.SafetyCentre.safety_centre", "Safety centre"), sub: $t("app.screens.SafetyCentre.tools_to_stay_in_control_of_who_reaches_", "Tools to stay in control of who reaches you"), open: () => navigation.navigate('SafetyCentre') },
        { key: 'up', icon: 'bolt' as const, title: $t("app.screens.Hub.service_status", "Service status"), sub: $t("app.screens.Hub.is_something_down_right_now_check_here_f", "Is something down right now? Check here first"), open: () => navigation.navigate('ServiceStatus') }]}><></></HubTiles></View> : null}
      <AvailabilityBadge />
      {botOn ? <Btn icon="chat" kind="ghost" title={$t("app.screens.Hub.ask_saathi_automated_helper", "Ask Saathi (automated helper)")} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('Saathi', { module })} /> : null}
      {loop ? null : <Btn icon="chat" title={$t("app.screens.Hub.contact_support", "Contact support")} style={{ marginBottom: 12 }} onPress={() => navigation.navigate('ContactSupport', { module })} />}
      <SupportContacts module={module} />
      {home.popular?.length ? <CollapsibleSection screen="AvailabilityBadge" id="popular" index={1} title={$t("app.screens.Hub.popular", "Popular")}><Card>{home.popular.slice(0, 6).map(i => <Row key={i.slug} icon="spark" title={i.title} sub={i.summary} onPress={() => go(i.slug)} />)}</Card></CollapsibleSection> : null}
      {home.categories?.length ? <CollapsibleSection screen="AvailabilityBadge" id="topics" index={2} title={$t("app.screens.Hub.topics", "Topics")}><Card>{home.categories.map(c => <View key={c.id}>
        <Row icon="book" title={c.name} sub={`${count(c.articles.length, $t("app.screens.Hub.article_one", "article"), $t("app.screens.Hub.article_other", "articles"))}`} onPress={() => setOpen(open === c.id ? null : c.id)} />
        {open === c.id ? c.articles.map(a => <Row key={a.slug} title={`   ${a.title}`} onPress={() => go(a.slug)} />) : null}
      </View>)}</Card></CollapsibleSection> : null}
    </View>
  );
}

export function HelpArticle({ navigation, route }: any) {
  const slug = route?.params?.slug; const { toast, show } = useToast(); const [a, setA] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [voted, setVoted] = useState<boolean | null>(null);
  const guideMod = route?.params?.module; // R62 guides (vibeloop5 b9e74fe1) live under /learn/guides/{slug}?module=
  const load = () => call<any>('GET', guideMod ? `/learn/guides/${encodeURIComponent(slug)}?module=${encodeURIComponent(guideMod)}` : `/support/help/${encodeURIComponent(slug)}`).then(r => { setA(r); setErr(null); }).catch(e => setErr(e.message));
  usePulled(() => load());
  useEffect(() => { load(); }, [slug]);
  // R71 #40 "Read next" (OFF): the guide after this one in its own section's order; the person's own reads, nothing sent beyond the list request.
  const nextOn = useConfig(x => x.cfg.features.learnReadNext === true); const [nextG, setNextG] = useState<any>(null);
  useEffect(() => { setNextG(null); if (!nextOn || !guideMod || !a?.section || a?.slug !== slug) return; let live = true;
    call<any>('GET', `/learn/guides?module=${encodeURIComponent(guideMod)}&section=${encodeURIComponent(a.section)}`).then(r => { if (live) setNextG(readNext(r?.items ?? [], slug)); }).catch(() => {}); return () => { live = false; }; }, [nextOn, guideMod, a?.section, a?.slug, slug]);
  const vote = (helpful: boolean) => { if (guideMod) return show('Votes are only for help articles', 'err'); if (!online()) return show('Sign in to vote', 'err'); call('POST', `/support/help/${encodeURIComponent(slug)}/vote`, { helpful }).then(() => { setVoted(helpful); show('Thanks for the feedback'); }).catch(e => show(e.message, 'err')); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={a?.title ?? 'Help'} sub={a?.category ?? ''} />
      {err ? <LoadState err={err} onRetry={load} /> : !a ? <LoadState loading /> : <>
        <Card style={{ marginBottom: 12 }}><ArticleBody body={a.body ?? a.summary ?? ''} media={a.media} />
          {(a.steps ?? []).map((st: any, i: number) => <Text key={i} style={[T.body, { marginTop: 6 }]}>{i + 1}. {typeof st === 'string' ? st : st.text}</Text>)}</Card>
        {guideMod && a?.slug ? <FinishedButton slug={a.slug} mode={guideMod} /> : null}
        {(a.actions ?? []).length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>{a.actions.map((x: any) => <Btn key={x.route} small title={x.label} onPress={() => { try { navigation.navigate(x.route); } catch {} }} />)}</View> : null}
        <Card style={{ marginBottom: 12 }}><Text style={T.h3}>{$t("app.screens.Hub.was_this_helpful", "Was this helpful?")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Chip label={$t("app.screens.Hub.yes", "Yes")} icon="check" active={voted === true} onPress={() => vote(true)} /><Chip label={$t("app.screens.Hub.no", "No")} icon="close" active={voted === false} onPress={() => vote(false)} /></View>
          {voted === false ? <Btn small kind="ghost" icon="flag" title={$t("app.screens.Hub.contact_support", "Contact support")} style={{ marginTop: 8 }} onPress={() => navigation.navigate('ContactSupport')} /> : null}</Card>
        {nextG ? <Card style={{ marginBottom: 12 }} onPress={() => navigation.replace('HelpArticle', { slug: nextG.slug, module: guideMod })}><Text style={T.tiny}>{$t("app.screens.Hub.read_next", "READ NEXT")}</Text><Text style={T.h3}>{nextG.title}</Text>{nextG.minutes ? <Text style={T.small}>{nextG.minutes} {$t("app.screens.Hub.min", "min")}</Text> : null}</Card> : null}
        {(a.related ?? []).length ? <CollapsibleSection screen="HelpArticle" id="related" index={0} title={$t("app.screens.Hub.related", "Related")}><Card>{a.related.map((r: any) => <Row key={r.slug} icon="book" title={r.title} onPress={() => navigation.push('HelpArticle', { slug: r.slug })} />)}</Card></CollapsibleSection> : null}
      </>}
    </Screen>{toast}</View>
  );
}

/** EM-08-005 inline help media (vibeloop3 #343: media[{url, alt, caption, afterParagraph}]). Paragraphs are split on
 *  blank lines; each item renders after paragraph N (0 = before the first). Videos open the in-app player. */
function ArticleBody({ body, media }: { body: string; media?: { url: string; alt: string; caption?: string; afterParagraph?: number }[] }) {
  const paras = String(body).split(/\n\s*\n/); const items = Array.isArray(media) ? media : [];
  const at = (n: number) => items.filter(m => Math.max(0, Math.min(paras.length, Number(m.afterParagraph) || 0)) === n);
  const show = (m: { url: string; alt: string; caption?: string }, k: string) => {
    const uri = mediaUri(m.url) ?? m.url;
    return (<View key={k} style={{ marginVertical: 8 }}>
      {isVideoUrl(m.url) ? <View accessibilityLabel={m.alt} style={{ borderRadius: 12, overflow: 'hidden' }}><VideoClip uri={uri} h={200} autoPlay={false} sound low seek ctlTop={14} /></View> : <Image source={{ uri }} style={{ width: '100%', height: 200, borderRadius: 12, backgroundColor: C.line }} resizeMode="cover" accessible accessibilityLabel={m.alt} />}
      {m.caption ? <Text style={[T.small, { marginTop: 4 }]}>{m.caption}</Text> : null}
    </View>);
  };
  return (<View>
    {at(0).map((m, i) => show(m, `m0-${i}`))}
    {paras.map((p, i) => <View key={i}><Text style={{ lineHeight: 22, color: C.ink, marginTop: i ? 10 : 0 }}>{p}</Text>{at(i + 1).map((m, j) => show(m, `m${i + 1}-${j}`))}</View>)}
  </View>);
}

/** Shop Shelf (SOC-124): the creator's active products on their profile (GET /store?creator=, vibeloop3's store). Hidden
 *  when there are none or the store is switched off. Tapping opens the product (purchase happens there, server-verified). */
/** GET /store sends { amount, display }: drawn as it was, the object broke the whole profile page. */
const shelfPrice = (x: any): string => (x && typeof x === 'object' ? (x.amount === 0 ? 'Free' : String(x.display ?? '')) : String(x ?? ''));
function ShopShelf({ creatorId, navigation }: { creatorId: string; navigation: any }) {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { if (online() && creatorId) call<any[]>('GET', `/store?creator=${encodeURIComponent(creatorId)}&limit=12`).then(r => setItems((r ?? []).filter(p => p.active !== false))).catch(() => setItems([])); }, [creatorId]);
  if (!items.length) return null;
  return (
    <CollapsibleSection screen="HelpArticle" id="shop" index={1} title={`Shop · ${items.length}`}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
        {items.map(p => <Pressable key={p.id} onPress={() => navigation.navigate('ProductView', { id: p.id, product: p })} accessibilityRole="button" accessibilityLabel={`${p.title}, ${shelfPrice(p.price)}`}
          style={{ width: 150 }}><Card style={{ padding: vsp(10) }}>
            <Text style={[T.h3, twoLines(T.h3.fontSize)]} numberOfLines={2}>{p.title}</Text>
            <Text style={[T.small, { marginTop: 4 }]}>{shelfPrice(p.price)}{p.stock === 0 ? ' · sold out' : ''}</Text>
            {p.owned ? <Tag label={$t("app.screens.Hub.yours", "YOURS")} /> : null}{p.demo ? <Tag label={$t("app.screens.Hub.demo", "DEMO")} /> : null}
          </Card></Pressable>)}
      </ScrollView>
    </CollapsibleSection>
  );
}


/** R163 "Tagged" (features.taggedTab, OFF): Drops by others that name this person as an accepted collaborator. The server applies every visibility rule. */
function TaggedShelf({ id, navigation }: { id: string; navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any).taggedTab === true); const [d, setD] = useState<any>(null); const items: any[] = d?.items ?? []; const path = `/users/${id}/tagged`;
  useEffect(() => { if (on && online() && id) call<any>('GET', path).then(setD).catch(() => setD(null)); }, [on, id]);
  if (!on || !items.length) return null;
  const cell = (p: any) => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={p.text || $t("app.screens.Hub.tagged_drop", "Tagged Drop")} onPress={() => navigation.navigate('PostDetail', { id: p.id })} style={{ width: '32%', aspectRatio: 1, borderRadius: 10, backgroundColor: `hsl(${p.hue ?? 200}, 60%, 85%)`, padding: vsp(6), justifyContent: 'flex-end' }}>
    <Text style={T.small} numberOfLines={3}>{p.text}</Text></Pressable>;
  return (
    <CollapsibleSection screen="CreatorProfile" id="tagged" index={1} title={`${$t("app.screens.Hub.tagged", "Tagged")} · ${items.length}${d.nextCursor ? '+' : ''}`}>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {items.map(cell)}<MoreRows path={path} first={d} row={cell} />
      </View>
    </CollapsibleSection>
  );
}

// How-to videos of every module that has one uploaded (features.appTour); nothing shows until the admin uploads a video.
function HowToVideos() { return useFeature('appTour') ? <>{TOUR_MODULES.map(m => <HowItWorks key={m} module={m} />)}</> : null; }
