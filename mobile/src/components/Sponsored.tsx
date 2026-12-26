import { tapBack } from '../lib/rtl';
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { aboutLine, AdWordsLine } from '../ads/adExtras';
import { altOf, captionEdit, wordsOf } from '../ads/adWords';
import { isVideoUrl } from '../lib/uploads';
import { adButtonArt } from '../lib/adButton';
import { noGreen } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { Seals } from './Seals';
import { AudioPlayer } from './AudioPlayer';
import { adAreaQuery } from '../lib/adArea';
import { adButton } from '../lib/adButton';
// #74 In-app ad surfaces — Glow only. Sponsored cards for the feed and explore, a full-screen sponsored page for Flicks
// and Blinks. Every ad shows a clear "Sponsored" label with Why this ad · Hide · Report. Events go to the server with the
// sealed delivery token: impression on show, view after ≥2 s on screen, click on the call to action.
// Owner decision 28 Nov 2026: Hush may carry ads too, but ONLY in the hush_* places below (chat list, Moods, Channels
// discovery, business directory), only when the server returns one (each place has its own admin switch, off by default),
// and never inside a conversation, call, Vault, payment, security or support screen: those screens never render this.
// Glow places still render nothing while Hush is open, and Hush places render nothing in Glow.
import { sendReport, reportWords, ReportState } from '../lib/report';
import { useFocus } from '../lib/focusView';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, Pressable, Image, Linking, StyleSheet, Platform, AppState, Dimensions, useWindowDimensions } from 'react-native';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import { AdEvent, AdSeen, onScreen, seenOf } from '../lib/adSeen';
import { atEdge, backSoon, GLANCE, SLIP, YOUNG_MS, type AdMore } from '../lib/adSlip';
import { handyNum, handyOn } from '../handy/store';
import { VideoClip } from './VideoClip';
import { KeptSpeaker } from './SpeakerBtn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C, S, T } from '../theme/tokens';
import { CC } from '../chat/theme';   // Hush rows use the Hush palette
import { Card, Btn, Tag } from './UI';
import { Icon } from './Icon';
import { AdLeadForm } from './AdLeadForm';
import { AdCards, AdEventJoin, AdEventLine } from './AdCards';
import { adCards } from '../lib/adCards';
import { adPages, pageAfter, type AdPage } from '../lib/adPages';
import { call, online, useSession } from '../lib/api';
import { useConfig, useSwitch } from '../lib/config';
import { same, scope } from '../lib/accountScope';
import { joinResult } from '../lib/publicGroups';
import { useMoney } from '../screens/Money2';
import { Fx, useMotion } from '../lib/motion';
import { Ev, Leaving, useLeave } from '../lib/motionEvent';
import { AdGame } from './engines/live27/shop';   // playableAd (OFF): a small game staff said yes to
import { AdEffect } from '../lib/effectsKit';   // adEffects (OFF): the advertiser's entrance + highlight on the picture
import { MomentArt } from './MomentArt';

export type HushPlace = 'hush_inbox' | 'hush_moods' | 'hush_channels' | 'hush_directory';
export type Place = 'feed' | 'explore' | 'search' | 'settings' | 'flicks' | 'blinks' | 'video_pre' | 'video_post' | HushPlace;
const isHush = (p: Place) => p.startsWith('hush_');
/** The nine reasons (server: ad_view_rules.AD_REPORT_CODES). */
export const AD_REPORT_REASONS: [string, string][] = [['misleading', 'Misleading'], ['scam', 'Scam or suspicious link'], ['unsuitable', 'Not suitable'], ['harmful', 'Harmful'], ['impersonation', 'Pretends to be someone else'], ['fake_offer', 'Fake offer'], ['wrong_info', 'Wrong product details'], ['privacy', 'Privacy worry'], ['other', 'Something else']];
type Ad = { campaignId?: string; id?: string; label: string; sponsor: string; title?: string; body?: string; cta?: string | null; url?: string; link?: { kind: string; name: string; host: string } | null; profile?: { id: string; handle?: string; name?: string } | null; mediaUrl?: string; token?: string; type?: string; learnRoute?: { id: string; name: string } | null; /** plain sentences for this viewer, from the server */ why?: string[]; /** what the ad tells about itself */ about?: { category?: string; until?: number } | null };
/** Ads 26 Dec G6: before a tap, what the link opens (the server's words: the kind's name and the site). */
const opensLine = (l: { name: string; host: string }) => $t('app.ads.plain.link_opens', 'Opens {name}: {h}').replace('{name}', l.name).replace('{h}', l.host);
/** The kind of device, for ads made for one kind (contract v1 §5). A size, nothing that names the phone. */
const adForm = () => { const { width, height } = Dimensions.get('window'); return Platform.OS === 'web' && width >= 1024 ? 'computer' : Math.min(width, height) >= 600 ? 'tablet' : 'mobile'; };
const SESSION = Math.random().toString(36).slice(2, 14);
const HIDDEN_KEY = 'vibeloop-hidden-ads';
let hidden: Set<string> | null = null;
const loadHidden = async () => { if (hidden) return hidden; try { hidden = new Set(JSON.parse((await AsyncStorage.getItem(HIDDEN_KEY)) || '[]')); } catch { hidden = new Set(); } return hidden; };
const abs = (u?: string) => (!u ? null : u.startsWith('/') ? useSession.getState().apiUrl + u : u);
// One after another: the server refuses a "complete" that arrives before its "view".
let sent: Promise<unknown> = Promise.resolve(); const used = new WeakSet<Ad>();
/** The video right before a full-screen ad: its creator may have a share of it (adShare). The server checks the video. */
const after = new WeakMap<Ad, string>(); export const cameAfter = (ad: Ad, postId?: string) => { if (postId) after.set(ad, postId); };
const event = (ad: Ad, type: AdEvent, more?: AdMore, no?: (reason: string) => void) => { used.add(ad); if (ad.campaignId) sent = sent.then(() => call('POST', `/ads/campaigns/${ad.campaignId}/event`, { type, session: SESSION, token: ad.token ?? '', ...more, ...(after.has(ad) ? { after: after.get(ad) } : {}) })).then((r: any) => { if (r?.counted === false && r.reason) no?.(r.reason); }).catch(() => {}); };
/** The ad's token lasts an hour on the server: one nobody has seen by then is fetched again. */
const FRESH_MS = 50 * 60_000;

