// Ads, owner's text of 26 Dec (ADS_GAPS_26DEC.md), app side, extending the one campaign form (screens/Business.tsx) and the ad
// pages: G1 free ads and gifts apart from paid ones, G3 tagline / offer / brand / hashtags (with the ready taglines), G6 a link
// checked by the server before sending, G10 one status word with its reason, G11 help about one ad, G12 what the picture shows,
// lines under a video and the same words in more languages. GET /ads/allowed (vibeloop4, ads_free.py) says which of these this
// account has; switches adsFree, adsGift, adsTagline, adsLinkKinds, adsAccess, adsHelpAsk, all OFF. While it answers 404 every part hides.
import React, { useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Image, View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, LoadError, Row, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { RajiAdIdeas } from '../components/RajiAdIdeas';
import { moduleCall, online } from '../lib/api';
import { useSwitch, t as $t } from '../lib/config';
import { date, num } from '../lib/locale';
import { aboutOf, asksFor, ASK_MAX, ASK_MIN, formatName, isFreeAd, kindOf, LANGUAGES, linkName, linkPreview, linkShape, mayRenew, placeName, readAllowed, readCaptions, readLinkCheck, readTags,
  rulesOf, SAY_TONE, sayOf, tagProblem, ways, WORD_MAX, type Allowed, type FreeOf, type LinkCheck, type Say, type Way, type Words, type WordsForm } from './adWords';

const K = 'app.ads.plain.';
const call = moduleCall('ads');   // X-Module: ads like every Ads Manager call

/** GET /ads/allowed once, and only when a part that needs it is switched on. got: null while waiting, false when the server has no
 *  such part (404), can't be reached or isn't asked, so the parts hide; `no` says why when it could not be read. */
export function useAdsAllowed(want = true): { got: Allowed | null | false; no: string | null; again: () => void } {
  const [got, setGot] = useState<Allowed | null | false>(null), [no, setNo] = useState<string | null>(null), [n, setN] = useState(0);
  useEffect(() => {
    let on = true; setNo(null); if (!want || !online()) { setGot(false); return; }
    call<any>('GET', '/ads/allowed').then(r => { if (on) setGot(readAllowed(r) ?? false); })
      .catch(e => { if (on) { setGot(false); setNo(e?.status === 404 || e?.status === 403 ? null : e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.")); } });
    return () => { on = false; };
  }, [want, n]);
  return { got, no, again: () => setN(x => x + 1) };
}

/** The switches and the server's answer together: what the ad screens show. All OFF: no call at all. */
export function useAdParts() {
  const sFree = useSwitch('adsFree'), sGift = useSwitch('adsGift'), sWords = useSwitch('adsTagline'), sLinks = useSwitch('adsLinkKinds'), sAccess = useSwitch('adsAccess'), sHelp = useSwitch('adsHelpAsk'), sDates = useSwitch('adsVersionDates');
  const { got, no, again } = useAdsAllowed(sFree || sGift || sWords || sLinks || sAccess || sHelp || sDates); const a = got || null;
  return { no, again, allowed: a, ways: a ? ways(a) : [], words: !!a && a.tagline, taglines: !!a && a.taglines === true, access: !!a && a.access === true,
    links: !!a && a.linkCheck === true, help: !!a && a.help === true, dates: !!a && a.versionDates === true, buttons: a?.moreButtons?.filter(b => typeof b === 'string') ?? [] };
}

/** At the top of an ad form: a free ad, a gift or the extra words may be open for this account, but that could not be read. Without this only the paid way stood there. */
export const PartsNo = ({ p }: { p: { no: string | null; again: () => void } }) => (p.no ? <LoadError msg={`${$t(K + 'form_no', 'Some choices of this form could not be loaded.')} ${p.no}`} onRetry={p.again} style={{ marginBottom: S.md }} /> : null);

const TONES: Record<string, [string, string]> = { ok: [C.violet, C.violetSoft], warn: [C.warn, C.warnSoft], bad: [C.danger, C.dangerSoft], muted: [C.inkSoft, C.track] };
const dayWord = (n: number) => (n === 1 ? $t(K + 'day_1', '1 day') : $t(K + 'days', '{n} days').replace('{n}', String(n)));
const viewsWord = (n: number | null | undefined) => (n ? $t(K + 'views_n', 'shown at most {n} times a day').replace('{n}', num(n, 3)) : $t(K + 'views_any', 'no limit on how often it is shown'));

// ---- G1: the ways to pay for an ad (gift, free, paid), and what a free one may do.
const wayName = (w: Way) => (w.kind === 'gift' ? $t(K + 'gift', 'Gift from LoopVib') : w.kind === 'free' ? $t(K + 'free', 'Free ad') : $t(K + 'paid', 'Paid ad'));
const wayLine = (w: Way) => (w.kind === 'paid' ? $t(K + 'paid_line', 'You choose the budget and the dates')
  : [`${dayWord(w.days ?? 1)}, ${viewsWord(w.viewsADay)}`, w.left == null ? '' : $t(K + 'left_n', '{n} left this month').replace('{n}', String(w.left)), w.note].filter(Boolean).join('. '));
export function WayChoice({ a, list, way, onWay }: { a: Allowed; list: Way[]; way: string; onWay: (id: string) => void }) {
  const r = way === 'paid' ? null : rulesOf(a, way.startsWith('gift:') ? way.slice(5) : '');
  return <View style={{ marginBottom: S.md }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'how', 'How is this ad paid for?')}</Text>
    {list.map(w => { const on = w.id === way; return <Card key={w.id} style={{ marginBottom: 8, borderColor: on ? C.violet : C.line, opacity: w.ok ? 1 : 0.6 }} onPress={w.ok ? () => onWay(w.id) : undefined}>
      <Row icon={on ? 'check' : w.kind === 'paid' ? 'chart' : 'gift'} title={wayName(w)} sub={wayLine(w)} />
      {!w.ok && w.why ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 4 }]}>{w.why}</Text> : null}
    </Card>; })}
    {!a.paid.ok && a.paid.why ? <Text style={[T.small, { marginBottom: 6 }]}>{a.paid.why}</Text> : null}
    {r ? <Text style={T.small}>{[
      r.places.length ? $t(K + 'free_places', 'Runs in: {p}').replace('{p}', r.places.map(placeName).join(', ')) : '',
      r.formats?.length ? $t(K + 'free_formats', 'Kinds of ad: {f}').replace('{f}', r.formats.map(formatName).join(', ')) : '',
      r.review ? $t(K + 'free_review', 'Our team checks it before it runs.') : '',
      $t(K + 'free_ends', 'No money is taken, and it ends by itself on its last day.'),
    ].filter(Boolean).join(' ')}</Text> : null}
  </View>;
}
/** "Free ad" or "Gift from LoopVib" beside a campaign: the server's label, else from its pricing. */
export function KindTag({ c }: { c: { pricing?: string | null; label?: string | null; free?: FreeOf | null } }) {
  if (!isFreeAd(c)) return null;
  const k = kindOf(c); return <Tag label={c.label || (k === 'gift' ? $t(K + 'gift', 'Gift from LoopVib') : $t(K + 'free', 'Free ad'))} color={C.violet} bg={C.violetSoft} />;
}
/** A free ad's own lines on its page: how long, how often, how many more runs. */
export function FreeAdCard({ c }: { c: { pricing?: string | null; label?: string | null; free?: FreeOf | null } }) {
  if (!isFreeAd(c)) return null; const f = c.free;
  const lines = [f?.days ? dayWord(f.days) : '', f ? viewsWord(f.viewsADay) : '', f?.renewalsLeft ? $t(K + 'renew_left', 'Can run {n} more times').replace('{n}', String(f.renewalsLeft)) : ''].filter(Boolean);
  return <Card style={{ marginBottom: S.md }}><Row icon="gift" title={c.label || (kindOf(c) === 'gift' ? $t(K + 'gift', 'Gift from LoopVib') : $t(K + 'free', 'Free ad'))}
    sub={[...lines, $t(K + 'no_money', 'No money is taken')].join('. ')} /></Card>;
}
/** "Run it once more" for a free ad that ended and has runs left (POST /business/campaigns/{id}/renew). */
export function RenewBtn({ c, onDone }: { c: { id: string; pricing?: string | null; status: string; endAt: number; free?: FreeOf | null }; onDone: () => void }) {
  const [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  if (!mayRenew(c)) return null;
  const go = async () => { if (busy) return; setBusy(true); setErr(null); try { await call('POST', `/business/campaigns/${encodeURIComponent(c.id)}/renew`); onDone(); } catch (e: any) { setErr(e?.message || $t(K + 'renew_no', 'It could not start again. Try again.')); } finally { setBusy(false); } };
  return <View style={{ marginBottom: S.md }}>
    <Btn title={busy ? $t(K + 'renewing', 'Starting…') : $t(K + 'renew', 'Run it once more')} icon="redo" kind="ghost" disabled={busy} onPress={go} />
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 4 }]}>{err}</Text> : null}
  </View>;
}

