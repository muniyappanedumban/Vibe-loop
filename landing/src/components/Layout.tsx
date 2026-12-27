import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { HelpAsk } from './HelpAsk';
import { Icon } from './Icon';
import { CtaLink, useSeo } from './ui';
import { config } from '../config';
import { track } from '../lib/analytics';
import { MADE_IN } from '../content/company';
import { THEMES, themesOf, type Theme, brandLine, markLang, pageWords, pathHidden, ringOn, sectionOff, siteLang, useSiteLook, word, type SiteLook } from '../lib/siteLook';
import { LangPicker } from './SiteExtras';
import { useAssistantWords } from '../lib/assistant';
import { useVisit } from '../lib/visit';
import { isMissing } from '../lib/missing';
import { NotFound } from '../pages/Legal';
/** R160: a link to a page staff have hidden is left out (the first part of its address names the page). */
const shows = (look: SiteLook | null) => (to: string) => !pathHidden(look, to);

type Frame = typeof import('./RingMenu');
/** The new look's menus (landingRing, OFF): fetched only while it is on; if they don't come, the present ones stay. */
function useFrame(on: boolean): Frame | null {
  const [frame, setFrame] = useState<Frame | null>(null);
  useEffect(() => { let live = true; if (on) import('./RingMenu').then(m => { if (live) setFrame(m); }).catch(() => undefined); return () => { live = false; }; }, [on]);
  return on ? frame : null;
}

const NAV = [
  { to: '/features', label: 'Features' },
  { to: '/creators', label: 'Creators' },
  { to: '/business', label: 'Business' },
  { to: '/safety', label: 'Safety' },
  { to: '/products', label: 'Our other apps' },
  { to: '/about', label: 'About' },
];
/** Pages that stand in none of the new look's menus: they keep their own line in the phone menu. */
const IN_NO_MENU = ['/features', '/products'];
const MENU_EXTRA = [
  { to: '/advertisers', label: 'Advertisers' },
  { to: '/help', label: 'Help' },
  { to: '/contact', label: 'Contact' },
  { to: '/privacy', label: 'Privacy' },
];

export function Brand() {
  const maker = brandLine(useSiteLook(), 'brand.maker');
  return (
    <Link to="/" className="brand">
      <img src="/loopvib-mark.svg" alt="" width={34} height={34} />
      <span>
        <span className="brand__name">Loop<b>Vib</b></span>
        <span className="visually-hidden"> home</span>
        {maker ? <span className="brand__maker">{maker}</span> : null}
      </span>
    </Link>
  );
}

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme | null>(null); const [allowed, setAllowed] = useState<Theme[]>(['light', 'dark']);
  useEffect(() => {
    const read = () => { const t = document.documentElement.dataset.theme; setTheme(THEMES.includes(t as Theme) ? t as Theme : 'light'); try { setAllowed(themesOf({ themes: JSON.parse(localStorage.getItem('vl-themes') || 'null') }).themes); } catch { /* keep light and dark */ } };
    read(); addEventListener('vl-theme', read); return () => removeEventListener('vl-theme', read);
  }, []);
  if (allowed.length < 2) return null;      // staff left one look: nothing to pick
  const at = allowed.indexOf(theme ?? 'light'); const next = allowed[(at + 1) % allowed.length];
  return (
    <button type="button" className="icon-btn theme-toggle" aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      onClick={() => { document.documentElement.dataset.theme = next; try { localStorage.setItem('vl-theme', next); } catch { /* ignore */ } setTheme(next); }}>
      <Icon name={next === 'light' ? 'sun' : next === 'dark' ? 'moon' : 'spark'} size={18} />
    </button>
  );
}

function Announcement({ look }: { look: SiteLook | null }) {
  const text = look?.banner?.text || config.announcement; const href = look?.banner ? look.banner.link : config.announcementHref;
  const key = 'vl-announce-dismissed:' + text;
  const [hidden, setHidden] = useState(true);
  useEffect(() => { try { setHidden(!text || localStorage.getItem(key) === '1'); } catch { setHidden(!text); } }, [text, key]);
  if (!text || hidden) return null;
  return (
    <div className="announce" role="region" aria-label="Announcement">
      <div className="container">
        <p>{text} {href && <a href={href}>Learn more</a>}</p>
        <button type="button" className="icon-btn" aria-label="Dismiss announcement" onClick={() => { try { localStorage.setItem(key, '1'); } catch { /* ignore */ } setHidden(true); }}>
          <Icon name="close" size={18} />
        </button>
      </div>
    </div>
  );
}