/** Fetches one ad for a placement. null while loading / when there's none / in Hush / when ads are off. */
/** near: the post shown just before the ad; the server reads its topic so a business's "never next to" topics are kept (ads_reach). */
export function useAd(place: Place, near?: string, words?: string) {
  const on = useMoney('ads', null); const mod = useSession(s => s.module); const [ad, setAd] = useState<Ad | null>(null); const [again, setAgain] = useState(0);
  useEffect(() => {
    if (!ad) return; const at = Date.now();
    const t = setInterval(() => { if (Date.now() - at > FRESH_MS) { clearInterval(t); if (!used.has(ad)) setAgain(n => n + 1); } }, 60_000);
    return () => clearInterval(t);
  }, [ad]);
  useEffect(() => {
    if (!on || (mod === 'chat') !== isHush(place) || !online()) { setAd(null); return; }   // each side only asks for its own places
    let alive = true;
    Promise.all([adAreaQuery(place, Platform.OS).then(q => call<any>('GET', `/ads/slot?place=${place}${near ? `&near=${encodeURIComponent(near)}` : ''}${place === 'search' && words ? `&q=${encodeURIComponent(words.slice(0, 80))}` : ''}${q}${(useConfig.getState().cfg.features as any).adsDevice === true ? `&form=${adForm()}` : ''}`)), loadHidden()]).then(([r]) => { const a: Ad | null = r?.ad ?? null; if (alive) setAd(a && !hidden!.has(a.campaignId ?? a.id ?? '') ? a : null); }).catch(() => alive && setAd(null));
    return () => { alive = false; };
  }, [on, mod, place, again, near, words]);
  return (mod === 'chat') !== isHush(place) ? null : ad;
}

/** The video of an ad, if it has one (server cr_json). */
const adMedia = (ad: Ad | null, kind: string) => ((ad as any)?.creative?.media as { url: string; kind: string; durationSec?: number }[] | undefined)?.find(m => m.kind === kind);
/** An ad's one video and one picture: from its own part, else the file of the plain form (a video there was drawn as a picture, so people saw an empty box). */
const adClip = (ad: Ad | null) => adMedia(ad, 'video')?.url ?? (isVideoUrl(ad?.mediaUrl) ? ad!.mediaUrl : undefined);
const adPic = (ad: Ad | null) => adMedia(ad, 'image')?.url ?? (isVideoUrl(ad?.mediaUrl) ? undefined : ad?.mediaUrl);
/** How long a full-screen ad stays before the next Blink: a video may finish (plus time to load), a picture has 6 s. */
export const adStay = (ad: Ad | null) => { const v = adMedia(ad, 'video'); return v || adClip(ad) ? (Math.min(v?.durationSec || 15, 60) + 4) * 1000 : 6000; };

/** The ad's one button, with a line under it (the number, a question or what went wrong). null: no button. */
function useAdButton(ad: Ad | null, click: () => void) {
  const f = useConfig(s => s.cfg.features) as any; const nav = useNavigation<any>(); const b = adButton(ad, f);
  const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false); const [note, setNote] = useState<string | null>(null); const [form, setForm] = useState(false);
  useEffect(() => { setSure(false); setNote(null); setForm(false); }, [ad]);
  if (!b) return null;
  const open = async (ask: () => Promise<any>) => {
    const mine = scope(); setBusy(true); setNote(null);
    try {
      await sent;      // the server answers only people it knows were shown this ad
      const r = await ask(); if (!same(mine)) return; const j = joinResult({ ...r, id: r?.convId ?? r?.id });
      if ('asked' in j) return setNote($t("app.components.Sponsored.asked_admins", "The group's admins were asked to let you in."));
      await require('../chat/useChat').chat.refreshConvs(); if (same(mine)) nav.navigate('ChatRoom', { id: j.open });
    } catch (e: any) { if (same(mine)) setNote(e?.message || $t("app.components.Sponsored.did_not_open", "That didn't open. Try again.")); } finally { setBusy(false); }
  };
  const press = async () => {
    if (b.does === 'group' && !sure) {
      const mine = scope(), inIt = () => require('../chat/useChat').useChat.getState().convs.some((c: any) => c.id === b.id);
      if (!inIt()) { setBusy(true); await require('../chat/useChat').chat.refreshConvs().catch(() => {}); setBusy(false); if (!same(mine)) return; }      // Glow may not have loaded the chats yet
      if (inIt()) { click(); return nav.navigate('ChatRoom', { id: b.id }); }      // already a member
    }
    if (b.does === 'group' && !sure) return setSure(true);      // joining shows your name to the members: asked first
    click(); setSure(false);
    if (b.does === 'form') return setForm(true);
    if (b.does === 'learn') nav.navigate('LearnRouteDetail', { id: b.id });
    else if (b.does === 'chat') open(() => call('POST', `/ads/creatives/${encodeURIComponent(b.id)}/chat`));
    else if (b.does === 'group') open(() => call('POST', `/groups/${encodeURIComponent(b.id)}/join`));
    else if (b.does === 'profile') nav.navigate('CreatorProfile', { id: b.id });
    else Linking.openURL(b.url).catch(() => {});
  };
  return { title: sure ? $t("app.components.Sponsored.yes_join", "Yes, join") : b.title, link: b.does === 'link', busy, press, form: b.does === 'form' && form ? { form: b.form, shown: () => sent, onClose: () => setForm(false) } : null,
    under: b.does === 'call' ? b.phone : b.does === 'group' && sure ? `${$t("app.components.Sponsored.join_group_sure", "Join this group? Its members will see you:")} ${b.group}` : note };
}