// ---- G10: the status word, the same on every list, with its reason.
/** A status the app knows only as a word (a boost, an older answer), in the same plain words. */
export const statusText = (s: string) => sayText(sayOf({ status: s }));
/** Each word once as a plain call, so the translators' list finds it (test adWords: the same words as in adWords.ts). A status we don't know yet keeps the server's word. */
const SAY_WORDS: Record<string, () => string> = { draft: () => $t(K + 'st_draft', 'Draft'), review: () => $t(K + 'st_review', 'Being checked'), changes: () => $t(K + 'st_changes', 'Needs changes'),
  rejected: () => $t(K + 'st_rejected', 'Not approved'), paused: () => $t(K + 'st_paused', 'On hold'), money: () => $t(K + 'st_money', 'On hold: not enough money'), suspended: () => $t(K + 'st_suspended', 'On hold by LoopVib'),
  approved: () => $t(K + 'st_approved', 'Approved'), scheduled: () => $t(K + 'st_scheduled', 'Scheduled'), running: () => $t(K + 'st_running', 'Running'), ended: () => $t(K + 'st_ended', 'Ended'),
  cancelled: () => $t(K + 'st_cancelled', 'Stopped'), archived: () => $t(K + 'st_archived', 'Archived') };
export const sayText = (w: Say) => SAY_WORDS[w.key]?.() ?? w.label;
export function SayTag({ c, upper }: { c: Parameters<typeof sayOf>[0]; upper?: boolean }) {
  const w = sayOf(c), [fg, bg] = TONES[SAY_TONE[w.key] ?? 'muted']; const word = sayText(w);
  return <Tag label={upper ? word.toUpperCase() : word} color={fg} bg={bg} />;
}
/** The reason under Needs changes, Not approved and On hold by LoopVib. */
export function ReasonLine({ c }: { c: Parameters<typeof sayOf>[0] }) {
  const w = sayOf(c); if (!w.reason) return null;
  return <Text style={[T.small, { color: w.key === 'changes' ? C.warn : C.danger, marginTop: 4 }]} numberOfLines={3}>{$t(K + 'why', 'Why: {r}').replace('{r}', w.reason)}</Text>;
}

