import { AskRajiPage, useAskRaji } from './askRaji';
import { applyButtons } from './buttonsOff';
import { payShown } from './payShown';
import { AdsPlanPage, needsPlan, useAdsPlan } from './adsPlan';
import { applySkyline } from './skyline';   // R190: the Skyline look while features.skyline is ON
import { Suspense, lazy, useEffect, useState } from 'react';
import { advertiserId } from './shortId';
import { autosaveOn, dropDrafts } from './draftModel';
import { Keeping } from './kept';
import { Icon } from './icons';
import { api, getToken, rupees, setToken, type Advertiser } from './api';
import { pageOn, PAGE_KEYS } from './roleMenu';
import { companyOn, requestOn, type Me as CompanyMe } from './companyModel';
import { plannerOn } from './planModel';
import { useRoute } from './router';
import { mayOpen } from './roleMenu';
import { SiteBanner, SiteFooter, SiteLangPick, SiteMaker, SiteMenu, useSiteLook } from './siteLook';
import { navKey, pickedLang, sayWeb } from './siteLookModel';
import { adLibraryOn, measureOn } from './measureModel';
import { portalOn } from './portalModel';
import { aiOn } from './aiModel';
import { applyMotion, browserEnv, watchScroll } from './motion/runtime';
import { applyEffects, type Def as EffectDef } from './effects';   // effects engine (effectsEngine OFF): only the places admin assigned
import { learnOn } from './learnModel';
import { looksOn } from './looksModel';
import { useAppliedLook } from './looks';
import { magicOn } from './magicModel';
import { same } from './sameModel';
import { advertiserTypeOn, showSeal, studioCreativesOn, trustcheckOn } from './trustModel';
import { TrustcheckPage, TrustedSeal, type TrustAccount } from './trust';
import { adsManagerOff, offAnswer } from './configHooks';
import { ErrorBox, Loading, useLoad, setAlertLogo } from './ui';
import { PageGuard } from './PageGuard';
import { Developers, DevShell } from './devPage';
import { devOn, devPart, onDevSite } from './devModel';
import { grouped, type Item } from './navGroups';
import { fiveParts, simpleOn } from './simpleModel';
import { ModePick } from './looks';
import { AccountSwitcher, Analytics, Compose, HushLanding, Installs, OrgPage, Preview, forgetCurrent, rememberCurrent } from './extra';
import {
  BillingPage, CampaignDetail, CampaignDuplicate, CampaignEdit, CampaignWizard, Campaigns, Dashboard, InvoiceDetail, Invoices, Leads, Library, Onboard, PaymentResult, Profile, Settings, SignIn, Support, isNoAccount,
} from './pages';
// Speed (vl9, 21 Dec): pages load when opened.
/* Pages one opens now and then come when they are opened (U23), so signing in loads less. */
const Planner = lazy(() => import('./Planner').then(m => ({ default: m.Planner })));
const Company = lazy(() => import('./company').then(m => ({ default: m.Company })));
const CompanyRequest = lazy(() => import('./company').then(m => ({ default: m.CompanyRequest })));
const Learn = lazy(() => import('./learn').then(m => ({ default: m.Learn })));
const Audiences = lazy(() => import('./reach').then(m => ({ default: m.Audiences })));
const CreateHub = lazy(() => import('./reach').then(m => ({ default: m.CreateHub })));
const LeadForms = lazy(() => import('./reach').then(m => ({ default: m.LeadForms })));
const SupportMail = lazy(() => import('./supportMail').then(m => ({ default: m.SupportMail })));
const Levels = lazy(() => import('./levels').then(m => ({ default: m.Levels })));
import { Grievance } from './grievance';
const FestivalPlanner = lazy(() => import('./adTools').then(m => ({ default: m.FestivalPlanner })));
const OfferMaker = lazy(() => import('./adTools').then(m => ({ default: m.OfferMaker })));
const AdLibrary = lazy(() => import('./measure').then(m => ({ default: m.AdLibrary })));
const Measure = lazy(() => import('./measure').then(m => ({ default: m.Measure })));
const AdPictures = lazy(() => import('./adPictures').then(m => ({ default: m.AdPictures })));
const AbTests = lazy(() => import('./portal').then(m => ({ default: m.AbTests })));
const PolicyCentre = lazy(() => import('./portal').then(m => ({ default: m.PolicyCentre })));
const TicketView = lazy(() => import('./support').then(m => ({ default: m.TicketView })));
const AiInsights = lazy(() => import('./ai').then(m => ({ default: m.AiInsights })));
const Logo = lazy(() => import('./brand').then(m => ({ default: m.Logo })));
const SiteCheck = lazy(() => import('./SiteCheck').then(m => ({ default: m.SiteCheck })));
const MyWeek = lazy(() => import('./same').then(m => ({ default: m.MyWeek })));
const Notices = lazy(() => import('./same').then(m => ({ default: m.Notices })));
const EasyAd = lazy(() => import('./shop').then(m => ({ default: m.EasyAd })));
import { WebPromo } from './webPromo';
import { StatusPage } from './statusPage';
import { remember, remembered } from './statusModel';