/** Reports an ad only while it is on the screen. `page`: a full-screen ad, which its list says is showing; otherwise `box` is measured. */
function useAdEvents(ad: Ad | null, page?: boolean) {
  const box = useRef<React.ComponentRef<typeof View>>(null); const focused = useIsFocused(); const { height } = useWindowDimensions(); const [on, setOn] = useState(false);
  const seen = useRef(new AdSeen()); const send = (e: AdEvent[], more?: AdMore) => { const s = seen.current; if (ad) e.forEach(x => event(ad, x, more, r => { if (r === GLANCE) s.notShown(); })); }; const open = useRef(focused); open.current = focused; const finger = useRef<number | null>(null);
  const now = useRef(send); now.current = send;
  useEffect(() => { seen.current = seenOf(ad); setOn(false); }, [ad]);
  useEffect(() => {
    if (!ad || !focused || page === false) { seen.current.look(false, Date.now()); setOn(false); return; }
    let alive = true;
    const take = (v: boolean) => { if (!alive) return; const up = v && AppState.currentState === 'active'; setOn(up); const n = Date.now(), hold = handyOn('ads-paid-by-attention') ? handyNum('ads-paid-by-attention', 1) * 1000 : 0; now.current(seen.current.look(up, n, hold), hold ? { seenMs: seen.current.age(n) } : undefined); };
    const look = () => { if (page) return take(true); const b = box.current; if (!b) return take(false); b.measureInWindow((_x, y, _w, h) => take(onScreen(y, h, height))); };
    look(); const t = setInterval(look, 500); return () => { alive = false; clearInterval(t); };
  }, [ad, focused, page, height]);
  // A tap right after the ad came up is told a little later, together with how soon the person was back; every other tap at once, as before.
  const click = () => {
    const n = Date.now(), e = seen.current.clicked(), age = seen.current.age(n); if (!ad || !e.includes('click') || age >= YOUNG_MS || !handyOn('ads-slip-of-the-finger')) return now.current(e);
    const s = seen.current, both = e.length > 1, held = both && handyOn('ads-paid-by-attention'); if (both && !held) event(ad, 'impression'); const who = scope(), edge = atEdge(finger.current, Dimensions.get('window').width);
    backSoon({ here: () => AppState.currentState === 'active' && open.current, onChange: f => { const s = AppState.addEventListener('change', f); return () => s.remove(); } }, ms => { if (!same(who)) return; const more: AdMore = { seenMs: age, edge, ...(ms === null ? {} : { stayMs: ms }) };
      if (held) event(ad, 'impression', { ...more, tap: true }, r => { if (r === SLIP) s.notShown(); }); event(ad, 'click', more, r => { if (r === SLIP) s.notMeant(); }); });
  };
  return { box, on, end: () => now.current(seen.current.end()), leave: () => now.current(seen.current.leave()), click, touch: (e: any) => { finger.current = e?.nativeEvent?.pageX ?? null; } };
}