// ---- G3: the extra words, all optional.
type SetWords = (f: (w: WordsForm) => WordsForm) => void;
function ReadyTaglines({ onPick }: { onPick: (line: string) => void }) {
  const [groups, setGroups] = useState<{ id: string; name: string; lines: string[] }[] | null>(null), [open, setOpen] = useState('');
  useEffect(() => { let on = true; call<any>('GET', '/ads/taglines').then(r => { if (on) setGroups(Array.isArray(r?.groups) ? r.groups.filter((g: any) => g && Array.isArray(g.lines)) : []); }).catch(() => { if (on) setGroups([]); }); return () => { on = false; }; }, []);
  if (!groups?.length) return null; const cur = groups.find(g => g.id === open);
  return <View style={{ marginBottom: S.sm }}>
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'ready', 'Ready taglines: pick one, then change it as you like')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{groups.map(g => <Chip key={g.id} label={g.name} active={g.id === open} onPress={() => setOpen(g.id === open ? '' : g.id)} />)}</View>
    {cur ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{cur.lines.slice(0, 20).map(l => <Chip key={l} label={l} onPress={() => onPick(l.slice(0, WORD_MAX.tagline))} />)}</View> : null}
  </View>;
}
export function AdWordsFields({ w, set, taglines, about }: { w: WordsForm; set: SetWords; taglines: boolean; /** what the ad already says */ about?: string }) {
  const tagNo = tagProblem(readTags(w.hashtags)); const ideas = useSwitch('adsTaglineIdeas');      // the ideas under the tagline have the ready lines too: never two lists of them
  return <View style={{ marginTop: S.md }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'words', 'More words (optional)')}</Text>
    {taglines && !ideas ? <ReadyTaglines onPick={l => set(x => ({ ...x, tagline: l }))} /> : null}
    <Field label={$t(K + 'tagline', 'Tagline')} placeholder={$t(K + 'tagline_eg', 'For example: Fresh from our farm every morning')} value={w.tagline} onChangeText={v => set(x => ({ ...x, tagline: v }))} maxLength={WORD_MAX.tagline} />
    <RajiAdIdeas about={about} onPick={l => set(x => ({ ...x, tagline: l.slice(0, WORD_MAX.tagline) }))} />
    <Field label={$t(K + 'offer', 'Offer')} placeholder={$t(K + 'offer_eg', 'For example: 20% off till Sunday')} value={w.offer} onChangeText={v => set(x => ({ ...x, offer: v }))} maxLength={WORD_MAX.offer} />
    <Field label={$t(K + 'brand', 'Brand name')} value={w.brand} onChangeText={v => set(x => ({ ...x, brand: v }))} maxLength={WORD_MAX.brand} />
    <Field label={$t(K + 'tags', 'Hashtags (up to 5)')} placeholder="#diwali #chennai" value={w.hashtags} autoCapitalize="none" maxLength={200} onChangeText={v => set(x => ({ ...x, hashtags: v }))} />
    {tagNo ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: -4, marginBottom: 8 }]}>{tagNo}</Text> : null}
    <Field label={$t(K + 'terms', 'Conditions of the offer')} placeholder={$t(K + 'terms_eg', 'For example: Till 31 December, one for each person')} value={w.terms} onChangeText={v => set(x => ({ ...x, terms: v }))} maxLength={WORD_MAX.terms} multiline />
  </View>;
}
/** The conditions, two lines at first; a tap opens the rest. */
function Terms({ text, ink }: { text: string; ink: string }) {
  const [all, setAll] = useState(false), long = text.length > 80;
  return <Text onPress={long ? () => setAll(!all) : undefined} accessibilityRole={long ? 'button' : undefined} accessibilityState={long ? { expanded: all } : undefined} numberOfLines={all ? undefined : 2} style={[T.small, { color: ink, paddingVertical: 4 }]}>{$t(K + 'terms_x', 'Conditions: {t}').replace('{t}', text)}</Text>;
}
const KIND_WORDS: Record<string, () => string> = { retail: () => $t(K + 'k_retail', 'Shop'), food: () => $t(K + 'k_food', 'Food'), education: () => $t(K + 'k_education', 'Education'), entertainment: () => $t(K + 'k_fun', 'Entertainment'),
  tech: () => $t(K + 'k_tech', 'Technology'), services: () => $t(K + 'k_services', 'Services'), travel: () => $t(K + 'k_travel', 'Travel'), beauty: () => $t(K + 'k_beauty', 'Beauty'), fitness: () => $t(K + 'k_fitness', 'Fitness'), local: () => $t(K + 'k_local', 'Local business') };
