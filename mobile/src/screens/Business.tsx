import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { useEditGuard } from '../lib/unsaved';
import { useScreenKey } from '../lib/usePulled';
import { WordResults } from './CommentLinks';
import { useSwitch, t as $t, useConfig } from '../lib/config';
import { reachWord } from '../lib/finalLabel';   // finalLabels (OFF)
import type { Check } from '../lib/businessPlans';
import { AdsPlanLine, NeedsAdsPlan } from './AdsPlan';
import { CampaignMore, SavedPeople } from '../ads/campaignMore';
import { usePayShown } from '../lib/payShown';
import { VerifyCard } from '../components/VerifyCard';
import { OutreachLeads } from '../ads/outreachLeads';
import { FormGroups, LeadChatBtn } from '../ads/leadChat';
import { AdsExtras, BusinessMarketing, CampaignMarketing, CampaignNext, LeadPlusPart } from '../ads/nextPhase';
import { BizKit } from './BizKit';
import { BizGrowth } from './BizGrowth';
import { AskRajiHere } from '../components/AskRajiHere';
import { useStyles } from '../theme/useStyles';
import { PhoneField, storedPhone } from '../components/PhoneField';
import { CollapsibleSection } from '../components/Collapsible';
import { Fx, useMotion } from '../lib/motion';
// #73 LoopVib Ads Manager (works in the app and the web build). Business sign-up, verification status, ad wallet,
// campaign wizard (objective → audience → placements → budget & schedule → creative → review), campaign reports with
// pause/resume/cancel, billing (GST details, spend limit, auto-recharge), invoices and leads. Ads only ever run in Glow.
// Amounts from the API are paise; the UI shows rupees. Staging is sandbox money: a SANDBOX badge is always visible there.
import { openPaymentResult } from './Payments';
import React, { useEffect, useRef, useState } from 'react';
import { sameTry } from '../ads/sameTry';
import { useUnsavedGuard } from '../lib/unsaved';
import { View, Text, Pressable, Linking, StyleSheet, Image } from 'react-native';
import { CampaignLevels, LookPick } from '../ads/levels';
import { lookCreative, lookProblem, type Look } from '../lib/adLevels';
import { RadiusMap, RadiusPick, useCircle } from '../components/RadiusMap';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Btn, Chip, Field, Row, Toggle, Segmented, StatStrip, Tag, useToast, LoadError } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { Card } from '../components/CompactCard';
import { HowItWorks } from '../components/Tour';
import { FixedFooter, FooterHost } from '../components/UI';
import { Icon } from '../components/Icon';
import { BillCard, useBill } from '../components/BillPreview';
import { SkeletonCard, FadeInUp } from '../lib/motion';
import { MonthFiles } from '../components/MonthFiles';
import { useFiles } from '../components/useFiles';
import { MediaTray } from '../components/MediaTray';
import { useMediaTray } from '../lib/media';
import { campaignCounts } from '../lib/boostRules';
import { AdQrCard } from '../components/AdQrCard';
import { call, online, useSession } from '../lib/api';
import { useSectionOn } from '../lib/useSection';
import { area, enquiryCreative, enquiryProblem, LEAD_WORDS, partBody, townsProblem, type Enquiry, type Part } from '../lib/adEnquiry';
import { LocationPicker } from '../components/LocationPicker';
import { PaySheet, PayOrder } from '../components/PaySheet';
import { RajiAdIdeas } from '../components/RajiAdIdeas';
import { countWord } from '../lib/glowGaps';
import { CompanyRow } from './CompanyPanel';
import { reachBody } from '../lib/adTools';
import { BizToolsCard, ReachCard, VersionsCard } from '../ads/bizTools';
import { BudgetDial, CDock, CHero, StepRail } from '../ads/cLook';
import { AccessFields, AdAsk, AdWordsFields, AdWordsLine, ButtonPicks, FreeAdCard, KindTag, LinkCheckCard, LinkKinds, MyPages, PartsNo, ReasonLine, RenewBtn, SayTag, statusText, useAdParts, WayChoice } from '../ads/adExtras';
import { AdVersions } from '../ads/adVersions';
import { altOf, buttonsFor, firstWay, fitWay, freeKindProblem, freeProblem, giftOf, isFreeAd, NO_WORDS, paidNote, partsOf, PROFILE_BUTTONS, rulesOf, runChoices, wordsBody, wordsOf, wordsProblem, type WordsForm } from '../ads/adWords';
import { isVideoUrl } from '../lib/uploads';
import { AdRun, AdStateTag, AdWho, EasyAd, useAdOptions, whoLine } from '../ads/shopAd';
import { anyWho, NO_WHO, whoBody, whoProblem, type AdOptions } from '../lib/shopAd';
import { num, date, rupees } from '../lib/locale';

const inr = (p?: number | null) => rupees(p ?? 0);
const day = (t?: number) => (t ? date(new Date(t), { day: 'numeric', month: 'short' }) : '—');
const CATS = ['retail', 'food', 'education', 'entertainment', 'tech', 'services', 'travel', 'beauty', 'fitness', 'local', 'other'];
const STATUS: Record<string, [string, string]> = { draft: [C.inkSoft, C.track], pending: [C.warn, C.warnSoft], changes: [C.warn, C.warnSoft], approved: [C.money, C.moneySoft], scheduled: [C.violet, C.violetSoft], active: [C.money, C.moneySoft],
  paused: [C.inkSoft, C.track], rejected: [C.danger, C.dangerSoft], cancelled: [C.inkSoft, C.track], completed: [C.violet, C.violetSoft], verified: [C.money, C.moneySoft], suspended: [C.danger, C.dangerSoft], on_hold: [C.danger, C.dangerSoft], archived: [C.inkSoft, C.track] };
const Pill = ({ s }: { s: string }) => { const [c, bg] = STATUS[s] ?? [C.inkSoft, C.track]; return <Tag label={statusText(s).toUpperCase()} color={c} bg={bg} />; };   // ads 26 Dec G10: the same plain word on every list
/** Staging runs on test-mode payments: always say so next to money. */
export function SandboxBadge() { const api = useSession(x => x.apiUrl); return /staging|localhost|127\.0\.0\.1/.test(api) ? <Tag label={$t("app.screens.Business.sandbox_test_money", "SANDBOX · TEST MONEY")} color={C.warn} bg={C.warnSoft} /> : null; }

function useLoad<T>(path: string | null, deps: any[] = []) {
  const [d, setD] = useState<T | null>(null); const [err, setErr] = useState<{ msg: string; status?: number } | null>(null); const [n, setN] = useState(0);
  useEffect(() => { if (!path) return; if (!online()) { setErr({ msg: 'Sign in to manage ads.' }); return; } setErr(null); call<T>('GET', path).then(setD).catch(e => setErr({ msg: e.message, status: e.status })); }, [path, n, ...deps]);
  return { d, err, reload: () => setN(x => x + 1), setD };
}