function AdMenu({ ad, place, onHide, dark, part = 'both', state, pal }: { ad: Ad; place: Place; onHide: () => void; dark?: boolean; pal?: { ink: string; inkSoft: string; line: string; bg: string }; part?: 'both' | 'trigger' | 'panel'; state?: [('menu' | 'why' | null), (v: any) => void] }) {
  const own = useState<'menu' | 'why' | null>(null); const [open, setOpen] = state ?? own; const [why, setWhy] = useState<string | null>(null); const [reported, setReported] = useState<ReportState>('idle'); const [no, setNo] = useState<string | null>(null);
  const K = pal ?? C;   // Hush rows pass the Hush palette
  const fg = dark ? '#fff' : K.ink; const soft = dark ? 'rgba(255,255,255,.8)' : K.inkSoft;
  const showWhy = () => { setOpen('why'); const facts = aboutLine(ad), say = (s: string) => setWhy([s, facts].filter(Boolean).join(' ')); call<any>('GET', '/me/ad-preferences').then(p => say(ad.why?.length ? `${ad.why.map(w => w.replace(/\.?$/, '.')).join(' ')} Paid for by ${ad.sponsor || 'an advertiser'}. ${p.explain}` : `${p.personalized ? 'Matched to the interests you picked.' : 'Not personalised — shown because of where it appears.'} It's a ${place === 'feed' ? 'feed' : place} placement paid for by ${ad.sponsor || 'an advertiser'}. ${p.explain}`)).catch(() => say(`Paid for by ${ad.sponsor || 'an advertiser'}. Sponsored posts never use your messages or anything private.`)); };
  const hide = async () => { const h = await loadHidden(); h.add(ad.campaignId ?? ad.id ?? ''); AsyncStorage.setItem(HIDDEN_KEY, JSON.stringify([...h].slice(-500))).catch(() => {}); if (ad.campaignId) call('POST', `/ads/${ad.campaignId}/hide`).catch(() => {}); onHide(); };
  const [pick, setPick] = useState(false);   // owner 15 Dec: pick one of nine reasons; staff see it in the moderation desk
  const report = (code: string, words: string) => { setNo(null); setPick(false); sendReport(call, `ad:${ad.campaignId ?? ad.id}`, `Ad report: ${words}`, setReported, setNo, code); };
  const close = () => { if (ad.campaignId && (ad as any).token) call('POST', `/ads/campaigns/${ad.campaignId}/event`, { type: 'close', token: (ad as any).token }).catch(() => {}); setOpen(null); onHide(); };   // not a click, not "not interested"
  const reasons = (ink: string) => pick && reported === 'idle' ? AD_REPORT_REASONS.map(([k, w]) => <Pressable key={k} onPress={() => report(k, w)} style={[st.row, { paddingLeft: vsp(40) }]} accessibilityRole="button"><Text style={[st.rowT, { color: ink }]}>{$t(`app.components.Sponsored.report_${k}`, w)}</Text></Pressable>) : null;
  const trigger = <Pressable onPress={() => setOpen((o: any) => (o ? null : 'menu'))} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.components.Sponsored.ad_options", "Ad options")}><Icon name="more" size={20} color={soft} /></Pressable>;
  if (part === 'trigger') return trigger;
  if (part === 'panel') return open ? (
    <View style={{ borderTopWidth: 1, borderBottomWidth: 1, borderColor: K.line, backgroundColor: K.bg }}>
      {open === 'why' ? <View style={{ paddingHorizontal: vsp(12) }}><MomentArt motionKey="both.moment_adsloc_35" size={28} /></View> : null}
      {open === 'why' ? <Text style={[T.small, { color: K.ink, padding: vsp(12) }]}>{why ?? 'Loading…'}</Text> : (<>
        <Pressable onPress={showWhy} style={st.row} accessibilityRole="button"><Icon name="bulb" size={16} color={K.ink} /><Text style={[st.rowT, { color: K.ink }]}>{$t("app.components.Sponsored.why_this_ad", "Why this ad")}</Text></Pressable>
        <Pressable onPress={hide} style={st.row} accessibilityRole="button"><Icon name="close" size={16} color={K.ink} /><Text style={[st.rowT, { color: K.ink }]}>{$t("app.components.Sponsored.hide_this_ad", "Hide this ad")}</Text></Pressable>
        <Pressable onPress={close} style={st.row} accessibilityRole="button"><Icon name="close" size={16} color={K.ink} /><Text style={[st.rowT, { color: K.ink }]}>{$t("app.components.Sponsored.close_ad", "Close for now")}</Text></Pressable>
        <Pressable onPress={() => setPick(x => !x)} disabled={reported !== 'idle'} style={st.row} accessibilityRole="button"><Icon name="flag" size={16} color={K.ink} /><Text style={[st.rowT, { color: K.ink }]}>{reportWords(reported, 'Report ad', 'Reported — thanks')}</Text>{reported === 'sent' ? <MomentArt motionKey="both.moment_adsloc_37" size={28} /> : null}</Pressable>{reasons(K.ink)}
        {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, padding: vsp(12) }]}>{no}</Text> : null}
      </>)}
    </View>) : null;
  return (
    <View>
      <Pressable onPress={() => setOpen((o: any) => (o ? null : 'menu'))} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.components.Sponsored.ad_options", "Ad options")}><Icon name="more" size={20} color={soft} /></Pressable>
      {open ? (
        <View style={[st.menu, dark && { backgroundColor: 'rgba(14,24,56,.92)', borderColor: 'transparent' }]}>
          {open === 'why' ? <View style={{ paddingHorizontal: vsp(12) }}><MomentArt motionKey="both.moment_adsloc_35" size={28} /></View> : null}
          {open === 'why' ? <Text style={[T.small, { color: fg, padding: vsp(12) }]}>{why ?? 'Loading…'}</Text> : (<>
            <Pressable onPress={showWhy} style={st.row} accessibilityRole="button"><Icon name="bulb" size={16} color={fg} /><Text style={[st.rowT, { color: fg }]}>{$t("app.components.Sponsored.why_this_ad", "Why this ad")}</Text></Pressable>
            <Pressable onPress={hide} style={st.row} accessibilityRole="button"><Icon name="close" size={16} color={fg} /><Text style={[st.rowT, { color: fg }]}>{$t("app.components.Sponsored.hide_this_ad", "Hide this ad")}</Text></Pressable>
            <Pressable onPress={close} style={st.row} accessibilityRole="button"><Icon name="close" size={16} color={fg} /><Text style={[st.rowT, { color: fg }]}>{$t("app.components.Sponsored.close_ad", "Close for now")}</Text></Pressable>
        <Pressable onPress={() => setPick(x => !x)} disabled={reported !== 'idle'} style={st.row} accessibilityRole="button"><Icon name="flag" size={16} color={fg} /><Text style={[st.rowT, { color: fg }]}>{reportWords(reported, 'Report ad', 'Reported — thanks')}</Text>{reported === 'sent' ? <MomentArt motionKey="both.moment_adsloc_37" size={28} /> : null}</Pressable>{reasons(fg)}
        {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, padding: vsp(12) }]}>{no}</Text> : null}
          </>)}
        </View>) : null}
    </View>
  );
}