/** For "Why this ad": the kind of business and the last day, as the ad itself tells them. Empty when the server sends none. */
export function aboutLine(ad: unknown): string {
  const a = aboutOf(ad), k = a ? KIND_WORDS[a.category]?.() : ''; if (!a) return '';
  return [k ? $t(K + 'about_kind', 'Kind of business: {k}.').replace('{k}', k) : '', a.until ? $t(K + 'about_until', 'It runs until {d}.').replace('{d}', date(a.until, { day: 'numeric', month: 'long', year: 'numeric' })) : ''].filter(Boolean).join(' ');
}
/** The words as people see them on the ad. `light`: white text over a picture. */
export function AdWordsLine({ w, light }: { w: Words; light?: boolean }) {
  if (!w.tagline && !w.offer && !w.brand && !w.hashtags?.length && !w.terms) return null;
  const ink = light ? '#fff' : C.ink, soft = light ? 'rgba(255,255,255,.88)' : C.inkSoft;
  return <View style={{ gap: 3, marginTop: 6 }}>
    {w.brand ? <Text style={[T.small, { color: soft, fontWeight: '700' }]}>{w.brand}</Text> : null}
    {w.tagline ? <Text style={[T.body, { color: ink, fontStyle: 'italic' }]}>{w.tagline}</Text> : null}
    {w.offer ? <View style={{ alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, backgroundColor: light ? 'rgba(255,255,255,.2)' : C.violetSoft }}>
      <Text style={[T.small, { color: light ? '#fff' : C.violet, fontWeight: '700' }]}>{w.offer}</Text></View> : null}
    {w.hashtags?.length ? <Text style={[T.small, { color: light ? '#fff' : C.violet }]}>{w.hashtags.map(t => '#' + t).join(' ')}</Text> : null}
    {w.terms ? <Terms text={w.terms} ink={soft} /> : null}
  </View>;
}
/** The more buttons the admin opened (Visit website, View profile, Follow us...): a tap puts one in the button field. */
export function ButtonPicks({ list, now, onPick }: { list: string[]; now: string; onPick: (b: string) => void }) {
  if (!list.length) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: -4, marginBottom: S.sm }}>{list.map(b => <Chip key={b} label={b} active={b === now} onPress={() => onPick(b)} />)}</View>;
}