// Vibe Reach spec §05 navigation (owner 28 Nov); secondary pages are linked under 'More'.
const NAV = [['/', 'Overview'], ['/campaigns', 'Campaigns'], ['/create', 'Create'], ['/library', 'Creatives'], ['/audiences', 'Audiences'], ['/leads', 'Leads'], ['/analytics', 'Reports'], ['/billing', 'Billing'], ['/team', 'Team'], ['/settings', 'Settings'], ['/support', 'Helpdesk']] as const;
const MORE = [['/forms', 'Lead forms'], ['/installs', 'App installs'], ['/compose', 'Post to Glow'], ['/invoices', 'Invoices'], ['/profile', 'Business profile']] as const;

const KNOWN_OFF = ['ad-pictures', 'forms', 'plan', 'status', 'policy', 'ad-library', 'learn', 'planner', 'ab-tests', 'measure', 'ai', 'trustcheck', 'team', 'leads', 'library', 'create', 'company', 'enterprise', 'developers', 'website-check', 'raji', 'notifications', 'week'];
export default function App() {
  const [tok, setTok] = useState(getToken);
  useEffect(() => { const f = () => setTok(getToken()); addEventListener('vl-auth', f); return () => removeEventListener('vl-auth', f); }, []);
  const route = useRoute();
  useEffect(() => { watchScroll(); api<Parameters<typeof applyMotion>[0] & NonNullable<Parameters<typeof applySkyline>[0]>>('/app-config').then(c => { applyButtons(c as Parameters<typeof applyButtons>[0]); return c; }).then(c => { void applyEffects(c, ids => api<{ defs: Record<string, EffectDef> }>(`/effects/defs?ids=${encodeURIComponent(ids.join(','))}`).then(r => r.defs), browserEnv()); return c; }).then(c => { applyMotion(c); applySkyline(c); }).catch(() => undefined); }, [tok]);   // R72: motions the admin switched on (all OFF by default)
  const boot = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  useEffect(() => { remember(boot.data?.features, localStorage); }, [boot.data]);      // statusPage (OFF): kept for the moment the server can't be asked
  if (route === '/status' && !boot.loading && (boot.data ? boot.data.features?.statusPage === true : remembered(localStorage))) return <main id="main"><StatusPage /></main>;
  if (route.startsWith('/hush') && !boot.loading && pageOn(boot.data?.features, 'adworks.hushLanding')) return <HushLanding />;   // separate Hush business landing (no ads)
  return tok ? <Workspace key={tok} /> : <><SignIn /><div className="page narrow"><Grievance signedOut /></div><div className="page narrow"><ModePick cfg={boot.data} /></div><div className="page narrow"><WebPromo place="signin" /></div></>;   // r.3(2): also for people with no account
}