/** Feed / Explore / Control Room card. Renders nothing without an ad (or in Hush). */
export function SponsoredCard({ place, near, words }: { place: 'feed' | 'explore' | 'search' | 'settings'; near?: string; /** search: the typed words, for search-word ads only */ words?: string }) {
  const quiet = useFocus().hides('sponsored');   // only when staff list ads among the panels Focus Viewing hides
  const cards = useConfig(s => (s.cfg.features as any).adCards === true);
  const wordsOn = useSwitch('adsTagline');   // ads 26 Dec G3: tagline, offer, brand and hashtags on the ad (OFF)
  const moLabel = useMotion('glow.sponsored_label'); const moCta = useMotion('glow.ad_card_cta');   // R124: both default OFF in the catalogue
  const ad0 = useAd(place, near, words); const [gone, setGone] = useState(false); const ad = gone || quiet ? null : ad0; const ev = useAdEvents(ad); const go = useAdButton(ad, ev.click); const menu = useState<'menu' | 'why' | null>(null);
  const fold = useLeave('both.moment_adsloc_36'); const away = () => { fold.leave('ad', () => setGone(true)); };
  if (!ad) return null;
  const cr = (ad as any).creative as { format?: string; style?: string | null; media?: { url: string; kind: string; durationSec?: number }[] } | null;   // server 39a84bc1 formats
  const many = cards ? adCards(ad as any) : null;
  const snd = cr?.media?.find(m => m.kind === 'audio');
  const clip = abs(adClip(ad)); const img = abs(adPic(ad)); const textAd = cr?.format === 'text'; const ts = TEXT_LOOK[cr?.style ?? 'classic'] ?? TEXT_LOOK.classic;
  return (
    <View ref={ev.box} collapsable={false} onTouchStart={ev.touch}><Leaving going={fold.going.has('ad')}><Ev motionKey="both.moment_adsloc_31" kind="rise"><Card style={{ marginBottom: 16, padding: 0 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, padding: vsp(12) }}>
        <View style={st.logo}><Icon name="shop" size={16} color={C.violet} /></View>
        <View style={{ flex: 1 }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}><Text style={{ fontWeight: '700', color: C.ink, flexShrink: 1 }} numberOfLines={1}>{ad.sponsor || 'Sponsored'}</Text><Seals of={ad} /></View><Fx on={moLabel} kind="shimmer"><Tag label={(ad.label || 'Sponsored').toUpperCase()} color={C.inkSoft} bg={C.track} /></Fx></View>
        <AdMenu ad={ad} place={place} onHide={away} part="trigger" state={menu} />
      </View>
      <AdMenu ad={ad} place={place} onHide={away} part="panel" state={menu} />
      {many ? <AdCards cards={many} on={ev.on} file={u => abs(u)} click={ev.click} onEnd={ev.end} /> : clip ? <VideoClip uri={clip} edit={captionEdit(ad)} h={300} localSound active={ev.on} onEnd={ev.end} /> : img ? <Ev motionKey="both.moment_adsloc_33" kind="rise"><AdEffect fx={(ad as { effects?: React.ComponentProps<typeof AdEffect>['fx'] }).effects}><Image source={{ uri: img }} style={{ width: '100%', height: 220 }} resizeMode="cover" accessibilityLabel={altOf(ad) ?? ad.title ?? 'Sponsored image'} /></AdEffect></Ev> : null}
      {!many && !clip && img ? <AdGame game={(ad as { game?: string }).game} by={ad.sponsor || $t('app.components.Sponsored.sponsor', 'Sponsored')} name={ad.title} picture={img} /> : null}
      {snd ? <View style={{ paddingHorizontal: vsp(12) }}><AudioPlayer url={abs(snd.url)!} title={ad.title || 'Sponsored audio'} sub={ad.sponsor} durationSec={snd.durationSec} /></View> : null}{/* plays only on tap: AudioPlayer never autoplays */}
      <View style={[{ padding: vsp(12) }, textAd && { margin: 12, borderRadius: 14, backgroundColor: ts.bg, borderLeftWidth: ts.bar ? 6 : 0, borderLeftColor: ts.bar }]}>
        {ad.title ? <Text style={[T.h3, textAd && { color: ts.fg, fontSize: vfs(20) }]}>{ad.title}</Text> : null}
        {ad.body ? <Text style={[T.small, { marginTop: 4 }, textAd && { color: ts.fg, fontSize: vfs(15) }]}>{ad.body}</Text> : null}
        {wordsOn ? <AdWordsLine w={wordsOf(ad)} /> : null}
        {cards ? <AdEventLine e={(cr as any)?.event} /> : null}
        {cards && (cr as any)?.event && (cr as any).id ? <AdEventJoin id={(cr as any).id} /> : null}
        {go?.form ? <AdLeadForm {...go.form} sponsor={ad.sponsor} /> : go ? <Fx on={moCta} kind="pop" trigger={ad.campaignId ?? ad.id}><Btn small kind="ink" title={go.title} icon={go.link ? 'link' : undefined} disabled={go.busy} style={{ marginTop: 10 }} onPress={go.press} /></Fx> : null}
        {go && !go.form && adButtonArt(go.title) ? <MomentArt motionKey={adButtonArt(go.title)!} trigger={ad.campaignId ?? ad.id} size={28} /> : null}
        {go?.busy ? <MomentArt motionKey="both.moment_adsloc_34" size={28} /> : null}
        {go?.under ? <Text selectable accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }, textAd && { color: ts.fg }]}>{go.under}</Text> : null}
        {go?.link && ad.link?.host ? <Text style={[T.small, { marginTop: 4 }, textAd && { color: ts.fg }]}>{opensLine(ad.link)}</Text> : null}
      </View>
    </Card></Ev></Leaving></View>
  );
}