// ---------------- home / sign-up ----------------
export function Business({ navigation }: any) {
  useEditGuard(navigation, useScreenKey());   // 26 Dec: ask before leaving typed, unsaved text
  const st = useStyles(make_st, 'screens.Business.st');
  const rjiAds = useConfig(x => (x.cfg.features as any)?.rji === true && (x.cfg.features as any)?.rjiAds === true);      // owner 12 Dec: RAJI helps inside Ads Manager (OFF by default)
  const payOpen = useConfig(x => (x.cfg.features as any)?.money === true && (x.cfg.features as any)?.ads === true);      // payments closed: drafts only, and the page says so
  const boostsOn = useSectionOn('Boosts');   // S20.7: everything promoted in one place
  const topups = usePayShown('ad_topup');      // owner 17 Dec, Z2: no top-up is seen unless the admin switched it on
  const held = useAdOptions()?.on.hold === true;
  const acc = useLoad<any>('/business/account'); const list = useLoad<any>(acc.d ? '/business/campaigns' : null, [acc.d?.id]); const { toast, show } = useToast();
  const [f, setF] = useState<any>({ businessName: '', email: '', category: 'local', phone: '', website: '', taxId: '' }); const [busy, setBusy] = useState(false);
  const [topup, setTopup] = useState('500'); const [pay, setPay] = useState<PayOrder | null>(null);
  const create = async () => { const phone = storedPhone(f.phone); if (phone === null) return show('Enter a 10-digit Indian mobile number, or leave phone empty', 'err'); setBusy(true); try { await call('POST', '/business/account', { ...f, phone }); show('Business created — we’ll verify it shortly'); acc.reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const addFunds = async () => { const amt = Math.round(Number(topup) * 100); if (!amt) return; setBusy(true);
    try { const r = await call<any>('POST', '/business/wallet/topup', { amount: amt }); if (r.payUrl) setPay({ ...r, amount: amt }); else if (r.orderId) openPaymentResult(r.orderId); else show(r.message ?? 'Order created'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  if (!online()) return <Screen><Header title={$t("app.screens.Business.ads_manager", "Ads Manager")} /><Card><Text style={T.small}>{$t("app.screens.Business.sign_in_to_manage_ads", "Sign in to manage ads.")}</Text></Card></Screen>;
  if (acc.err?.status === 403) return <Screen><Header title={$t("app.screens.Business.ads_manager", "Ads Manager")} /><CompanyRow navigation={navigation} /><Card><Text style={T.small}>{$t("app.screens.Business.ads_manager_is_switched_off_right_now", "Ads Manager is switched off right now.")}</Text></Card></Screen>;
  if (acc.err?.status === 404) return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Business.ads_manager", "Ads Manager")} sub={$t("app.screens.Business.promote_your_business_on_glow", "Promote your business on Glow")} />
      <View style={{ alignSelf: 'flex-start', marginTop: -6, marginBottom: S.md }}><SandboxBadge /></View>
      <Card><Text style={T.h3}>{$t("app.screens.Business.start_advertising", "Start advertising")}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Business.any_account_can_advertise", "Any account can advertise. Your personal account stays as it is; switching to Professional is optional.")}</Text>
        <Btn small kind="ghost" title={$t("app.screens.Business.account_mode", "Account mode")} icon="user" style={{ alignSelf: 'flex-start', marginTop: S.xs }} onPress={() => navigation.navigate('AccountMode')} /></Card>
      <View style={{ marginTop: S.md }}><VerifyCard kind="advertiser" amount={null} /></View>
      <Card style={{ marginTop: S.md, marginBottom: S.md }}><Text style={T.h3}>{$t("app.screens.Business.create_your_business_account", "Create your business account")}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Business.we_verify_every_advertiser_before_ads_ru", "We verify every advertiser before ads run. Ads appear only in Glow — never in Hush chats, calls or Moods.")}</Text></Card>
      <Field label={$t("app.screens.Business.name_on_your_ads", "Name shown on your ads (yours or your business)")} value={f.businessName} onChangeText={v => setF({ ...f, businessName: v })} maxLength={120} />
      <Field label={$t("app.screens.Business.business_email", "Business email")} value={f.email} onChangeText={v => setF({ ...f, email: v.trim() })} autoCapitalize="none" keyboardType="email-address" />
      <PhoneField label={$t("app.screens.Business.phone_optional", "Phone (optional)")} value={f.phone} onChange={v => setF({ ...f, phone: v })} />
      <Field label={$t("app.screens.Business.website_optional", "Website (optional)")} value={f.website} onChangeText={v => setF({ ...f, website: v.trim() })} autoCapitalize="none" />
      <Field label={$t("app.screens.Business.gstin_tax_id_optional", "GSTIN / tax id (optional)")} value={f.taxId} onChangeText={v => setF({ ...f, taxId: v.toUpperCase() })} autoCapitalize="characters" maxLength={40} />
      <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Business.category", "CATEGORY")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{CATS.map(c => <Chip key={c} label={c[0].toUpperCase() + c.slice(1)} active={f.category === c} onPress={() => setF({ ...f, category: c })} />)}</View>
      <Btn title={busy ? 'Creating…' : 'Create business'} icon="check" disabled={busy || f.businessName.trim().length < 2 || !f.email.includes('@')} onPress={create} />
    </Screen>{toast}</View>);
  const a = acc.d; const cs: any[] = list.d?.campaigns ?? list.d ?? [], known = (v: string) => (list.d ? v : list.err ? '–' : '…');      // nothing is counted before the list is here
  return (
    <FooterHost><Screen>
      <Header title={$t("app.screens.Business.ads_manager", "Ads Manager")} sub={a?.businessName ?? 'Your business'} />
      <View style={{ alignSelf: 'flex-start', marginTop: -6, marginBottom: S.md }}><SandboxBadge /></View>
      <CompanyRow navigation={navigation} />
      <BizToolsCard navigation={navigation} />
      <AdsPlanLine navigation={navigation} />
      {rjiAds ? <Card style={{ marginBottom: S.md }}><Row icon="spark" title={$t("app.screens.Business.rji_suggests", "RAJI suggests an audience, budget and ad text")} sub={$t("app.screens.Business.rji_suggests_sub", "A draft for you to check; nothing is sent or spent")} onPress={() => navigation.navigate('RjiAds')} /></Card> : null}
      {acc.err ? <LoadError msg={acc.err.msg} onRetry={acc.reload} /> : !a ? <SkeletonCard media={false} /> : (<>
        <Card>
          <Row icon="shop" title={a.businessName} sub={a.status === 'verified' ? 'Verified advertiser' : a.status === 'pending' ? 'Verification in progress — you can draft campaigns now' : (a.reviewNote || 'Contact support')} right={<Pill s={a.status} />} />
        </Card>
        <View style={{ marginTop: S.md }} /><HowItWorks module="ads" /><CHero label={$t('app.screens.Business.money_for_ads', 'Money for ads')} value={inr(a.wallet)} kpis={[{ label: $t('app.screens.Business.campaigns', 'Campaigns'), value: known(String(cs.length)) }, { label: $t('app.screens.Business.live', 'Live'), value: known(String(cs.filter(c => c.status === 'active').length)) }, { label: $t('app.screens.Business.spent', 'Spent'), value: known(inr(cs.reduce((n, c) => n + (c.spent ?? 0), 0))) }]} />
        <View style={{ marginTop: S.md }} />
        <CollapsibleSection screen="Business" id="campaigns" index={0} title={$t("app.screens.Business.campaigns", "Campaigns")} summary={list.d ? cs.length : undefined}>
          {!list.d ? (list.err ? <LoadError msg={list.err.msg} onRetry={list.reload} /> : <SkeletonCard media={false} />) : cs.length ? cs.map((c, i) => (
          <FadeInUp key={c.id} index={i}><Card style={{ marginBottom: 10 }} onPress={() => navigation.navigate('BusinessCampaign', { id: c.id })}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text style={[T.h3, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}</Text><KindTag c={c} />{held && c.state ? <AdStateTag s={c.state} /> : <SayTag c={c} upper />}</View>
            <ReasonLine c={c} />
            <Text style={[T.small, { marginTop: 4 }]}>{c.objective} · {(c.placements ?? []).join(', ')} · {day(c.startAt)} – {day(c.endAt)}</Text>
            <View style={st.bar}><View style={[st.fill, { width: `${Math.min(100, (100 * (c.spent ?? 0)) / Math.max(1, c.budget))}%` }]} /></View>
            <Text style={T.small}>{isFreeAd(c) ? $t('app.ads.plain.free_short', 'Free ad, no money taken') : <>{sayWith($t('app.screens.Business.of', "{y} of {x}"), inr(c.budget), inr(c.spent))}</>} · {campaignCounts(c).impressions === 'Hidden' ? $t("app.screens.Business.few_yet", "views and clicks show once 50 people have seen it") : <>{campaignCounts(c).impressions} {$t("app.screens.Business.impressions", "impressions ·")} {campaignCounts(c).clicks} {$t("app.screens.Business.clicks", "clicks")}</>}{c.ctr != null ? ` · CTR ${(c.ctr * 100).toFixed(2)}%` : ''}</Text>
          </Card></FadeInUp>)) : <Card><Text style={T.small}>{$t("app.screens.Business.no_campaigns_yet_create_one_it_starts_as", "No campaigns yet. Create one — it starts as a draft until you submit it for review.")}</Text></Card>}
        </CollapsibleSection>
        {boostsOn ? <Card style={{ marginBottom: S.md }}><Row icon="bolt" title={$t("app.screens.Boost.my_boosts", "My Boosts")} sub={$t("app.screens.Business.boosts_sub", "Posts and stories you promoted")} onPress={() => navigation.navigate('Boosts')} /></Card> : null}
        <CollapsibleSection screen="Business" id="wallet" index={1} title={$t("app.screens.Business.ad_wallet", "Ad wallet")} summary={inr(a.wallet)}>
        {!topups ? <Card><Text style={T.body}>{$t('app.screens.Business.in_wallet', 'In your ad wallet: {x}').replace('{x}', inr(a.wallet))}</Text></Card> : <Card>
          <Text style={T.h3}>{$t("app.screens.Business.add_funds", "Add funds")}</Text>
          {!payOpen ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Business.payments_closed", "Payments are not open yet. You can prepare campaigns now; they are kept as drafts.")}</Text> : <><FieldRow style={{ gap: 8, marginTop: 8 }}>
            <View style={{ flex: 1 }}><Field label={`Amount (min ${inr(a.policy?.minTopup)})`} value={topup} onChangeText={v => setTopup(v.replace(/[^0-9]/g, ''))} keyboardType="number-pad" /></View>
            <Btn small title={busy ? '…' : 'Pay'} icon="cash" disabled={busy || a.status !== 'verified'} onPress={addFunds} />
          </FieldRow>
          {a.status !== 'verified' ? <Text style={T.small}>{$t("app.screens.Business.funds_can_be_added_once_your_business_is", "Funds can be added once your business is verified.")}</Text> : null}</>}
        </Card>}
        </CollapsibleSection>
        <CollapsibleSection screen="Business" id="billing" index={2} title={$t("app.screens.Business.billing_leads", "Billing & leads")}>
        <Card>
          <Row icon="cash" title={$t("app.screens.Business.billing_invoices", "Billing & invoices")} sub={$t("app.screens.Business.gst_details_spend_limit_auto_recharge_ta", "GST details, spend limit, auto-recharge, tax invoices")} onPress={() => navigation.navigate('BusinessBilling')} />
          <Row icon="users" title={$t("app.screens.Business.leads", "Leads")} sub={$t("app.screens.Business.people_who_filled_your_lead_forms", "People who filled your lead forms")} onPress={() => navigation.navigate('BusinessLeads')} />
        </Card><AdsExtras /><BusinessMarketing /><BizKit /><BizGrowth /><AskRajiHere about={$t('app.raji.about_business', 'Help me with my ads and my business')} />
        </CollapsibleSection>
      </>)}
    </Screen>{a ? <FixedFooter><CDock on="home" newLabel={$t("app.screens.Business.new_campaign", "New campaign")} onNew={() => navigation.navigate('BusinessCampaignNew')} items={[
      { key: 'home', label: $t('app.screens.Business.dock_home', 'Home'), icon: 'chart' }, { key: 'leads', label: $t('app.screens.Business.dock_leads', 'Leads'), icon: 'users', onPress: () => navigation.navigate('BusinessLeads') },
      { key: 'wallet', label: $t('app.screens.Business.dock_wallet', 'Wallet'), icon: 'wallet', onPress: () => navigation.navigate('BusinessBilling') }, { key: 'me', label: $t('app.screens.Business.dock_business', 'Business'), icon: 'shop', onPress: () => navigation.navigate('AccountMode') }]} /></FixedFooter> : null}{toast}<PaySheet order={pay} title={$t("app.screens.Business.add_funds_to_your_ad_wallet", "Add funds to your ad wallet")} onClose={() => { const id = pay?.orderId; setPay(null); if (id) openPaymentResult(id); }} /></FooterHost>
  );
}

// ---------------- campaign wizard ----------------
const OBJECTIVES: [string, string, string][] = [['reach', 'Reach', 'Show it to as many people as possible'], ['engagement', 'Engagement', 'Reactions, comments and shares'], ['profile_visits', 'Profile visits', 'Send people to your profile'], ['clicks', 'Website clicks', 'Send people to your link']];
const PLACES: [string, string][] = [['feed', 'Glow stream'], ['explore', 'Roam'], ['flicks', 'Between videos'], ['blinks', 'Between stories'],
  // Hush placements (owner decision 28 Nov: allowed, each switched on and priced by LoopVib admins; never inside chats or calls)
  ['hush_inbox', 'Hush chat list'], ['hush_moods', 'Hush Moods'], ['hush_channels', 'Hush Channels discovery'], ['hush_directory', 'Hush business directory']];
type AdBundle = { name: string; line: string; placements: string[]; days: number; price: number };
const INTERESTS = ['Food', 'Travel', 'Comedy', 'Music', 'Art', 'Finance', 'Tech', 'Sports', 'Fitness', 'Fashion', 'Gaming', 'Movies', 'Books', 'Education', 'Nature', 'Life'];
/** The four-step easy ad while the admin has it on; a post or profile to promote, and "Use the full form", open the six-step form. */
export function BusinessCampaignNew(p: any) { return <NeedsAdsPlan navigation={p.navigation}><CampaignNew {...p} /></NeedsAdsPlan>; }
function CampaignNew(p: any) {
  const o = useAdOptions(), [full, setFull] = useState(false); const pre = !!(p.route?.params?.postId || p.route?.params?.kind || p.route?.params?.url);
  if (full || pre || o === null) return <CampaignForm {...p} o={o} />;
  return o === undefined ? <Screen><Header title={$t("app.screens.Business.new_campaign", "New campaign")} /><SkeletonCard media={false} /></Screen> : o.on.easy ? <EasyAd o={o} navigation={p.navigation} start={p.route?.params?.easy} full={() => setFull(true)} /> : <CampaignForm {...p} o={o} />;
}
function CampaignForm({ navigation, route, o }: { navigation: any; route: any; o?: AdOptions | null }) {
  const { toast, show } = useToast(); const [step, setStep] = useState(0); const [busy, setBusy] = useState(false);
  const [name, setName] = useState(''); const [objective, setObjective] = useState('reach');
  const pre = route?.params ?? {};   // 'Advertise this post' / 'Promote my profile' open the wizard pre-filled
  const [kind, setKind] = useState<'sponsored_post' | 'profile_promotion' | 'learn'>(pre.kind === 'profile_promotion' ? 'profile_promotion' : 'sponsored_post'); const lrn = useLoad<{ items: { id: string; name: string; address?: string }[] }>('/business/learn-route/listings'), places2 = lrn.d?.items ?? [], [lrId, setLrId] = useState<string | null>(null);      // R186 Learn Route ads (OFF: 404, no choice)
  const [postId, setPostId] = useState<string | null>(pre.postId ?? null);
  // A01: several brands under one business (#490); 404 on older servers → no brand step
  const brands = useLoad<any[]>('/business/brands'); const myBrands = (Array.isArray(brands.d) ? brands.d : []).filter((b: any) => b.status === 'active'); const [brandId, setBrandId] = useState<string | null>(null);
  const acct = useLoad<any>('/business/account'); const mine = useLoad<any>('/users/me/posts');
  const book = useLoad<any>('/pricing');
  // Hush placements: open only when the admin switch is on AND its price SKU is live in /pricing (ads.hush_<n>_placement_rate)
  const hushSku = (k: string) => (book.d?.items ?? []).find((i: any) => i.code === `ads.${k}_placement_rate` && i.price > 0);
  const allowed: string[] = (acct.d?.policy?.placements ?? ['feed', 'explore']); const minBudget = (acct.d?.policy?.minBudget ?? 50000) / 100;
  const [interests, setInterests] = useState<string[]>([]); const [adultsOnly, setAdultsOnly] = useState(false);
  // admin price per placement when the server sends one (policy.placementPrices: { place: { cpm|perDay paise } })
  const priceOf = (k: string): string | undefined => { const h = k.startsWith('hush_') ? hushSku(k) : null; if (h) return `${h.slab ? 'from ' : ''}${rupees(h.price)} placement rate`; const p = acct.d?.policy?.placementPrices?.[k]; if (!p) return undefined; const v = p.cpm ?? p.perDay; return v ? `${rupees(v)} ${p.cpm ? 'per 1,000 views' : 'per day'}` : undefined; };
  const bundlesOn = useSwitch('adBundles'); const bundles = useLoad<{ items: AdBundle[] }>(bundlesOn ? '/business/ad-bundles' : null);      // staff's ready choices: places, days and one price
  const [places, setPlaces] = useState<string[]>(['feed']); const [budget, setBudget] = useState('500'); const [daily, setDaily] = useState(''); const [days, setDays] = useState(7);
  const [title, setTitle] = useState(''); const [body, setBody] = useState(''); const [cta, setCta] = useState('Learn more'); const [url, setUrl] = useState<string>(typeof pre.url === 'string' ? pre.url : ''); const [look, setLook] = useState<Look | null>(null), tray = useMediaTray(look === 'carousel' ? 10 : look === 'blink' ? o?.storyPages ?? 1 : 1);
  const ap = useAdParts(), al = ap.allowed; const [way, setWay] = useState(''), [words, setWords] = useState<WordsForm>(NO_WORDS), [link, setLink] = useState<{ no: string | null; busy: boolean }>({ no: null, busy: false });   // ads 26 Dec: G1 free ads and gifts, G3 words, G6 link check, G12 words for everybody (all OFF)
  const wayNow = way || 'paid', isFree = !!al && wayNow !== 'paid' && !!ap.ways.find(w => w.id === wayNow)?.ok, giftId = isFree ? giftOf(wayNow) : '', rules = isFree ? rulesOf(al, giftId) : null;
  // R153: 'Customer enquiries' (a message or a form) and where the ad runs. Both OFF until an admin switches them on.
  const forms = useConfig(x => (x.cfg.features as any).adLeadForm === true), asks = useConfig(x => (x.cfg.features as any).adEnquiries === true) && !(acct.d?.policy?.goalsOff ?? []).includes('leads'), placed = useConfig(x => (x.cfg.features as any).adArea === true);
  const [enq, setEnq] = useState<Enquiry>({ how: 'chat', fields: ['name', 'phone'], privacyUrl: '' }); const leads = asks && objective === 'leads';
  const circleOn = useCircle(); const rp = acct.d?.policy?.radius; const [cities, setCities] = useState(''), [at, setAt] = useState<{ lat: number; lng: number; label: string } | null>(null), [wish, setKm] = useState(10), [pickAt, setPickAt] = useState(false);
  const km = Math.min(Math.max(wish, rp?.minKm ?? 1), rp?.maxKm ?? 100), where = placed ? area(cities, at, km) : {}; const townsNo = placed && !at ? townsProblem(cities) : null;
  const more = anyWho(o), [who, setWho] = useState(NO_WHO), narrow = more ? whoBody(at && placed ? { ...who, areas: [] } : who, o!) : {};      // small-shop ads: age, device, languages, hours; each part OFF until the admin opens it
  const goals = asks ? [...OBJECTIVES, ['leads', $t("app.screens.Business.customer_enquiries", "Customer enquiries"), $t("app.screens.Business.people_message_you_or_fill_in_a_form", "People message you or fill in a form")] as [string, string, string]] : [...OBJECTIVES]; const wordOn = useSwitch('commentLinkAds'); if (wordOn && kind === 'sponsored_post') goals.push(['word_link', $t("app.screens.Business.comment_a_word", "Comment a word"), $t("app.screens.Business.they_comment_we_send_your_link", "They comment, we send your link")]);
  const looks = (!leads && o?.on.formatPage ? o.looks ?? [] : []).filter(l => !rules?.formats || rules.formats.includes(l)), picked = look && looks.includes(look) ? look : null, lookNo = picked ? lookProblem(picked, tray.items.map(i => i.file.kind), places, title, body, o?.storyPages) : null;
  const STEPS = ['Objective', 'Audience', 'Placements', 'Budget', 'Creative', 'Review'];
  const brandNo = acct.d?.needsBrand === true && !brandId;      // the company keeps its budgets per brand: said on the first page, not after Submit
  useEffect(() => { if (!al || way) return; const w = firstWay(al); setWay(w); const f = w === 'paid' ? null : fitWay(w, al, places, days); if (f) { setPlaces(f.places); setDays(f.days); } }, [al]);      // eslint-disable-line react-hooks/exhaustive-deps
  const pickWay = (id: string) => { const f = al ? fitWay(id, al, places, days) : null; if (!f) return; setWay(id); setPlaces(f.places); setDays(f.days); };      // only what the server would refuse changes
  const video = tray.items.length === 1 && tray.items[0].file.kind === 'video';      // lines under a video: only where the ad is one video
  const paid = isFree ? null : paidNote(al), paidNo = !!paid?.stop;   // paid ads can't be sent now: a draft can still be prepared, unless this kind of account has none at all
  const freeNo = isFree ? freeProblem(rules, places, days) ?? freeKindProblem(rules, !leads ? [] : step < 4 && forms ? ['click_to_chat', 'lead_form'] : [enq.how === 'chat' ? 'click_to_chat' : 'lead_form']) : null;
  const wordsNo = ap.words || ap.access ? wordsProblem({ ...words, hashtags: ap.words ? words.hashtags : '', captions: ap.access && video ? words.captions : '', langs: ap.access ? words.langs : [] }) : null;
  const extraNo = !!wordsNo || (ap.links && (!!link.no || link.busy));
  const ok = [name.trim().length >= 2 && !brandNo && (kind === 'profile_promotion' || (kind === 'learn' ? !!lrId : !!postId)), !townsNo && !(more && whoProblem(who, o!, !!leads)), places.length > 0 && (!leads || places.some(p => p === 'feed' || p === 'explore')), (isFree ? !freeNo : !paidNo && Number(budget) >= minBudget && (!daily || (Number(daily) >= 100 && Number(daily) <= Number(budget)))), title.trim().length > 0 && (!url || /^https:\/\//.test(url)) && (!leads || (!enquiryProblem(enq, tray.items.map(i => i.file.kind)) && !freeNo)) && !lookNo && !extraNo, true][step];
  const again = useRef(sameTry()).current; const sent = useUnsavedGuard(navigation, !!(name.trim() || title.trim() || body.trim() || tray.items.length));
  const create = async (submit: boolean) => {
    if (tray.isLocked()) return; if (busy) return;
    setBusy(true); const release = tray.hold();
    try {
      const urls = tray.items.length ? await tray.uploadAll() : [], mediaUrl: string | undefined = urls[0]; const more = partsOf(wordsBody({ ...words, alt: urls.length ? words.alt : '', captions: video ? words.captions : '' }), { tagline: ap.words, access: ap.access });
      const now = Date.now(); const start = now + 5 * 60_000;
      const c = await call<any>('POST', '/business/campaigns', again({ name: name.trim(), objective, type: kind === 'learn' ? 'profile_promotion' : kind, ...(kind === 'sponsored_post' ? { postId } : {}), pricing: isFree ? 'free' : 'cpm', budget: isFree ? 0 : Math.round(Number(budget) * 100), dailyCap: isFree || !daily ? null : Math.round(Number(daily) * 100), ...(giftId ? { giftId } : {}),
        startAt: start, endAt: start + days * 86_400_000, placements: places, targeting: { interests, adultsOnly, ...where, ...narrow }, creative: { title: title.trim(), body: body.trim(), cta: cta.trim() || 'Learn more', ...(url ? { url } : {}), ...(mediaUrl ? { mediaUrl } : {}), ...more, ...(brandId ? { brandId } : {}), ...(kind === 'learn' && lrId ? { learnRouteId: lrId } : {}) } }, ['startAt', 'endAt']));
      // the message button or the form is its own part of the ad, reviewed too. If it can't be added, the draft is taken away again: it would run without its button.
      if (leads || picked) { try { const cr = await call<any>('POST', `/business/campaigns/${c.id}/creatives`, { ...(picked ? lookCreative(picked, { title, body, cta, url }, urls, ap.buttons) : enquiryCreative(enq, { title: title.trim(), body: body.trim() }, mediaUrl ?? '')), ...more }); if (submit) await call('POST', `/business/creatives/${cr.id}/submit`); }
        catch (e: any) {
          const gone = await call('DELETE', `/business/campaigns/${c.id}`).then(() => true).catch(() => false); if (gone) throw e;
          show(e.message, 'err'); setTimeout(() => { sent(); navigation.replace('BusinessCampaign', { id: c.id }); }, 700); return;      // the answer was lost and it is there after all: go on from that one, never a second
        } }
      if (submit) { try { await call('POST', `/business/campaigns/${c.id}/submit`); show('Submitted for review'); } catch (e: any) { sent(); navigation.replace('BusinessCampaign', { id: c.id, note: e.message }); return; } }
      else show('Saved as a draft');
      setTimeout(() => { sent(); navigation.replace('BusinessCampaign', { id: c.id }); }, 700);
    } catch (e: any) { show(e.message, 'err'); } finally { release(); setBusy(false); }
  };
  const toggle = (l: string[], set: (v: string[]) => void, v: string) => set(l.includes(v) ? l.filter(x => x !== v) : [...l, v]);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Business.new_campaign", "New campaign")} sub={`Step ${step + 1} of ${STEPS.length} · ${STEPS[step]}`} />
      <View style={{ alignSelf: 'flex-start', marginTop: -6, marginBottom: S.md }}><SandboxBadge /></View>
      <StepRail steps={STEPS} step={step} />
      <PartsNo p={ap} />
      {step === 0 ? (<>
        <Field label={$t("app.screens.Business.campaign_name", "Campaign name")} value={name} onChangeText={setName} maxLength={120} placeholder={$t("app.screens.Business.diwali_sale_coimbatore", "Diwali sale · Coimbatore")} />
        {myBrands.length ? (<>
          <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Business.which_brand_is_this_for", "WHICH BRAND IS THIS FOR?")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
            {acct.d?.needsBrand === true ? null : <Chip label={acct.d?.businessName ?? 'My business'} active={!brandId} onPress={() => setBrandId(null)} />}
            {myBrands.map((b: any) => <Chip key={b.id} label={b.verified ? `${b.name} ✓` : b.name} active={brandId === b.id} onPress={() => setBrandId(b.id)} />)}
          </View>
        </>) : null}
        {brandNo ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginBottom: 12 }]}>{myBrands.length ? $t("app.screens.Business.brand_first", "Choose a brand first. Your company keeps its ad budgets per brand.") : $t("app.ads.shopAd.no_brand", "Your company has no brand yet. Add one on the Ads website first.")}</Text> : null}
        <Segmented options={[{ key: 'sponsored_post', label: 'Boost a post' }, { key: 'profile_promotion', label: 'Promote my profile' }, ...(places2.length ? [{ key: 'learn' as const, label: $t("app.learn.LearnRoute.title", "Learn Route") }] : [])]} value={kind} onChange={setKind} style={{ marginBottom: 12 }} />
        {kind === 'learn' ? <>
          <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.learn.LearnRoute.pick_ad", "WHICH LISTING IS THE AD FOR?")}</Text>
          {places2.map(l => <Card key={l.id} style={{ marginBottom: 6, borderColor: lrId === l.id ? C.violet : C.line }} onPress={() => setLrId(l.id)}><Row icon={lrId === l.id ? 'check' : 'book'} title={l.name} sub={l.address || undefined} /></Card>)}
        </> : null}
        {kind === 'sponsored_post' ? (<>
          <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Business.pick_the_drop_to_boost", "PICK THE POST TO BOOST")}</Text>
          {(mine.d?.items ?? []).filter((p: any) => !p.hidden).slice(0, 12).map((p: any) => <Card key={p.id} style={{ marginBottom: 6, borderColor: postId === p.id ? C.violet : C.line }} onPress={() => setPostId(p.id)}><Row icon={postId === p.id ? 'check' : 'image'} title={(p.text || 'Photo post').slice(0, 60)} sub={countWord(p.views, $t("app.glowGaps.view", "view"), $t("app.glowGaps.views", "views"))} /></Card>)}
          {mine.err ? <LoadError msg={mine.err.msg} onRetry={mine.reload} /> : !mine.d ? <SkeletonCard media={false} /> : null}
          {mine.d && !(mine.d.items ?? []).length ? <Text style={T.small}>{$t("app.screens.Business.post_a_drop_first_you_can_only_boost_you", "Post something first. You can only boost your own posts.")}</Text> : null}
        </>) : null}
        <Text style={[T.tiny, { marginTop: 12, marginBottom: 8 }]}>{$t("app.screens.Business.goal", "GOAL")}</Text>
        {goals.map(([k, t, d]) => <Card key={k} style={{ marginBottom: 8, borderColor: objective === k ? C.violet : C.line }} onPress={() => setObjective(k)}><Row icon={objective === k ? 'check' : 'bolt'} title={t} sub={d} /></Card>)}{objective === 'word_link' ? <Row icon="comment" title={$t("app.screens.Business.set_word", "Set the word and the link")} sub={postId ? undefined : $t("app.screens.Business.pick_post_first", "Pick the post first")} onPress={postId ? () => navigation.navigate('CommentLinks', { postId }) : undefined} /> : null}
              <Text style={[T.tiny, { marginTop: 12, marginBottom: 8 }]}>{$t("app.screens.Business.how_people_see_it", "HOW PEOPLE WILL SEE IT")}</Text>
        {(() => { const p = (mine.d?.items ?? []).find((x: any) => x.id === postId); const m = p?.media?.[0]; return <AdPreview c={{ creative: { title: title.trim() || name.trim() || acct.d?.businessName || '', body: body.trim() || p?.text || '', cta, url, mediaUrl: m?.kind === 'video' ? '' : (m?.view ?? m?.url ?? '') } }} />; })()}{/* the C look (owner 19 Dec): the live preview from the first step */}
      </>) : step === 1 ? (<>
        <Text style={T.small}>{more ? $t("app.screens.Business.choose_who_sees", "Choose who sees the ad. We use only what people told us or allowed. Never messages, Moods, health or location history.") : $t("app.screens.Business.targeting_is_privacy_safe_only_the_inter", "Targeting is privacy-safe: only the interests people chose and an adults-only switch. Never messages, Moods, health or location history.")}</Text>
        <SavedPeople interests={interests} adultsOnly={adultsOnly} onPick={(i, adults) => { setInterests(i); setAdultsOnly(adults); }} />
        <Text style={[T.tiny, { marginTop: 12, marginBottom: 8 }]}>{$t("app.screens.Business.interests_optional_up_to_10", "INTERESTS (OPTIONAL, UP TO 10)")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{INTERESTS.map(i => <Chip key={i} label={i} active={interests.includes(i)} onPress={() => interests.length < 10 || interests.includes(i) ? toggle(interests, setInterests, i) : null} />)}</View>
        {placed ? <View style={{ marginTop: S.md }}>
          <Text style={T.h3}>{$t("app.screens.Business.where_it_runs", "Where it runs")}</Text><Text style={T.small}>{$t("app.screens.Business.nothing_chosen_all_of_india", "Nothing chosen: all of India.")}</Text>
          {at ? null : <Field label={$t("app.screens.Business.towns", "Towns, with commas")} value={cities} onChangeText={setCities} maxLength={600} placeholder={$t("app.screens.Business.coimbatore_erode", "Coimbatore, Erode")} />}
          {townsNo ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{townsNo}</Text> : null}
          {rp?.enabled ? <><Row icon="pin" title={at ? at.label : $t("app.screens.Business.around_one_place", "Around one place")} sub={at ? `${km} km` : who.areas.length ? $t("app.screens.Business.areas_first", "Remove the small areas first") : undefined} onPress={() => { if (!who.areas.length) setPickAt(true); }} right={at ? <Btn small kind="ghost" title={$t("app.screens.Business.remove_place", "Remove")} onPress={() => setAt(null)} /> : undefined} />
            {at && circleOn ? <RadiusPick at={at} km={km} bg={rp.map} limits={rp} onKm={setKm} targeting={{ countries: ['IN'], interests, adultsOnly, ...narrow }} /> : null}
            {at && !circleOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{[...new Set([2, 5, 10, 25, 50, 100].filter(n => n >= rp.minKm && n <= rp.maxKm).concat(km))].sort((a, b) => a - b).map(n => <Chip key={n} label={`${n} km`} active={km === n} onPress={() => setKm(n)} />)}</View> : null}
            {at && !circleOn ? <RadiusMap at={at} km={km} bg={rp.map} /> : null}
            <LocationPicker visible={pickAt} onClose={() => setPickAt(false)} onPick={p => { if (p && p.lat != null && p.lng != null) setAt({ lat: p.lat, lng: p.lng, label: p.place }); else if (p) show('Choose a place from the list, so we know where it is', 'err'); else setAt(null); }} /></> : null}
        </View> : null}
        {more ? <AdWho o={o!} asks={!!leads} circle={!!at && placed} bg={rp?.map} w={who} onChange={setWho} targeting={{ countries: ['IN'], interests, adultsOnly, ...where, ...narrow }} /> : null}
        <Card style={{ marginTop: S.md }}><Row icon="shield" title={$t("app.screens.Business.adults_only_18", "Adults only (18+)")} sub={$t("app.screens.Business.required_for_restricted_categories", "Required for restricted categories")} right={<Toggle value={adultsOnly} onChange={setAdultsOnly} label={$t("app.screens.Business.adults_only", "Adults only")} />} /></Card>
      </>) : step === 2 ? (<>
        {bundlesOn && bundles.d?.items?.length ? <View style={{ marginBottom: S.md }}><Text style={T.h3}>{$t('app.adBundles.title', 'Bundles')}</Text><Text style={[T.small, { marginBottom: 8 }]}>{$t('app.adBundles.sub', 'One price for all of it. You can still change everything.')}</Text>
          {bundles.d.items.map(b => { const on = b.days === days && Number(budget) * 100 === b.price && b.placements.length === places.length && b.placements.every(x => places.includes(x)); return <Card key={b.name} style={{ marginBottom: 8, borderColor: on ? C.violet : C.line }} onPress={() => { setPlaces(b.placements); setDays(b.days); setBudget(String(b.price / 100)); setDaily(''); }}><Row icon={on ? 'check' : 'layers'} title={`${b.name}, ${rupees(b.price)}`} sub={[b.line, b.placements.map(p => PLACES.find(x => x[0] === p)?.[1] ?? p).join(', '), $t('app.adBundles.days', '{n} days').replace('{n}', String(b.days))].filter(Boolean).join(' · ')} /></Card>; })}</View> : null}
        {PLACES.map(([k, t]) => allowed.includes(k)
          ? <Card key={k} style={{ marginBottom: 8, borderColor: places.includes(k) ? C.violet : C.line }} onPress={() => toggle(places, setPlaces, k)}><Row icon={places.includes(k) ? 'check' : 'image'} title={t} sub={priceOf(k)} /></Card>
          : <Card key={k} style={{ marginBottom: 8, opacity: 0.5 }}><Row icon="lock" title={t} sub={k.startsWith('hush_') ? 'Turned off by LoopVib' : 'Not open to advertisers yet'} /></Card>)}
        <Text style={T.small}>{$t("app.screens.Business.ads_never_appear_inside_hush_chats_calls", "Ads never appear inside Hush chats, calls, locked chats, payments, security or support screens.")}</Text>
      </>) : step === 3 ? (<>
        {al && ap.ways.length ? <WayChoice a={al} list={ap.ways} way={wayNow} onWay={pickWay} /> : paid?.text ? <Text accessibilityRole={paidNo ? 'alert' : undefined} style={[T.small, { marginBottom: 8 }, paidNo ? { color: C.danger } : null]}>{paid.text}</Text> : null}
        {isFree ? null : <>
        <BudgetDial rupees={Number(budget) || 0} max={Math.max(minBudget * 10, Number(budget) || 0)} min={minBudget} onChange={n => setBudget(String(n))} under={$t('app.adBundles.days', '{n} days').replace('{n}', String(days))} />
        <Field label={`Total budget (₹, minimum ₹${num(minBudget, 3)})`} value={budget} onChangeText={v => setBudget(v.replace(/[^0-9]/g, ''))} keyboardType="number-pad" />
        <Field label={$t("app.screens.Business.daily_cap_optional", "Daily cap (₹, optional)")} value={daily} onChangeText={v => setDaily(v.replace(/[^0-9]/g, ''))} keyboardType="number-pad" />
        </>}
        <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Business.run_for", "RUN FOR")}</Text>
        <Segmented options={runChoices(rules ? rules.days : null, days).map(d => ({ key: String(d), label: $t('app.adBundles.days', '{n} days').replace('{n}', String(d)) }))} value={String(days) as any} onChange={(v: any) => setDays(Number(v))} />
        {isFree ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }, freeNo ? { color: C.danger } : null]}>{freeNo ?? $t('app.ads.plain.free_after', 'Starts after approval. No money is taken.')}</Text> : <>
        <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Business.starts_after_approval_billed_per_1_000_i", "Starts after approval · billed per 1,000 impressions from your ad wallet.")}</Text>
        <ReachCard body={reachBody(Number(budget) * 100, days, { interests, adultsOnly, ...where, ...narrow }, places, daily ? Number(daily) * 100 : null)} />
        </>}
      </>) : step === 4 ? (<>
        {looks.length ? <LookPick open={looks} look={picked} onLook={setLook} problem={lookNo} /> : null}
        <Field label={$t("app.screens.Business.headline", "Headline")} value={title} onChangeText={setTitle} maxLength={80} />
        <RajiAdIdeas kind="headline" about={body || title} onPick={l => setTitle(l.slice(0, 80))} />
        <Field label={$t("app.screens.Business.text", "Text")} value={body} onChangeText={setBody} maxLength={200} multiline />
        <Field label={$t("app.screens.Business.button", "Button")} value={cta} onChangeText={setCta} maxLength={30} />
        <ButtonPicks list={leads ? [] : buttonsFor(ap.buttons, picked)} now={cta} onPick={setCta} />
        <Field label={$t("app.screens.Business.link_https_optional", "Link (https://, optional)")} value={url} onChangeText={v => setUrl(v.trim())} autoCapitalize="none" />
        {ap.links && al ? <><LinkKinds a={al} />{al.links.includes('inside') ? <MyPages onPick={setUrl} /> : null}<LinkCheckCard url={url} a={al} onState={(no, busy) => setLink({ no, busy })} /></> : null}
        <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Business.image_or_video_optional", "IMAGE OR VIDEO (OPTIONAL)")}</Text>
        <MediaTray magic="ads" tray={tray} onError={m => show(m, 'err')} editable={false} />
        {ap.words ? <AdWordsFields w={words} set={setWords} taglines={ap.taglines} about={[title, body].filter(Boolean).join('. ')} /> : null}
        {ap.access ? <AccessFields w={words} set={setWords} video={video} media={tray.items.length > 0} /> : null}
        {wordsNo ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginBottom: 8 }]}>{wordsNo}</Text> : null}
        {ap.words || ap.links ? <AdPreview c={{ type: kind, placements: places, creative: { title: title.trim(), body: body.trim(), cta, url: url || (PROFILE_BUTTONS.includes(cta) ? 'profile' : ''), ...partsOf(wordsBody(words), { tagline: ap.words, access: false }) } }} /> : null}
        {leads ? <View style={{ marginTop: S.md }}><Text style={T.h3}>{$t("app.screens.Business.how_people_reach_you", "How people reach you")}</Text>
          {!forms ? null : <Segmented options={[{ key: 'chat', label: $t("app.screens.Business.message_us", "Message us") }, { key: 'form', label: $t("app.screens.Business.a_form", "A form") }]} value={enq.how} onChange={(how: any) => setEnq({ ...enq, how })} style={{ marginVertical: 8 }} />}
          {enq.how === 'chat' ? <Text style={T.small}>{$t("app.screens.Business.they_write_to_your_account", "They write to the account that owns this business, so they see that account’s name.")}</Text> : <>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{Object.entries(LEAD_WORDS).map(([k, l]) => <Chip key={k} label={l} active={enq.fields.includes(k)} onPress={() => setEnq({ ...enq, fields: enq.fields.includes(k) ? enq.fields.filter(x => x !== k) : [...enq.fields, k] })} />)}</View>
            <Field label={$t("app.screens.Business.your_privacy_policy_link", "Your privacy policy (https://)")} value={enq.privacyUrl} onChangeText={x => setEnq({ ...enq, privacyUrl: x.trim() })} autoCapitalize="none" maxLength={300} /></>}
          {enquiryProblem(enq, tray.items.map(i => i.file.kind)) ? <Text style={T.small}>{enquiryProblem(enq, tray.items.map(i => i.file.kind))}</Text> : null}
          {freeNo ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger }]}>{freeNo}</Text> : null}</View> : null}
      </>) : (
        <Card>
          <Row icon="bolt" title={name} sub={`${kind === 'sponsored_post' ? 'Boost a post' : kind === 'learn' ? `Learn Route: ${places2.find(l => l.id === lrId)?.name ?? ''}` : 'Promote my profile'} · ${goals.find(o => o[0] === objective)?.[1]}`} />
          <Row icon="users" title={$t("app.screens.Business.audience", "Audience")} sub={`${interests.length ? interests.join(', ') : 'Everyone in Glow'}${at && placed ? ` · ${km} km around ${at.label}` : 'cities' in where ? ` · ${(where.cities as string[]).join(', ')}` : ''}${adultsOnly ? ' · 18+' : ''}${more && whoLine(who, o!) ? ` · ${whoLine(who, o!)}` : ''}`} />
          <Row icon="image" title={$t("app.screens.Business.placements", "Placements")} sub={places.map(p => PLACES.find(x => x[0] === p)?.[1]).join(', ')} />
          {isFree ? <Row icon="gift" title={(giftId ? $t('app.ads.plain.gift_days', 'Gift from LoopVib over {n} days') : $t('app.ads.plain.free_days', 'Free ad over {n} days')).replace('{n}', String(days))} sub={$t('app.ads.plain.no_money', 'No money is taken')} /> : <Row icon="cash" title={`₹${num(Number(budget), 3)} over ${days} days`} sub={daily ? `Up to ₹${daily} a day` : 'No daily cap'} />}
          <Row icon="text" title={title} sub={body || '—'} />
        </Card>)}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: S.lg }}>
        {step > 0 ? <Btn kind="ghost" title={$t("app.screens.Business.back", "Back")} style={{ flex: 1 }} onPress={() => setStep(step - 1)} /> : null}
        {step < STEPS.length - 1 ? <Btn title={$t("app.screens.Business.next", "Next")} style={{ flex: 1 }} disabled={!ok} onPress={() => setStep(step + 1)} />
          : <><Btn kind="ghost" title={$t("app.screens.Business.save_draft", "Save draft")} style={{ flex: 1 }} disabled={busy} onPress={() => create(false)} /><Btn title={busy ? '…' : 'Submit'} style={{ flex: 1 }} disabled={busy} onPress={() => create(true)} /></>}
      </View>
    </Screen>{toast}</View>
  );
}