function MobileMenu({ look, frame, onClose, returnFocusTo }: { look: SiteLook | null; frame: Frame | null; onClose: () => void; returnFocusTo: React.RefObject<HTMLButtonElement | null> }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const focusables = () => Array.from(el.querySelectorAll<HTMLElement>('a[href], button:not([disabled])'));
    focusables()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); onClose(); return; }
      if (e.key !== 'Tab') return;
      const f = focusables(); if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKey);
    const toggle = returnFocusTo.current;
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prevOverflow; toggle?.focus(); };
  }, [onClose, returnFocusTo]);
  return (
    <div className="mobile-menu" id="mobile-menu" role="dialog" aria-modal="true" aria-label="Site menu" ref={ref}>
      <div className="container" style={{ display: 'flex', flexDirection: 'column', minHeight: '100%' }}>
        <div className="mobile-menu__top">
          <Brand />
          <div style={{ display: 'flex', gap: 'var(--s-2)' }}>
            <ThemeToggle />
            <button type="button" className="icon-btn" aria-label="Close menu" onClick={onClose}><Icon name="close" size={22} /></button>
          </div>
        </div>
        <nav aria-label="Mobile">
          <ul>{(frame ? [{ to: '/', label: 'Home' }, ...NAV.filter(n => IN_NO_MENU.includes(n.to))] : NAV).filter(n => shows(look)(n.to)).map(n => <li key={n.to}><NavLink to={n.to} end={n.to === '/'} onClick={onClose}>{word(look, n.label)}<Icon name="arrow" size={20} /></NavLink></li>)}</ul>
          {frame ? <frame.RingSheet look={look} onClose={onClose} /> : null}
          <ul className="mobile-menu__sub">{look?.live?.landingSearch === true ? <li><NavLink to="/find" onClick={onClose}>{word(look, 'Search')}</NavLink></li> : null}{MENU_EXTRA.filter(n => shows(look)(n.to) && (!frame || n.to === '/privacy')).map(n => <li key={n.to}><NavLink to={n.to} onClick={onClose}>{word(look, n.label)}</NavLink></li>)}{look?.header.map(l => <li key={l.link + l.text}><a href={l.link}>{l.text}</a></li>)}</ul>
        </nav>
        <div className="mobile-menu__actions">
          {shows(look)('/signup') && <CtaLink to="/signup" id="menu_get_started" variant="prism" className="btn--block">Join the loop</CtaLink>}
          {shows(look)('/login') && <CtaLink to="/login" id="menu_login" variant="secondary" className="btn--block">Log in</CtaLink>}
        </div>
      </div>
    </div>
  );
}

function Header({ look, frame }: { look: SiteLook | null; frame: Frame | null }) {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  const close = useCallback(() => setOpen(false), []);
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on(); window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);
  useEffect(() => {
    const mq = window.matchMedia(frame ? '(min-width: 1240px)' : '(min-width: 1024px)');
    const on = () => { if (mq.matches) setOpen(false); };
    mq.addEventListener('change', on); return () => mq.removeEventListener('change', on);
  }, [frame]);
  return (
    <header className="site-header" data-scrolled={scrolled}>
      <div className="container site-header__bar">
        <Brand />
        {frame ? <frame.RingNav look={look} /> : <nav className="nav" aria-label="Main">
          <ul>{NAV.filter(n => shows(look)(n.to)).map(n => <li key={n.to}><NavLink to={n.to}>{word(look, n.label)}</NavLink></li>)}{look?.header.map(l => <li key={l.link + l.text}><a href={l.link}>{l.text}</a></li>)}</ul>
        </nav>}
        <div className="header-actions">
          {look?.live?.landingSearch === true ? <Link to="/find" className="icon-btn" aria-label="Search" title="Search"><Icon name="search" size={20} /></Link> : null}{/* landingSearch (OFF) */}
          <ThemeToggle />
          {shows(look)('/login') && <CtaLink to="/login" id="header_login" variant="secondary" size="sm">Log in</CtaLink>}
          {shows(look)('/signup') && <CtaLink to="/signup" id="header_get_started" variant="prism" size="sm">Join the loop</CtaLink>}
        </div>
        <button ref={toggleRef} type="button" className="icon-btn menu-toggle" aria-expanded={open} aria-controls="mobile-menu" aria-label="Open menu" onClick={() => setOpen(true)}>
          <Icon name="menu" size={24} />
        </button>
      </div>
      {open && <MobileMenu look={look} frame={frame} onClose={close} returnFocusTo={toggleRef} />}
    </header>
  );
}