// ---- G12: words for everybody.
export function AccessFields({ w, set, video, media = true }: { w: WordsForm; set: SetWords; video: boolean; media?: boolean }) {
  const capNo = video ? readCaptions(w.captions).problem : null, have = new Set(w.langs.map(l => l.code));
  const setLang = (code: string, k: 'title' | 'body' | 'tagline' | 'offer', v: string) => set(x => ({ ...x, langs: x.langs.map(l => (l.code === code ? { ...l, [k]: v } : l)) }));
  return <View style={{ marginTop: S.md }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'everybody', 'For everybody (optional)')}</Text>
    {media ? <Field label={video ? $t(K + 'alt_video', 'What the video shows, for people who can’t see it') : $t(K + 'alt', 'What the picture shows, for people who can’t see it')}
      value={w.alt} onChangeText={v => set(x => ({ ...x, alt: v }))} maxLength={WORD_MAX.alt} multiline /> : null}
    {video ? <>
      <Field label={$t(K + 'captions', 'Lines under the video')} placeholder={'0:00-0:03 Fresh tea all day\n0:03-0:06 Open till 10 pm'} value={w.captions} onChangeText={v => set(x => ({ ...x, captions: v }))} multiline maxLength={4000} />
      <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: -4, marginBottom: 8 }, capNo ? { color: C.danger } : null]}>{capNo ?? $t(K + 'captions_how', 'One line each: the time and the words, at most 60 seconds.')}</Text>
    </> : null}
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'langs', 'The same ad in more languages')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{LANGUAGES.filter(([c]) => !have.has(c)).map(([c, n]) =>
      <Chip key={c} label={n} icon="plus" onPress={() => set(x => ({ ...x, langs: [...x.langs, { code: c, title: '', body: '', tagline: '', offer: '' }] }))} />)}</View>
    {w.langs.map(l => <Card key={l.code} style={{ marginBottom: 8 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 6 }}>
        <Text style={[T.h3, { flex: 1 }]}>{LANGUAGES.find(([c]) => c === l.code)?.[1] ?? l.code}</Text>
        <Btn small kind="ghost" icon="trash" title={$t(K + 'lang_remove', 'Remove')} onPress={() => set(x => ({ ...x, langs: x.langs.filter(y => y.code !== l.code) }))} />
      </View>
      <Field label={$t(K + 'l_title', 'Title')} value={l.title} onChangeText={v => setLang(l.code, 'title', v)} maxLength={WORD_MAX.title} />
      <Field label={$t(K + 'l_body', 'Words')} value={l.body} onChangeText={v => setLang(l.code, 'body', v)} maxLength={WORD_MAX.body} multiline />
      <Field label={$t(K + 'tagline', 'Tagline')} value={l.tagline} onChangeText={v => setLang(l.code, 'tagline', v)} maxLength={WORD_MAX.tagline} />
      <Field label={$t(K + 'offer', 'Offer')} value={l.offer} onChangeText={v => setLang(l.code, 'offer', v)} maxLength={WORD_MAX.offer} />
    </Card>)}
  </View>;
}