/** Full-screen sponsored page between Flicks or Blinks. `ad` comes from useAd(place) in the parent so it can decide where to insert it. */
export function SponsoredPage({ ad, place, height, onHide, onDone, active = true }: { ad: Ad; place: 'flicks' | 'blinks'; height: number; onHide: () => void; /** after the last page of a story with several */ onDone?: () => void; /** the page in view: lists build the next one early */ active?: boolean }) {
  const wordsOn = useSwitch('adsTagline');
  const ev = useAdEvents(ad, active); const go = useAdButton(ad, ev.click); const many = useSwitch('adStoryPages'), pages = useMemo(() => (place === 'blinks' ? adPages(ad as any, many) : null), [ad, many, place]); const clip = pages ? null : abs(adClip(ad)); const img = pages ? null : abs(adPic(ad)); const [foot, setFoot] = useState(0);
  const leave = useRef(() => {}); leave.current = () => { if (clip) ev.leave(); };
  useEffect(() => { if (active) return; const t = setTimeout(() => leave.current(), 1000); return () => clearTimeout(t); }, [active]);   // a half swipe that comes back isn't a skip
  useEffect(() => () => leave.current(), []);
  return (
    <View style={{ height, backgroundColor: '#0B1022', justifyContent: 'flex-end' }}>
      {pages ? <StoryPages pages={pages} height={height} on={ev.on} hold={!!go?.busy || !!go?.form} onDone={() => { ev.end(); onDone?.(); }} /> : clip ? <View style={StyleSheet.absoluteFill}><VideoClip uri={clip} edit={captionEdit(ad, foot + 12)} h={height} sound active={ev.on} onEnd={ev.end} ctlTop={110} /></View> : img ? <Image source={{ uri: img }} style={StyleSheet.absoluteFill} resizeMode="cover" accessibilityLabel={altOf(ad)} /> : null}
      {pages ? null : <View pointerEvents="none" style={st.scrim} />}
      <View style={{ position: 'absolute', top: topEdge(56), left: 16, right: 16, flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <View style={[st.logo, { backgroundColor: 'rgba(255,255,255,.15)' }]}><Icon name="shop" size={16} color="#fff" /></View>
        <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={1}>{ad.sponsor || 'Sponsored'}</Text><Text style={{ color: 'rgba(255,255,255,.8)', fontWeight: '700', fontSize: vfs(11), letterSpacing: 1 }}>{(ad.label || 'Sponsored').toUpperCase()}</Text></View>
        <AdMenu ad={ad} place={place} onHide={onHide} dark />
      </View>
      <View onLayout={e => setFoot(Math.round(e.nativeEvent.layout.height))} style={{ padding: vsp(20), paddingBottom: vsp(120), gap: 6, backgroundColor: 'rgba(0,0,0,.35)' }}>
        {ad.title ? <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(22) }}>{ad.title}</Text> : null}
        {ad.body ? <Text style={{ color: 'rgba(255,255,255,.9)' }}>{ad.body}</Text> : null}
        {wordsOn ? <AdWordsLine w={wordsOf(ad)} light /> : null}
        {go ? <Btn small title={go.title} icon={go.link ? 'link' : undefined} disabled={go.busy} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={go.press} /> : null}
        {go?.under ? <Text selectable accessibilityLiveRegion="polite" style={{ color: 'rgba(255,255,255,.9)' }}>{go.under}</Text> : null}
        {go?.link && ad.link?.host ? <Text style={{ color: 'rgba(255,255,255,.8)', marginTop: 4 }}>{opensLine(ad.link)}</Text> : null}
      </View>
    </View>
  );
}