const FOOT = [
  { h: 'Product', links: [['/download', 'Download the app'], ['/features', 'All features'], ['/features/glow', 'Glow'], ['/features/hush', 'Hush'], ['/features/loops', 'Videos'], ['/features/hoods', 'Local groups'], ['/features/blinks', 'Stories'], ['/features/raji', 'RAJI'], ['/features/my-day', 'My Day']] },
  { h: 'For you', links: [['/creators', 'Creators'], ['/business', 'Business'], ['/advertisers', 'Advertisers'], ['/safety', 'Safety & privacy'], ['/features/wellbeing', 'Wellbeing']] },
  { h: 'Our other apps', links: [['/products/nxa-ride', 'NXA Ride'], ['/products/nxa-ride-partner', 'NXA Ride Partner'], ['/products', 'All our apps']] },
  { h: 'Company', links: [['/about', 'About LoopVib'], ['/help', 'Help'], ['/contact', 'Contact']] },
  { h: 'Legal', links: [['/privacy', 'Privacy'], ['/terms', 'Terms'], ['/house-rules', 'House rules'], ['/grievance', 'Grievance Officer'], ['/refund', 'Refunds & cancellation'], ['/shipping', 'Shipping & delivery'], ['/cookies', 'Cookies'], ['/delete-account', 'Delete your account'], ['/child-safety', 'Child safety standards'], ['/licences', 'Free software'], ['/contact', 'Contact']] },
];

/** Pages with a switch of their own (all OFF): in the footer only while the server says the switch is on, so a page that is on can be found. */
const OWN_SWITCH: [string, string, string][] = [['/compare', 'Why LoopVib', 'landingCompare'], ['/stories', 'Creator stories', 'landingStories'], ['/partners', 'Partner with us', 'landingPartners'], ['/press', 'Press kit', 'landingPress'],
  ['/accessibility', 'Accessibility', 'landingA11y'], ['/status', 'Is LoopVib working?', 'landingStatus'], ['/find', 'Search', 'landingSearch']];

type Fam = { play: string; ios: string; apps: { name: string; url: string }[] };
/** Owner 15 Dec: the store links and sister apps staff set in admin (App Family). Nothing from the server: the fixed list stays. */
function useFamily(): Fam | null {
  const [fam, setFam] = useState<Fam | null>(null);
  useEffect(() => {
    if (!config.apiBaseUrl) return;
    fetch(`${config.apiBaseUrl}/_site/apps.json`).then(r => (r.ok ? r.json() : null)).then((j: Fam | null) => {
      if (j && (j.apps?.length || j.play || j.ios)) setFam({ play: j.play || '', ios: j.ios || '', apps: (j.apps || []).filter(a => a.url?.startsWith('https://')) });
    }).catch(() => {});
  }, []);
  return fam;
}

function Footer({ look, frame }: { look: SiteLook | null; frame: Frame | null }) {
  const fam = useFamily(); const { pathname } = useLocation();
  // The new look's columns are the header's menus; our other apps and the legal pages stay as they are.
  const cols: { h: string; links: string[][] }[] = frame ? [...frame.menusFor(look).map(g => ({ h: g.title, links: [...(g.title === 'The app' ? [['/features', 'All features']] : []), ...g.links.map(l => [l.to, l.name])] })), ...FOOT.filter(c => ['Our other apps', 'Legal'].includes(c.h))] : FOOT;
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div className="footer-brand">
            <Brand />
            {brandLine(look, 'brand.tagline') ? <p><strong>{brandLine(look, 'brand.tagline')}</strong></p> : null}
            <p>LoopVib is crafted in Dharmapuri, Tamil Nadu. Share in Glow, talk privately in Hush, and find your people in local groups.</p>
          </div>
          {cols.filter(col => !(col.h === 'Our other apps' && sectionOff(look, 'otherApps'))).map(col => col.h === 'Our other apps' && fam ? { ...col, links: [...fam.apps.map(a => [a.url, a.name] as [string, string]), ...(fam.play ? [[fam.play, 'Get LoopVib for Android'] as [string, string]] : []), ...(fam.ios ? [[fam.ios, 'Get LoopVib for iPhone'] as [string, string]] : []), ['/products', 'All our apps']] } : col).map(col => ({ ...col, links: [...col.links, ...(col.h === 'For you' && look?.enterprise ? [['/enterprise', 'Enterprise']] : []), ...(col.h === 'Company' ? OWN_SWITCH.filter(x => look?.live?.[x[2]] === true).map(x => [x[0], x[1]]) : [])].filter(([to]) => shows(look)(to)) })).filter(col => col.links.length).map(col => (
            <nav key={col.h} aria-label={word(look, col.h)}>
              <h2>{word(look, col.h)}</h2>
              <ul>{col.links.map(([to, label]) => <li key={to}>{to.startsWith('https://') ? <a href={to} rel="noopener">{word(look, label)}</a> : <Link to={to}>{word(look, label)}</Link>}</li>)}</ul>
            </nav>
          ))}
        </div>
        {look?.footer.length ? <nav className="footer-more" aria-label="More links">{look.footer.map(l => <a key={l.link + l.text} href={l.link}>{l.text}</a>)}</nav> : null}
        {look?.note ? <p className="footer-more">{look.note}</p> : null}
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} LoopVib.{brandLine(look, 'brand.maker') ? ` ${brandLine(look, 'brand.maker')}.` : ''}</span>
          <span>{MADE_IN}</span>
          {pathname !== '/' ? <LangPicker look={look} /> : null}{/* landingLanguages (OFF): every page; the home page has its own */}
        </div>
      </div>
    </footer>
  );
}