function Workspace() {
  const route = useRoute();
  const acc = useLoad(() => api<Advertiser>('/business/account'), []);
  const [menu, setMenu] = useState(false);
  const signOut = () => { dropDrafts(localStorage); forgetCurrent(); api('/auth/logout', { method: 'POST' }).catch(() => undefined).finally(() => setToken(null)); };
  const me = useLoad(() => api<{ handle: string; name: string; shortId?: string }>('/me').then(u => { rememberCurrent(u.handle, u.name); return u; }), []);
  const seg = route.split('/').filter(Boolean);
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  const f = cfg.data?.features;      // vibeloop7's audit: each released page has its own switch (pageOn: ON unless the server says false)
  const learn = learnOn(cfg.data?.features), measure = measureOn(cfg.data?.features), adLib = adLibraryOn(cfg.data?.features), abTests = portalOn(cfg.data?.features, 'abTests'), planner = plannerOn(cfg.data?.features), appeals = portalOn(cfg.data?.features, 'appeals');
  const looks = looksOn(cfg.data?.features); useAppliedLook(looks);   // R114: off by default; the standard look is untouched
  const trust = trustcheckOn(cfg.data?.features), advType = advertiserTypeOn(cfg.data?.features), studio = studioCreativesOn(cfg.data?.features);   // R132: all off by default
  const forms = cfg.data?.features?.leadForms === true;   // R151: no menu item that opens a switched-off page
  const ai = aiOn(cfg.data?.features);   // R71: the AI section is shown only while the admin has it on   // R54 O: shown only while the admin has switched it on

  const rajiHelp = useAskRaji(f);
  const entOn = companyOn(cfg.data?.features); const ent = useLoad(() => entOn ? api<CompanyMe>('/ent/me').catch(() => null) : Promise.resolve(null), [entOn]);      // LoopVib for Enterprise (OFF): null = no company panel for this person
  const plan = useAdsPlan(f?.adsManagerPlan === true && !!acc.data);      // Ads Manager by plan (OFF)
  const limited = !!ent.data?.scope;      // sees part of a company: the whole-business pages are closed to them, the company page is their home

  let body;
  setAlertLogo(cfg.data?.features?.notifyLook === true);   // owner GO 15 Dec: LoopVib logo on alerts (OFF)
  const offByVibeLoop = adsManagerOff(cfg.data?.features) || offAnswer(acc.error);   // R67 part 1: one clean page, server enforces too
  if (offByVibeLoop && seg[0] === 'invoices') body = seg[1] ? <InvoiceDetail id={seg[1]} /> : <Invoices />;
  else if (offByVibeLoop && seg[0] === 'support') body = seg[1] ? <TicketView key={seg[1]} id={decodeURIComponent(seg[1])} /> : <Support />;   // tickets stay reachable too   // R67: switching off never hides billing records
  else if (offByVibeLoop) body = <section className="page narrow"><h1>Ads Manager is turned off</h1><p className="muted">LoopVib has switched the Ads Manager off for now. Your campaigns, wallet and invoices are kept. Questions: <SupportMail /></p>{acc.data ? <p>Ad wallet: <b>{rupees(acc.data.wallet)}</b></p> : null}<p className="row"><a className="btn" href="#/invoices">See your invoices</a><a className="btn" href="#/support">Help &amp; support</a></p></section>;
  else if (seg[0] === 'company' && entOn) body = ent.data ? <Company me={ent.data} part={seg[1]} /> : ent.loading ? <Loading rows={4} label="Loading your company" /> : <CompanyRequest f={f} />;
  else if (seg[0] === 'enterprise' && requestOn(f)) body = <CompanyRequest f={f} />;
  else if (ent.data && acc.error && !isNoAccount(acc.error)) body = <Company me={ent.data} part={seg[0] === 'company' ? seg[1] : undefined} />;
  else if (acc.error && isNoAccount(acc.error)) body = <Onboard done={acc.reload} />;
  else if (acc.error) body = <ErrorBox error={acc.error} retry={acc.reload} />;
  else if (!acc.data) body = <Loading rows={4} label="Loading your business account" />;
  else {
    const adv = acc.data;
    if (!mayOpen(adv.can, route)) body = <section className="page narrow"><h1>Your role doesn’t include this</h1><p className="muted">Ask the owner of {adv.businessName} if you need it. <a href="#/team">See your role</a></p></section>;
    else if (f?.adsManagerPlan === true && (seg[0] === 'plan' || needsPlan(plan.data, seg))) body = <AdsPlanPage q={plan} pay={payShown(cfg.data, 'subscription')} />;
    else if (seg[0] === 'campaigns' && seg[1] && seg[2] === 'preview') body = <Preview id={seg[1]} />;
    else if (seg[0] === 'compose' && pageOn(f, 'adworks.compose')) body = <Compose />;
    else if (seg[0] === 'create' && pageOn(f, 'adworks.newCampaigns')) body = <CreateHub adv={adv} forms={forms} />;
    else if (seg[0] === 'audiences' && pageOn(f, 'adworks.audiences')) body = <Audiences />;
    else if (seg[0] === 'forms' && forms) body = <LeadForms ideas={f?.rajiFormIdeas === true} />;
    else if (seg[0] === 'analytics') body = <Analytics />;
    else if (seg[0] === 'installs' && pageOn(f, 'adworks.installs')) body = <Installs />;
    else if (seg[0] === 'team' && pageOn(f, 'adworks.team')) body = <OrgPage />;
    else if (seg[0] === 'offer') body = <OfferMaker />;      // owner 16 Dec: their own switches (adsOffer, adsFestival)
    else if (seg[0] === 'ad-pictures' && f?.adPictures === true) body = <AdPictures />;
    else if (seg[0] === 'festivals') body = <FestivalPlanner />;
    else if (seg[0] === 'easy') body = <EasyAd adv={adv} />;      // small-shop ads: its own switch (adsEasy)
    else if (seg[0] === 'campaigns' && seg[1] === 'new') body = <CampaignWizard adv={adv} />;
    else if (seg[0] === 'campaigns' && seg[1] && seg[2] === 'edit') body = <CampaignEdit id={seg[1]} adv={adv} />;
    else if (seg[0] === 'campaigns' && seg[1] && seg[2] === 'duplicate') body = <CampaignDuplicate id={seg[1]} adv={adv} />;
    else if (seg[0] === 'campaigns' && seg[2] === 'groups') body = <Levels key={seg[1]} id={seg[1]} adv={adv} />;
    else if (seg[0] === 'campaigns' && seg[1]) body = <CampaignDetail id={seg[1]} />;
    else if (seg[0] === 'campaigns') body = <Campaigns adv={adv} />;
    else if (seg[0] === 'leads' && pageOn(f, 'adworks.leadsInbox')) body = <Leads />;
    else if (seg[0] === 'library' && pageOn(f, 'adworks.creativeLibrary')) body = <Library studio={studio} magic={magicOn(f)} />;
    else if (seg[0] === 'billing' && seg[1] === 'result') body = <PaymentResult adv={adv} refresh={acc.reload} />;
    else if (seg[0] === 'billing') body = <BillingPage adv={adv} refresh={acc.reload} />;
    else if (seg[0] === 'invoices' && seg[1]) body = <InvoiceDetail id={seg[1]} />;
    else if (seg[0] === 'invoices') body = <Invoices />;
    else if (seg[0] === 'profile') body = <Profile adv={adv} advId={advertiserId(cfg.data?.features, me.data?.shortId)} />;
    else if (seg[0] === 'settings') body = <Settings signOut={signOut} looks={looks} />;
    else if (seg[0] === 'support' && seg[1]) body = <TicketView key={seg[1]} id={decodeURIComponent(seg[1])} />;
    else if (seg[0] === 'support') body = <Support />;
    else if (seg[0] === 'notifications' && same(f)) body = <Notices />;
    else if (seg[0] === 'week' && same(f, 'bizWeek')) body = <MyWeek />;
    else if (seg[0] === 'website-check' && f?.siteCheck === true) body = <SiteCheck />;
    else if (seg[0] === 'trustcheck' && (trust || advType)) body = <TrustcheckPage showType={advType} account={adv as TrustAccount} pay={payShown(cfg.data, 'service')} />;
    else if (seg[0] === 'raji' && rajiHelp) body = <AskRajiPage f={f} />;      // REST_23 S (rji + rjiSupport, OFF)
    else if (seg[0] === 'ai' && ai) body = <AiInsights />;
    else if (seg[0] === 'measure' && measure) body = <Measure />;
    else if (seg[0] === 'ab-tests' && abTests) body = <AbTests />;
    else if (seg[0] === 'planner' && planner) body = <Planner />;      // L1044 (adworks.planner, OFF)
    else if (seg[0] === 'policy' && appeals) body = <PolicyCentre />;
    else if (seg[0] === 'ad-library' && adLib) body = <AdLibrary />;
    else if (seg[0] === 'learn' && learn) body = <Learn slug={seg[1] ? decodeURIComponent(seg[1]) : undefined} />;
    // SKYLINE_ON_CHECK #16: a known page whose switch is off says so, instead of quietly showing Overview under its address
    else if (KNOWN_OFF.includes(seg[0] ?? '')) body = <section className="page narrow"><h1>This page is turned off</h1><p className="muted">LoopVib has switched this part of the Ads Manager off for now.</p><p><a className="btn" href="#/">Go to Overview</a></p></section>;
    else body = <><Dashboard adv={adv} /><div className="page"><WebPromo place="adsmgr" /></div></>;
  }
  const site = useSiteLook();   // C/79
  const lang = f?.webLanguages === true ? pickedLang(site, localStorage) : 'en';   // webLanguages (OFF): staff-typed words only
  useEffect(() => { if (lang !== 'en') document.documentElement.lang = lang; }, [lang]);
  body = <Keeping.Provider value={autosaveOn(cfg.data?.features) ? me.data?.handle ?? null : null}><SiteBanner look={site} /><PageGuard at={route}><Suspense fallback={<Loading rows={4} label="Loading" />}>{body}</Suspense></PageGuard><SiteFooter look={site} /></Keeping.Provider>;
  // owner 15 Dec, point 67: the developer website has its own frame, so it also opens while the Ads Manager is switched off (bizApi, OFF)
  if (onDevSite(route, location.hostname) && (cfg.loading || devOn(f))) return <DevShell cfg={cfg.data} part={devPart(route, f)} f={f} business={acc.data?.businessName} signOut={signOut}>
    {cfg.loading ? <Loading rows={4} label="Loading your business account" /> : acc.data && mayOpen(acc.data.can, '/developers') ? <Developers key={devPart(route, f)} adv={acc.data} f={f} part={devPart(route, f)} /> : body}<Grievance /></DevShell>;
  const active = '/' + (seg[0] ?? '');
  return (
    <div className="shell">
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <button className="btn btn--icon menu-btn" aria-expanded={menu} aria-controls="nav" onClick={() => setMenu(!menu)} aria-label="Menu"><Icon name="menu" size={20} /></button>
        <span className="brand"><Logo /><span>LoopVib <b>Ads Manager</b><SiteMaker look={site} /></span></span>
        <span className="grow" />
        {acc.data && <span className="muted small biz">{acc.data.businessName}{(() => { const id = advertiserId(cfg.data?.features, me.data?.shortId); return id ? <> · <span className="mono" aria-label={`Advertiser ID ${id.split('').join(' ')}`}>ID {id}</span></> : null; })()}{showSeal(cfg.data?.features, (acc.data as TrustAccount).trustedBusiness) && <> <TrustedSeal /></>}</span>}
        {me.data && <span className="top-switch"><AccountSwitcher current={me.data.handle} /></span>}
        <ModePick cfg={cfg.data} />
        {f?.webLanguages === true ? <SiteLangPick look={site} lang={lang} /> : null}
        <button className="btn btn--link" onClick={signOut}>{sayWeb(site, lang, 'web.signOut', 'Sign out')}</button>
      </header>
      <nav id="nav" className={`side${menu ? ' open' : ''}`} aria-label="Ads Manager">
        {ent.data && <a href="#/company" aria-current={active === '/company' ? 'page' : undefined} onClick={() => setMenu(false)}>Company</a>}
        {!limited && (simpleOn(f) ? fiveParts : grouped)(([...NAV, ...(trust || advType ? [['/trustcheck', 'Trustcheck'] as const] : []), ...(rajiHelp ? [['/raji', 'Ask RAJI'] as const] : []), ...(ai ? [['/ai', 'Ad suggestions'] as const] : []), ...(f?.adsManagerPlan === true && (payShown(cfg.data, 'subscription') || (plan.data?.why === 'plan' && plan.data.open)) ? [['/plan', 'Plan'] as const] : []), ...(same(f, 'bizWeek') ? [['/week', 'My week'] as const] : []), ...(same(f) ? [['/notifications', 'Notifications'] as const] : []), ...(f?.siteCheck === true ? [['/website-check', 'Check my website'] as const] : []), ...(f?.adPictures === true ? [['/ad-pictures', 'Ad pictures'] as const] : []), ...(devOn(f) ? [['/developers', 'Developers'] as const] : []), ...(measure ? [['/measure', 'Website tracking'] as const] : []), ...(abTests ? [['/ab-tests', 'A/B tests'] as const] : []), ...(planner ? [['/planner', 'Planner'] as const] : []), ...(appeals ? [['/policy', 'Ad policy'] as const] : []), ...(adLib ? [['/ad-library', 'Ad Library'] as const] : []), ...(learn ? [['/learn', 'Learn'] as const] : []), ...MORE.filter(([p]) => forms || p !== '/forms')] as Item[]).filter(([p]) => (!PAGE_KEYS[p] || pageOn(f, PAGE_KEYS[p])) && mayOpen(acc.data?.can, p))).map(([name, xs]) => {
          const links = xs.map(([p, l]) => <a key={p} href={`#${p}`} aria-current={active === p ? 'page' : undefined} onClick={() => setMenu(false)}>{sayWeb(site, lang, navKey(p), l)}</a>);
          if (simpleOn(f)) return xs.length === 1 ? <div key={name}>{links}</div> : <details key={`${name}${xs.some(x => x[0] === active)}`} className="side__fold" open={xs.some(x => x[0] === active)}><summary>{name}</summary>{links}</details>;
          return <div key={name} className="side__group" role={name ? 'group' : undefined} aria-label={name || undefined}>{name ? <span className="side__name" aria-hidden="true">{name}</span> : null}{links}</div>; })}
        {me.data && <div className="nav-switch"><ModePick cfg={cfg.data} /><AccountSwitcher current={me.data.handle} /></div>}   {/* phones: the business switch lives in the menu (vibeloop3 360 check) */}
        <SiteMenu look={site} />
      </nav>
      <main id="main" tabIndex={-1}>{body}<Grievance /></main>
    </div>
  );
}