/** The pages of a story ad, one after the other, with a bar for each. Hold to wait, tap right to go on, tap left to go back. */
function StoryPages({ pages, height, on, hold, onDone }: { pages: AdPage[]; height: number; on: boolean; hold: boolean; onDone: () => void }) {
  const [i, setI] = useState(0), [held, setHeld] = useState(false), [shown, setShown] = useState(-1); const p = pages[i]; const done = useRef(onDone); done.current = onDone; const over = useRef(false);
  const go = (back: boolean) => { const n = pageAfter(i, pages.length, back); if (n !== null) setI(n); else if (!over.current) { over.current = true; done.current(); } };
  const next = useRef(go); next.current = go;
  const there = p.video || shown === i;      // a picture's time starts when it is on the screen, or after 4 seconds without it
  useEffect(() => { if (!on || held || hold) return; const t = setTimeout(() => next.current(false), there ? p.ms : p.ms + 4000); return () => clearTimeout(t); }, [i, on, held, hold, p.ms, there]);
  useEffect(() => { const n = pages[i + 1]; if (n && !n.video) void Image.prefetch(abs(n.url)!).catch(() => undefined); }, [i, pages]);
  const word = `${$t("app.components.Sponsored.page", "Page")} ${i + 1} / ${pages.length}`;
  return <View style={StyleSheet.absoluteFill}>
    {p.video ? <VideoClip key={i} uri={abs(p.url)!} h={height} sound ownSpeaker={false} active={on && !held && !hold} onEnd={() => next.current(false)} /> : <Image key={i} source={{ uri: abs(p.url)! }} style={StyleSheet.absoluteFill} resizeMode="cover" accessibilityIgnoresInvertColors onLoad={() => setShown(i)} />}
    <View pointerEvents="none" style={st.scrim} />
    <Pressable style={StyleSheet.absoluteFill} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} onLongPress={() => {}} delayLongPress={250} onPress={e => go(tapBack((e.nativeEvent as any).locationX))}
      accessibilityRole="button" accessibilityLabel={`${word}. ${$t("app.components.Sponsored.next_page", "Next page")}`} accessibilityActions={[{ name: 'previous', label: $t("app.components.Sponsored.previous_page", "Previous page") }]} onAccessibilityAction={() => go(true)} />
    <View pointerEvents="none" style={{ position: 'absolute', top: topEdge(44), left: 16, right: 16, flexDirection: 'row', gap: 4, zIndex: 2 }}>{pages.map((_, k) => <View key={k} style={{ flex: 1, height: 3, borderRadius: 2, backgroundColor: k <= i ? '#fff' : 'rgba(255,255,255,.4)' }} />)}</View>
    {p.video ? <KeptSpeaker style={{ position: 'absolute', right: 10, top: 106 }} /> : null}{/* over the touch area: under it a tap on the speaker went to the next page */}
    {p.title ? <Text pointerEvents="none" style={{ position: 'absolute', top: 132, left: 20, right: p.video ? 64 : 20, color: '#fff', fontWeight: '700', fontSize: vfs(18), textShadowColor: 'rgba(0,0,0,.8)', textShadowRadius: 6 }}>{p.title}</Text> : null}
  </View>;
}