// ---- G6: the link, checked by the server before sending (POST /business/ads/link-check).
export function LinkKinds({ a }: { a: Allowed }) {
  if (!a.links.length) return null;
  return <Text style={[T.small, { marginTop: -4, marginBottom: 8 }]}>{$t(K + 'link_kinds', 'Links that can be used: {k}').replace('{k}', a.links.map(k => linkName(k, a.linkNames)).join(', '))}</Text>;
}
/** The person's own pages (GET /business/ads/my-pages): one tap puts it in the link field. */
export function MyPages({ onPick }: { onPick: (url: string) => void }) {
  const [pages, setPages] = useState<{ name: string; url: string }[]>([]);
  useEffect(() => { let on = true; call<any>('GET', '/business/ads/my-pages').then(r => { if (on) setPages(Array.isArray(r?.pages) ? r.pages.filter((p: any) => p && typeof p.url === 'string') : []); }).catch(() => {}); return () => { on = false; }; }, []);
  if (!pages.length) return null;
  return <View style={{ marginBottom: S.sm }}>
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'my_pages', 'Or lead people to one of your pages in LoopVib')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{pages.slice(0, 13).map(p => <Chip key={p.url} label={p.name} icon="link" onPress={() => onPick(p.url)} />)}</View>
  </View>;
}
/** What the link opens, before sending. `onState` tells the form whether the link may go (problem) and whether a check is running. */
export function LinkCheckCard({ url, a, onState }: { url: string; a: Allowed; onState: (problem: string | null, busy: boolean) => void }) {
  const u = url.trim(), local = linkShape(u), p = linkPreview(u), ask = !!u && !local && a.linkCheck === true;
  const [got, setGot] = useState<{ url: string; c: LinkCheck | null } | null>(null);
  useEffect(() => {
    if (!ask) return; let on = true;
    const t = setTimeout(() => { call<any>('POST', '/business/ads/link-check', { url: u }).then(r => { if (on) setGot({ url: u, c: readLinkCheck(r) }); }).catch(() => { if (on) setGot({ url: u, c: null }); }); }, 600);
    return () => { on = false; clearTimeout(t); };
  }, [u, ask]);
  const c = got && got.url === u ? got.c : null, busy = ask && got?.url !== u;
  const problem = local ?? (c && !c.ok ? c.why || $t(K + 'link_no', 'This link can’t be used on an ad.') : null);
  useEffect(() => { onState(problem, busy); }, [problem, busy]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!u) return null;
  const where = c?.name && c.host ? $t(K + 'link_opens', 'Opens {name}: {h}').replace('{name}', c.name).replace('{h}', c.host)
    : p?.inside ? $t(K + 'link_inside', 'Opens a page inside LoopVib.') : p ? $t(K + 'link_outside', 'Opens {h} outside LoopVib.').replace('{h}', p.host) : '';
  return <Card style={{ marginBottom: S.md }}>
    {c?.image ? <Image source={{ uri: c.image }} style={{ width: '100%', height: 120, borderRadius: 8, marginBottom: 6 }} resizeMode="cover" accessibilityIgnoresInvertColors accessibilityLabel={c.title || where} /> : null}
    {c?.title ? <Text style={T.h3} numberOfLines={2}>{c.title}</Text> : p ? <Row icon="link" title={p.host} sub={p.path} /> : null}
    {c?.description ? <Text style={[T.small, { marginTop: 2 }]} numberOfLines={3}>{c.description}</Text> : null}
    <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 4 }, problem ? { color: C.danger } : null]}>{problem ?? (busy ? $t(K + 'link_checking', 'Checking the link…') : where)}</Text>
  </Card>;
}