/** Scroll-reveal: content below the fold fades and rises into view. Applied only by JS (so content is never
 *  hidden without it) and skipped entirely when the visitor prefers reduced motion. */
const REVEAL = 'main .section-head, main .card, main .steps li, main .principles li, main .chapters li, main .shot-grid figure, main .org__fact, main .org__prod, main .spot__media, main .spot > div:not(.spot__media), main .cta-band, main .faq, main .timeline li, main .mission, main .pg';
function useReveal(pathname: string) {
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver(entries => entries.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
    }), { rootMargin: '0px 0px -6% 0px' });
    const seen = new Map<Element, number>();
    document.querySelectorAll<HTMLElement>(REVEAL).forEach(el => {
      if (el.getBoundingClientRect().top < window.innerHeight) return; // already on screen: never hide it
      const parent = el.parentElement!; const i = seen.get(parent) ?? 0; seen.set(parent, i + 1);
      el.style.setProperty('--reveal-delay', `${Math.min(i, 5) * 70}ms`);
      el.classList.add('reveal'); io.observe(el);
    });
    return () => io.disconnect();
  }, [pathname]);
}

export function Layout() {
  const { pathname, hash } = useLocation();
  const look = useSiteLook(); const frame = useFrame(ringOn(look));
  useSeo(isMissing(pathname) ? '/__not-found__' : undefined);
  useVisit(pathname);       // page-open total for the admin; counted only while its switch is on
  useAssistantWords();      // the assistant's name and line from the admin, wherever a page prints them
  useEffect(() => {   // after useSeo: staff's words for this page, and "hide from search". The server writes the same into the page it sends (server/index.mjs)
    if (!look) return; const set = (sel: string, v: string) => document.head.querySelector(sel)?.setAttribute('content', v);
    document.getElementById('first-look')?.remove();      // the server's line that hid parts until now
    const w = pageWords(look, pathname);
    if (w?.title) { document.title = w.title; set('meta[property="og:title"]', w.title); }
    if (w?.description) { set('meta[name="description"]', w.description); set('meta[property="og:description"]', w.description); }
    if (look.hideFromSearch || w?.hide) set('meta[name="robots"]', 'noindex,follow');
  }, [look, pathname]);
  useEffect(() => {      // landingLanguages: the page stays English for screen readers, and only the parts that are in the picked language say so (also parts that come later)
    if (!look || siteLang(look) === 'en') return;
    let f = 0; const run = () => { cancelAnimationFrame(f); f = requestAnimationFrame(() => markLang(document.body, look)); };
    run(); const o = new MutationObserver(run); o.observe(document.body, { childList: true, subtree: true, characterData: true });
    return () => { cancelAnimationFrame(f); o.disconnect(); };
  }, [look, pathname]);
  useEffect(() => { track({ name: 'page_view', path: pathname }); }, [pathname]);
  useEffect(() => {
    // Jump to #section links (e.g. /about#nxa); otherwise start each page at the top.
    const el = hash ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
    if (el) el.scrollIntoView(); else window.scrollTo(0, 0);
  }, [pathname, hash]);
  useReveal(pathname);
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <Announcement look={look} />
      <Header look={look} frame={frame} />
      <main id="main" tabIndex={-1}>
        {isMissing(pathname) ? <NotFound /> : <Outlet />}
      </main>
      <Footer look={look} frame={frame} />
      <HelpAsk />
    </>
  );
}