/** Text-ad templates (server TEXT_STYLES; same names as the Ads Manager website). */
export const TEXT_LOOK: Record<string, { bg: string; fg: string; bar?: string }> = {
  classic: { bg: C.bg, fg: C.ink }, bold: { bg: '#111111', fg: '#ffffff' }, spotlight: { bg: '#6D28D9', fg: '#ffffff' }, minimal: { bg: 'transparent', fg: C.ink },
  announcement: { bg: C.bg, fg: C.ink, bar: '#2563EB' }, offer: { bg: '#FEF3C7', fg: '#422006' }, hiring: { bg: C.bg, fg: C.ink, get bar() { return noGreen('#059669'); } }, event: { bg: '#EEF2FF', fg: '#1E1B4B' },
};
const st = liveSheet(() => StyleSheet.create({
  scrim: { position: 'absolute', top: 0, left: 0, right: 0, height: 120, backgroundColor: 'rgba(0,0,0,.62)' },   // the label is readable on any picture
  logo: { width: 34, height: 34, borderRadius: 17, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' },
  menu: { position: 'absolute', right: 0, top: 26, width: 230, backgroundColor: C.surface, borderRadius: 14, borderWidth: 1, borderColor: C.line, zIndex: 20, elevation: 8, shadowColor: '#0E1838', shadowOpacity: 0.15, shadowRadius: 12 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: vsp(12), paddingVertical: vsp(11) }, rowT: { fontWeight: '700' },
}));

/** A Hush sponsored row (chat list, Moods, Channels): compact, in the Hush look, always labelled Sponsored with the
 *  advertiser's name, and with the same Why this ad · Hide · Report menu. Renders nothing unless the server sent an ad. */
/** Teens, or anyone whose age the app doesn't know yet, never see a Hush ad (client-side second layer). */
function useTeenOrUnknown() { const { useChat } = require('../chat/useChat'); return useChat((s: any) => !s.profile || !!s.profile.teen); }

export function HushSponsoredRow({ place }: { place: HushPlace }) {
  const ad0 = useAd(place); const [gone, setGone] = useState(false); const ad = gone ? null : ad0; const ev = useAdEvents(ad); const go = useAdButton(ad, ev.click); const menu = useState<'menu' | 'why' | null>(null);
  const teen = useTeenOrUnknown();
  if (!ad || teen) return null;   // second layer only: the server refuses Hush ads to teens / unknown age
  const img = abs(adPic(ad));
  return (
    <View ref={ev.box} collapsable={false} onTouchStart={ev.touch} style={hst.wrap} accessibilityLabel={`Sponsored by ${ad.sponsor || 'an advertiser'}`}><Ev motionKey="both.moment_adsloc_40" kind="rise">
      <View style={hst.row}>
        {img ? <Image source={{ uri: img }} style={hst.thumb} accessibilityIgnoresInvertColors accessibilityLabel={altOf(ad)} /> : <View style={[hst.thumb, hst.blank]}><Icon name="shop" size={18} color={CC.inkSoft} /></View>}
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={hst.label}>{(ad.label || 'Sponsored').toUpperCase()} · {ad.sponsor || 'Advertiser'}</Text>
          {ad.title ? <Text style={hst.title} numberOfLines={1}>{ad.title}</Text> : null}
          {ad.body ? <Text style={hst.body} numberOfLines={2}>{ad.body}</Text> : null}
          {go?.under ? <Text selectable accessibilityLiveRegion="polite" style={hst.body}>{go.under}</Text> : null}
        </View>
        {go ? <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={go.press} disabled={go.busy} accessibilityRole={go.link ? 'link' : 'button'} style={hst.cta}><Text style={hst.ctaT}>{go.link && !ad.cta ? 'Open' : go.title}</Text></Pressable> : null}
        <AdMenu ad={ad} place={place} onHide={() => setGone(true)} part="trigger" state={menu} pal={CC} />
      </View>
      <AdMenu ad={ad} place={place} onHide={() => setGone(true)} part="panel" state={menu} pal={CC} />
    </Ev></View>
  );
}
const hst = liveSheet(() => StyleSheet.create({
  wrap: { borderWidth: 1, borderColor: CC.line, borderRadius: 14, marginVertical: 6, overflow: 'hidden', backgroundColor: CC.surface },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(10) },
  thumb: { width: 44, height: 44, borderRadius: 10 }, blank: { backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center' },
  label: { fontSize: vfs(11), fontWeight: '700', letterSpacing: 0.4, color: CC.inkSoft }, title: { fontWeight: '700', color: CC.ink }, body: { fontSize: vfs(13), color: CC.inkSoft },
  cta: { paddingHorizontal: vsp(12), paddingVertical: vsp(8), borderRadius: 999, borderWidth: 1, borderColor: CC.line }, ctaT: { fontWeight: '700', color: CC.ink, fontSize: vfs(13) },
}));


/** vl9 21 Dec: a short ad before a long video ("video_pre"), only while the admin has that place open in the ad policy (OFF).
 * Video ads only; "Skip" after 5 s; the post's own video starts when the ad ends or is skipped. No ad: nothing is drawn. */
export const SKIP_AFTER_S = 5;
export function PreRollAd({ near, h, onDone, place = 'video_pre' }: { near?: string; h: number; onDone: () => void; /** video_post: after the video ends */ place?: 'video_pre' | 'video_post' }) {
  const ad = useAd(place, near); const clip = ad ? adMedia(ad, 'video') : undefined;
  const ev = useAdEvents(ad, !!clip); const go = useAdButton(ad, ev.click); const [left, setLeft] = useState(SKIP_AFTER_S);
  const done = useRef(onDone); done.current = onDone;
  useEffect(() => { if (ad !== null && !clip) done.current(); }, [ad, clip]);
  useEffect(() => { if (!clip) return; const t = setInterval(() => setLeft(n => (n > 0 ? n - 1 : 0)), 1000); return () => clearInterval(t); }, [clip]);
  if (!ad || !clip) return null;
  const finish = (skipped: boolean) => { if (skipped) ev.leave(); else ev.end(); done.current(); };
  return (
    <View style={[StyleSheet.absoluteFill, { backgroundColor: '#000', zIndex: 5 }]}>
      <VideoClip uri={abs(clip.url)!} edit={captionEdit(ad)} h={h} sound active onEnd={() => finish(false)} />
      <View style={{ position: 'absolute', left: 10, bottom: 12, flexDirection: 'row', gap: 8, alignItems: 'center' }}>
        <Text accessibilityRole="text" style={{ backgroundColor: '#FFD400', color: '#000', fontWeight: '800', fontSize: vfs(12), paddingHorizontal: 8, paddingVertical: 2, borderRadius: 6 }}>{$t("app.components.Sponsored.ad_tag", "Ad")}</Text>
        <Text style={{ color: '#fff', fontWeight: '700', maxWidth: 180 }}>{ad.sponsor || ad.label || 'Sponsored'}</Text>
        {go ? <Btn small title={go.title} disabled={go.busy} onPress={go.press} /> : null}
      </View>
      <Pressable disabled={left > 0} onPress={() => finish(true)} accessibilityRole="button" accessibilityLabel={left > 0 ? `Skip in ${left}` : 'Skip ad'} hitSlop={12}
        style={{ position: 'absolute', right: 10, bottom: 12, minHeight: 36, paddingHorizontal: 12, justifyContent: 'center', borderRadius: 8, backgroundColor: 'rgba(0,0,0,.7)', borderWidth: 1, borderColor: 'rgba(255,255,255,.4)' }}>
        <Text style={{ color: '#fff', fontWeight: '700' }}>{left > 0 ? $t("app.components.Sponsored.skip_in", "Skip in {n}").replace("{n}", String(left)) : $t("app.components.Sponsored.skip_ad", "Skip ad ›")}</Text>
      </Pressable>
    </View>
  );
}