// ---- G11: help about one ad. The answer is a help ticket with the ad attached; its number is shown.
const ASK_WORDS: Record<string, () => string> = { numbers: () => $t(K + 'ask_numbers', 'The numbers look wrong'), money: () => $t(K + 'ask_money', 'A money problem'),
  again: () => $t(K + 'ask_again', 'Please look at my ad again'), refund: () => $t(K + 'ask_refund', 'I want my money back') };
export function AdAsk({ c, open }: { c: { id: string; pricing?: string | null }; /** this account may ask (useAdParts().help) */ open: boolean }) {
  const [what, setWhat] = useState(''), [text, setText] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null), [done, setDone] = useState<string | null>(null);
  if (!open || !c?.id) return null;
  const send = async () => {
    if (busy || text.trim().length < ASK_MIN) return; setBusy(true); setErr(null);
    try { const r = await call<any>('POST', `/business/campaigns/${encodeURIComponent(c.id)}/ask`, { what, text: text.trim() }); setDone(String(r?.ticket ?? r?.code ?? r?.id ?? '')); setText(''); setWhat(''); }
    catch (e: any) { setErr(e?.message || $t(K + 'ask_no', 'It could not be sent. Try again.')); } finally { setBusy(false); }
  };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t(K + 'help', 'Help about this ad')}</Text>
    <Text style={[T.small, { marginTop: 2, marginBottom: 8 }]}>{$t(K + 'help_sub', 'Opens a help ticket with this ad attached.')}</Text>
    {done !== null ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: linkInk(), marginBottom: 8 }]}>{done ? $t(K + 'asked', 'Sent. Your help ticket is {t}.').replace('{t}', done) : $t(K + 'asked_plain', 'Sent to our help team.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{asksFor(isFreeAd(c)).map(([k, label]) => <Chip key={k} label={ASK_WORDS[k]?.() ?? label} active={what === k} onPress={() => { setWhat(k); setDone(null); setErr(null); }} />)}</View>
    {what ? <>
      <Field label={$t(K + 'ask_text', 'What happened? (at least 10 letters)')} value={text} onChangeText={setText} maxLength={ASK_MAX} multiline />
      <Btn title={busy ? $t(K + 'asking', 'Sending…') : $t(K + 'ask_send', 'Send to help')} icon="send" disabled={busy || text.trim().length < ASK_MIN} onPress={send} />
    </> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 6 }]}>{err}</Text> : null}
  </Card>;
}