// ---------------- campaign detail / report ----------------
/** A part of the ad that was refused: why, and the same part again with other words or another picture. */
function FixPart({ p, onSent, onFail, change, keep }: { p: Part; onSent: () => void; onFail: () => void; /** opened by its owner, not because it was refused */ change?: boolean; /** the campaign isn't sent yet: only saved, it goes along with it */ keep?: boolean }) {
  const own = ['click_to_chat', 'lead_form'].includes(p.format);
  const [title, setTitle] = useState(p.title), [body, setBody] = useState(p.body), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null); const tray = useMediaTray(1);
  const send = async () => { if (busy || tray.isLocked()) return; setBusy(true); setErr(null); const release = tray.hold();
    try { const url = tray.items.length ? (await tray.uploadAll())[0] : undefined; await call('PUT', `/business/creatives/${p.id}`, partBody(p, title, body, url)); if (!keep) await call('POST', `/business/creatives/${p.id}/submit`); onSent(); }
    catch (e: any) { setErr(e.message); onFail(); } finally { release(); setBusy(false); } };
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{change ? $t('app.ads.versions.change_title', 'Change this version') : p.status === 'draft' ? own ? $t("app.screens.Business.part_not_sent", "The ad’s button hasn’t been sent yet") : $t('app.ads.versions.not_sent', 'This version hasn’t been sent yet') : own ? $t("app.screens.Business.part_not_approved", "The ad’s button wasn’t approved") : $t('app.ads.versions.not_approved', 'This version wasn’t approved')}</Text>{change && ['approved', 'pending'].includes(p.status) ? <Text style={[T.small, { marginBottom: S.sm }]}>{p.status === 'approved' ? $t('app.ads.versions.change_live', 'After a change it isn’t shown until our team has checked it again. To keep it running, make a copy and change the copy.') : $t('app.ads.versions.change_wait', 'It is being checked now. After a change it is sent again.')}</Text> : null}{p.reviewNote ? <Text style={T.small}>{p.reviewNote}</Text> : null}
    <Field label={$t("app.screens.Business.headline", "Headline")} value={title} onChangeText={setTitle} maxLength={80} /><RajiAdIdeas kind="headline" about={body || title} onPick={l => setTitle(l.slice(0, 80))} /><Field label={$t("app.screens.Business.text", "Text")} value={body} onChangeText={setBody} maxLength={200} multiline />
    {p.media.length === 1 ? <><Text style={T.small}>{$t("app.screens.Business.another_picture", "Another picture (optional)")}</Text><MediaTray magic="ads" tray={tray} onError={setErr} editable={false} /></> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <Btn small title={busy ? '…' : keep ? $t('app.ads.versions.save_change', 'Save') : p.status === 'draft' ? $t("app.screens.Business.submit_for_review", "Submit for review") : $t("app.screens.Business.send_again", "Send again")} disabled={busy || !title.trim()} onPress={send} style={{ marginTop: S.sm }} /></Card>;
}
/** The writer's own check before sending (features.adPreCheck, OFF): advice, it stops nobody. */
function AdCheck({ id }: { id: string }) {
  const on = useSwitch('adPreCheck'); const [d, setD] = useState<Check | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null); if (!on) return null;
  const go = async () => { if (busy) return; setBusy(true); setErr(null); try { setD(await call<Check>('GET', `/business/campaigns/${id}/check`)); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const name = { words: $t("app.screens.Business.check_words", "Words"), picture: $t("app.screens.Business.check_picture", "Picture"), link: $t("app.screens.Business.check_link", "Link") };
  return <Card style={{ marginTop: S.md }}><Text style={T.h3} accessibilityRole="header">{$t("app.screens.Business.check_title", "Check before you send")}</Text>
    {d ? d.items.map(i => <Row key={i.key} icon={i.level === 'ok' ? 'check' : 'flag'} title={`${name[i.key]}: ${i.level === 'ok' ? $t("app.screens.Business.check_ok", "fine") : i.level === 'look' ? $t("app.screens.Business.check_look", "look again") : $t("app.screens.Business.check_stop", "will get a no")}`} sub={i.say.join('\n') || undefined} />) : null}
    {d ? <Text style={T.small}>{$t("app.screens.Business.check_note", "This is advice. Our team still looks at every ad.")}</Text> : null}{err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
    <Btn small kind="ghost" title={busy ? '…' : d ? $t("app.screens.Business.check_again", "Check again") : $t("app.screens.Business.check_go", "Check my ad")} disabled={busy} onPress={go} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></Card>;
}
/** How the ad looks to people: Sponsored label + business/brand name + the creative (Vibe Reach §04 preview). */
function AdPreview({ c, parts = [] }: { c: any; parts?: Part[] }) {
  const wordsOn = useSwitch('adsTagline');   // ads 26 Dec G3: the words as people will see them
  // An easy ad keeps its words and picture in its own part, so that part is what people see.
  const own = c?.creative ?? {}, part = own.title || own.mediaUrl ? null : parts.find(p => ['image', 'text', 'click_to_chat'].includes(p.format) && p.status !== 'rejected');
  const pic: any = part?.media?.[0]; const cr = part ? { title: part.title, body: part.body, cta: part.cta, url: part.url || (part.format === 'click_to_chat' ? 'chat' : PROFILE_BUTTONS.includes(part.cta) ? 'profile' : ''), mediaUrl: pic?.kind === 'video' ? '' : pic?.view ?? pic?.url } : own; const m = isVideoUrl(cr.mediaUrl) ? '' : String(cr.mediaUrl ?? ''); const img = !m ? null : m.startsWith('/') ? useSession.getState().apiUrl + m : m;
  return (
    <Card style={{ marginTop: 12, padding: 0 }}>
      <Text style={[T.tiny, { padding: vsp(12), paddingBottom: vsp(4) }]}>{$t("app.screens.Business.preview_how_people_see_it", "PREVIEW · HOW PEOPLE SEE IT")}</Text>
      <View style={{ paddingHorizontal: vsp(12), paddingBottom: vsp(8) }}><Tag label={$t("app.screens.Business.sponsored", "SPONSORED")} /></View>
      {img ? <Image source={{ uri: img }} style={{ width: '100%', height: 180 }} resizeMode="cover" accessibilityIgnoresInvertColors accessibilityLabel={altOf(part ?? { creative: own })} /> : null}
      <View style={{ padding: vsp(12), gap: 4 }}>
        {cr.title ? <Text style={T.h3}>{cr.title}</Text> : <Text style={T.small}>{c?.type === 'sponsored_post' ? 'Your post is shown as it is, with the Sponsored label.' : 'Your profile card, with the Sponsored label.'}</Text>}
        {cr.body ? <Text style={T.small}>{cr.body}</Text> : null}
        {wordsOn ? <AdWordsLine w={wordsOf(part ?? { creative: own })} /> : null}
        {cr.url ? <View style={{ alignSelf: 'flex-start', marginTop: 6 }}><Tag label={cr.cta || 'Learn more'} /></View> : null}
        <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Business.shown_in", "Shown in:")} {(c?.placements ?? []).join(', ') || '—'}</Text>
      </View>
    </Card>
  );
}

export function BusinessCampaign({ route, navigation }: any) {
  const fl = useSwitch('finalLabels'); const hold = useAdOptions()?.on.hold === true; const id = route?.params?.id; const r = useLoad<any>(`/business/campaigns/${id}/report`); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  // R153: a message button or a form is reviewed as its own part. One still a draft would never run, so it is sent with the campaign.
  const parts = useLoad<{ creatives: Part[]; gap?: { from: number; until: number } | null }>(id ? `/business/campaigns/${id}/creatives` : null); const [refused, setRefused] = useState(false); const ap = useAdParts();
  const sendAll = async () => { const now = await call<{ creatives: Part[] }>('GET', `/business/campaigns/${id}/creatives`);
    try { for (const p of now.creatives) if (p.status === 'draft') await call('POST', `/business/creatives/${p.id}/submit`); } catch (e) { setRefused(true); parts.reload(); throw e; }
    await call('POST', `/business/campaigns/${id}/submit`); };
  const act = async (a: 'submit' | 'pause' | 'resume' | 'cancel') => { setBusy(true); try { await (a === 'submit' ? sendAll() : a === 'pause' ? call('POST', `/business/campaigns/${id}/pause`) : a === 'resume' ? call('POST', `/business/campaigns/${id}/resume`) : call('POST', `/business/campaigns/${id}/cancel`)); show(a === 'submit' ? 'Submitted for review' : a === 'pause' ? 'Paused' : a === 'resume' ? 'Resumed' : 'Cancelled'); r.reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const c = r.d; const run = hold && !!c?.state; const toSend = ['draft', 'changes', 'rejected'].includes(c?.status); const bill = useBill(id, toSend); const fixing = (p: Part) => p.status === 'rejected' || (p.status === 'draft' && (!toSend || refused)); const max = Math.max(1, ...((c?.byDay ?? []).map((d: any) => d.impressions)));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={c?.name ?? 'Campaign'} sub={c ? `${c.objective} · ${day(c.startAt)} – ${day(c.endAt)}` : ''} right={c && !(hold && c.state) ? <SayTag c={c} upper /> : undefined} />
      {r.err ? <LoadError msg={r.err.msg} onRetry={r.reload} /> : !c ? <SkeletonCard media={false} /> : (<>
        {route?.params?.note && c.status === 'draft' ? <Card style={{ marginBottom: S.md }}><Text accessibilityRole="alert" style={[T.body, { color: C.danger }]}>{$t("app.screens.Business.saved_not_sent", "Saved as a draft, not sent.")} {String(route.params.note)}</Text></Card> : null}
        {run ? <View style={{ marginTop: -S.md, marginBottom: S.md }}><AdRun c={c} can onChanged={x => r.setD((v: any) => ({ ...v, status: x?.status ?? v.status, endAt: x?.endAt ?? v.endAt, state: x?.state ?? v.state }))} /></View> : null}
        {c.reviewNote && !(run && c.state.key === 'stopped') ? <Card style={{ marginBottom: S.md }}><Row icon="flag" title={$t("app.screens.Business.review_note", "Review note")} sub={c.reviewNote} /></Card> : null}
        <FreeAdCard c={c} />{id ? <RenewBtn c={{ ...c, id }} onDone={() => { r.reload(); parts.reload(); }} /> : null}
        <StatStrip items={[{ label: 'Spent', value: inr(c.spent), money: true }, { label: 'Impressions', value: campaignCounts(c).impressions }, { label: 'Clicks', value: campaignCounts(c).clicks }]} />
        <StatStrip style={{ marginTop: 8 }} items={[{ label: fl && reachWord(c.status, c.closedBefore) ? `${$t("app.screens.Business.reach", "Reach")} · ${reachWord(c.status, c.closedBefore) === 'final' ? $t("app.ads.final", "Final") : $t("app.ads.estimated", "Estimated")}` : 'Reach', value: campaignCounts(c).reach }, { label: 'CTR', value: c.ctr != null ? `${(c.ctr * 100).toFixed(2)}%` : '—' }, { label: 'Left', value: inr(c.remaining), money: true }]} />
        {c.objective === 'word_link' && id ? <WordResults id={id} /> : null}
        {parts.err ? <LoadError msg={parts.err.msg} onRetry={parts.reload} style={{ marginTop: S.md }} /> : null}<AdPreview c={c} parts={parts.d?.creatives} />{toSend ? <AdCheck id={id} /> : null}
        <AdQrCard campaignId={id} status={c.status} parts={parts.d?.creatives ?? []} />
        {id ? <AdVersions c={{ id, status: c.status, startAt: c.startAt, endAt: c.endAt }} parts={parts.d?.creatives ?? []} gap={parts.d?.gap} dates={ap.dates} onDone={parts.reload} fix={(p, close) => fixing(p) ? null : <FixPart p={p} change keep={toSend} onFail={parts.reload} onSent={() => { show(toSend ? $t('app.ads.versions.saved', 'Saved') : $t("app.screens.Business.sent_again", "Sent again for review")); close(); }} />} /> : null}
        {['cancelled', 'completed'].includes(c.status) ? null : (parts.d?.creatives ?? []).filter(fixing).map(p => <FixPart key={p.id} p={p} onFail={parts.reload} onSent={() => { show($t("app.screens.Business.sent_again", "Sent again for review")); parts.reload(); }} />)}
        <Card style={{ marginTop: S.md }}>
          <Text style={T.h3}>{$t("app.screens.Business.by_day", "By day")}</Text>
          {!c.byDay?.length && c.impressions === null ? <Text style={T.small}>{$t("app.screens.Business.days_hidden", "Days with fewer than 50 people aren’t shown.")}</Text> : c.byDay?.length ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 4, height: 110, marginTop: 10 }}>{c.byDay.slice(-14).map((d: any) => (
            <View key={d.day} style={{ flex: 1, alignItems: 'center' }}><View style={{ width: '100%', maxWidth: 22, height: 6 + (90 * d.impressions) / max, borderRadius: 6, backgroundColor: C.violet }} /><Text style={{ fontSize: vfs(9), color: C.inkSoft }}>{String(d.day).slice(-2)}</Text></View>))}</View>
            : <Text style={T.small}>{$t("app.screens.Business.no_delivery_yet", "No delivery yet.")}</Text>}
          <Text style={[T.small, { marginTop: 8 }]}>{c.metricsNote}</Text>
        </Card>
        {id ? <CampaignLevels id={id} budget={c.budget} ended={['cancelled', 'completed'].includes(c.status)} /> : null}
        {id && ['approved', 'active', 'paused'].includes(c.status) ? <VersionsCard id={id} /> : null}
        {id ? <CampaignMore key={`${id}${c.status}`} c={c} navigation={navigation} onChanged={() => { r.reload(); parts.reload(); }} /> : null}{id ? <AdAsk c={{ id, pricing: c.pricing }} open={ap.help} /> : null}{id ? <CampaignNext cid={id} /> : null}{id ? <CampaignMarketing cid={id} /> : null}
        {toSend ? <BillCard b={bill} /> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
          {toSend ? <Btn small title={$t("app.screens.Business.submit_for_review", "Submit for review")} icon="send" disabled={busy || !bill.ready} onPress={() => act('submit')} /> : null}
          {!run && ['approved', 'active'].includes(c.status) ? <Btn small kind="ghost" title={$t("app.screens.Business.pause", "Pause")} icon="pause" disabled={busy} onPress={() => act('pause')} /> : null}
          {!run && c.status === 'paused' ? <Btn small title={$t("app.screens.Business.resume", "Resume")} icon="play" disabled={busy} onPress={() => act('resume')} /> : null}
          {!['cancelled', 'completed'].includes(c.status) ? <Btn small kind="danger" title={$t("app.screens.Business.cancel", "Cancel")} icon="close" disabled={busy} onPress={() => act('cancel')} /> : null}
        </View>
        <Text style={[T.small, { marginTop: 12 }]}>{$t("app.screens.Business.unspent_budget_stays_in_your_ad_wallet", "Unspent budget stays in your ad wallet.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}

// ---------------- billing & invoices ----------------
/** A 404 here means either "you have no business account yet" (the server says so) or "this server doesn't have the
 *  feature yet". Only the second is a server update; the first gets an honest empty state with a way to set one up. */
const noAccount = (e?: { status?: number; msg: string } | null) => !!e && e.status === 404 && /business account/i.test(e.msg);
function SetUpBusiness({ what, navigation }: { what: string; navigation: any }) {
  return <Card><Text style={T.h3}>{$t("app.screens.Business.no_business_account_yet", "No business account yet")}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Business.set_up_a_business_account_to_see", "Set up a business account to see")} {what}. It takes a minute; ads only ever appear in Glow.</Text>
    <Btn small title={$t("app.screens.Business.set_up_a_business_account", "Set up a business account")} icon="shop" style={{ marginTop: 10, alignSelf: 'flex-start' }} onPress={() => navigation.navigate('Business')} /></Card>;
}

/** One for each invoice, so a file that failed never speaks for another. */
function InvoicePdf({ i, show }: { i: { id: string; number: string }; show: (m: string, k?: 'ok' | 'err') => void }) {
  const files = useFiles(show);
  return <View style={{ marginTop: 8 }}><Btn small icon="download" title={$t('app.file.pdf', 'Download PDF')} disabled={files.busy} style={{ alignSelf: 'flex-start' }} onPress={() => files.get(`/business/invoices/${encodeURIComponent(i.id)}/pdf`, `loopvib-invoice-${i.number}.pdf`)} />{files.note}</View>;
}
export function BusinessBilling({ navigation }: any) {
  const topups = usePayShown('ad_topup'), papers = useSwitch('invoicePdf');      // off: it shows only to switch off what is on
  const b = useLoad<any>('/business/billing'); const inv = useLoad<any>('/business/invoices'); const { toast, show } = useToast(); const [f, setF] = useState<any>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (b.d && !f) setF({ gstin: b.d.gstin ?? '', stateCode: b.d.stateCode ?? '', spendLimitMonth: b.d.spendLimitMonth != null ? String(b.d.spendLimitMonth / 100) : '', rechargeOn: !!b.d.recharge?.on, rechargeBelow: String((b.d.recharge?.below ?? 0) / 100), rechargeAmount: String((b.d.recharge?.amount ?? 0) / 100) }); }, [b.d]);
  const save = async () => { setBusy(true); try { await call('PUT', '/business/billing', { gstin: f.gstin.trim(), stateCode: f.stateCode.trim(), spendLimitMonth: f.spendLimitMonth ? Math.round(Number(f.spendLimitMonth) * 100) : null, rechargeOn: f.rechargeOn, rechargeBelow: Math.round(Number(f.rechargeBelow || 0) * 100), rechargeAmount: Math.round(Number(f.rechargeAmount || 0) * 100) }); show('Billing saved'); b.reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const [open, setOpen] = useState<any>(null);
  const view = (id: string) => call<any>('GET', `/business/invoices/${id}`).then(setOpen).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Business.billing_invoices", "Billing & invoices")} />
      <View style={{ alignSelf: 'flex-start', marginTop: -6, marginBottom: S.md }}><SandboxBadge /></View>
      {noAccount(b.err) ? <SetUpBusiness what="billing" navigation={navigation} /> : b.err ? <LoadError msg={b.err.status === 404 ? 'Billing settings aren’t available right now.' : b.err.msg} onRetry={b.reload} /> : !b.d || !f ? <SkeletonCard media={false} /> : (<>
        <HowItWorks module="business" />
        <CHero label={$t('app.screens.Business.money_for_ads', 'Money for ads')} value={inr(b.d.wallet)} kpis={[{ label: 'Spendable', value: inr(b.d.spendable) }, { label: 'This month', value: inr(b.d.spentThisMonth) }]} />
        {b.d.creditLimit ? <Card style={{ marginTop: S.md }}><Row icon="cash" title={`Credit line ${inr(b.d.creditLimit)}`} sub={`Invoices due in ${b.d.creditTermsDays} days`} /></Card> : null}
        <Card style={{ marginTop: S.md }}>
          <Text style={T.h3}>{$t("app.screens.Business.tax_details", "Tax details")}</Text>
          <Field label={$t("app.screens.Business.gstin_for_a_tax_invoice", "GSTIN (for a tax invoice)")} value={f.gstin} onChangeText={v => setF({ ...f, gstin: v.toUpperCase() })} autoCapitalize="characters" maxLength={15} />
          <Field label={$t("app.screens.Business.state_code_2_digits", "State code (2 digits)")} value={f.stateCode} onChangeText={v => setF({ ...f, stateCode: v.replace(/\D/g, '').slice(0, 2) })} keyboardType="number-pad" />
          <Text style={[T.h3, { marginTop: 8 }]}>{$t("app.screens.Business.spend_controls", "Spend controls")}</Text>
          <Field label={$t("app.screens.Business.monthly_spend_limit_blank_none", "Monthly spend limit (₹, blank = none)")} value={f.spendLimitMonth} onChangeText={v => setF({ ...f, spendLimitMonth: v.replace(/[^0-9]/g, '') })} keyboardType="number-pad" />
          {topups || f.rechargeOn ? <Row icon="undo" title={$t("app.screens.Business.auto_recharge", "Auto-recharge")} sub={$t("app.screens.Business.top_up_automatically_when_the_wallet_run", "Top up automatically when the wallet runs low")} right={<Toggle value={f.rechargeOn} onChange={v => setF({ ...f, rechargeOn: v })} label={$t("app.screens.Business.auto_recharge", "Auto-recharge")} />} /> : null}
          {f.rechargeOn ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><View style={{ flex: 1 }}><Field label={$t("app.screens.Business.when_below", "When below (₹)")} value={f.rechargeBelow} onChangeText={v => setF({ ...f, rechargeBelow: v.replace(/[^0-9]/g, '') })} keyboardType="number-pad" /></View><View style={{ flex: 1 }}><Field label={$t("app.screens.Business.add", "Add (₹)")} value={f.rechargeAmount} onChangeText={v => setF({ ...f, rechargeAmount: v.replace(/[^0-9]/g, '') })} keyboardType="number-pad" /></View></View> : null}
          <Btn title={busy ? 'Saving…' : 'Save billing'} disabled={busy} onPress={save} />
        </Card>
      </>)}
      <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>{$t("app.screens.Business.invoices", "INVOICES")}</Text>
      <Card>
        {(inv.d?.invoices ?? []).map((i: any) => <Row key={i.id} icon="book" title={`${i.number} · ${i.month ?? i.fy}`} sub={`${inr(i.gross)}${i.tax ? ` incl. GST ${inr(i.tax)}` : ''}${i.taxInvoice ? ' · tax invoice' : ''}`} onPress={() => view(i.id)} />)}
        {inv.d && !(inv.d.invoices ?? []).length ? <Text style={T.small}>{$t("app.screens.Business.no_invoices_yet_they_re_issued_monthly_f", "No invoices yet — they’re issued monthly for what you spent.")}</Text> : null}
        {inv.err && noAccount(inv.err) ? <Text style={T.small}>{$t("app.screens.Business.invoices_after_setup", "Your invoices show here after you set up a business account.")}</Text> : null}
        {inv.err && !noAccount(inv.err) ? <Text style={T.small}>{inv.err.status === 404 ? 'Invoices aren’t available right now.' : inv.err.msg}</Text> : null}{inv.err && !noAccount(inv.err) && inv.err.status !== 404 ? <Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} icon="undo" style={{ alignSelf: 'flex-start', marginTop: 8 }} onPress={inv.reload} /> : null}
      </Card>
      {open ? <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{open.number}</Text>
        <Text style={T.small}>{open.seller?.legalName}{open.seller?.gstin ? ` · GSTIN ${open.seller.gstin}` : ''}</Text>
        <Text style={[T.small, { marginTop: 6 }]}>{sayWith($t('app.screens.Business.billed_to', "Billed to {x}"), open.buyer?.name)}{open.buyer?.gstin ? ` · GSTIN ${open.buyer.gstin}` : ''} · SAC {open.sac}</Text>
        <StatStrip style={{ marginTop: 8 }} items={[{ label: 'Taxable', value: inr(open.taxable) }, { label: open.igst ? 'IGST' : 'CGST + SGST', value: inr(open.igst || open.cgst + open.sgst) }, { label: 'Total', value: inr(open.gross), money: true }]} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
          <Btn small kind="ghost" title={$t("app.screens.Business.close", "Close")} onPress={() => setOpen(null)} /></View>{papers ? <InvoicePdf key={open.id} i={open} show={show} /> : null}
      </Card> : null}
      {papers && b.d ? <><Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>{$t('app.screens.Business.wallet_month', 'STATEMENT OF MY AD WALLET')}</Text>
        <Card><Text style={[T.small, { marginBottom: 8 }]}>{$t('app.screens.Business.wallet_month_note', 'What the month began with, every payment and every cost, and what was left.')}</Text>
          <MonthFiles path={(m, end) => `/business/billing/statement?month=${m}&fmt=${end}`} name="loopvib-ad-wallet" show={show} /></Card></> : null}
    </Screen>{toast}</View>
  );
}

// ---------------- leads ----------------
export function BusinessLeads({ navigation }: any) {
  const l = useLoad<any>('/business/leads'); const moLead = useMotion('both.new_lead');
  return (
    <Screen>
      <Fx on={moLead && !!l.d?.leads?.length} kind="pop" trigger={l.d?.leads?.length}><Header title={$t("app.screens.Business.leads", "Leads")} sub={l.d ? `Kept for ${l.d.retentionDays} days, then deleted` : ''} /></Fx>
      {!noAccount(l.err) ? <OutreachLeads /> : null}
      {noAccount(l.err) ? <SetUpBusiness what="leads" navigation={navigation} /> : l.err ? <LoadError msg={l.err.msg} onRetry={l.reload} /> : !l.d ? <SkeletonCard media={false} /> : !l.d.leads.length ? <Card><Text style={T.small}>{$t("app.screens.Business.no_leads_yet_add_a_lead_form_to_a_creati", "No leads yet. Add a lead form to a creative to collect them.")}</Text></Card> :
        l.d.leads.map((x: any) => <Card key={x.id} style={{ marginBottom: 8 }}><Text style={T.small}>{day(x.at)} · campaign {x.campaignId}</Text>{Object.entries(x.fields ?? {}).map(([k, v]) => <Text key={k} style={T.body}><Text style={{ fontWeight: '700', color: C.ink }}>{k}: </Text>{String(v)}</Text>)}<LeadChatBtn lid={x.id} /></Card>)}
      {l.d ? <FormGroups /> : null}{l.d ? <LeadPlusPart /> : null}
      <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Business.lead_details_are_stored_encrypted_every_", "Lead details are stored encrypted. Every time you open this list it’s recorded.")}</Text>
    </Screen>
  );
}

const make_st = () => StyleSheet.create({
  bar: { height: 6, borderRadius: 3, backgroundColor: C.track, marginVertical: 8, overflow: 'hidden' }, fill: { height: 6, backgroundColor: C.violet },
});
