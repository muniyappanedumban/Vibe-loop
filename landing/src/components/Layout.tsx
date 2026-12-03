import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Icon } from './Icon';
import { CtaLink, useSeo } from './ui';
import { config } from '../config';
import { track } from '../lib/analytics';

const NAV = [
  { to: '/features', label: 'Features' },
  { to: '/creators', label: 'Creators' },
  { to: '/business', label: 'Business' },
  { to: '/safety', label: 'Safety' },
  { to: '/products', label: 'Dendo apps' },
  { to: '/about', label: 'About' },
];
const MENU_EXTRA = [
  { to: '/advertisers', label: 'Advertisers' },
  { to: '/help', label: 'Help' },
  { to: '/contact', label: 'Contact' },
  { to: '/privacy', label: 'Privacy' },
];

export function Brand({ compact }: { compact?: boolean }) {
  return (
    <Link to="/" className="brand">
      <img src="/vibeloop-mark.svg" alt="" width={34} height={34} />
      <span>
        <span className="brand__name">Vibe<b>Loop</b></span>
        {!compact && <>{' '}<span className="brand__by">by Dendo</span></>}
        <span className="visually-hidden"> home</span>
      </span>
    </Link>
  );
}

function ThemeToggle() {
  const [theme, setTheme] = useState<'light' | 'dark' | null>(null);
  useEffect(() => { setTheme(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'); }, []);
  const next = theme === 'dark' ? 'light' : 'dark';
  return (
    <button type="button" className="icon-btn theme-toggle" aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      onClick={() => { document.documentElement.dataset.theme = next; try { localStorage.setItem('vl-theme', next); } catch { /* ignore */ } setTheme(next); }}>
      <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={18} />
    </button>
  );
}

function Announcement() {
  const text = config.announcement;
  const key = 'vl-announce-dismissed:' + text;
  const [hidden, setHidden] = useState(true);
  useEffect(() => { try { setHidden(!text || localStorage.getItem(key) === '1'); } catch { setHidden(!text); } }, [text, key]);
  if (!text || hidden) return null;
  return (
    <div className="announce" role="region" aria-label="Announcement">
      <div className="container">
        <p>{text} {config.announcementHref && <a href={config.announcementHref}>Learn more</a>}</p>
        <button type="button" className="icon-btn" aria-label="Dismiss announcement" onClick={() => { try { localStorage.setItem(key, '1'); } catch { /* ignore */ } setHidden(true); }}>
          <Icon name="close" size={18} />
        </button>
      </div>
    </div>
  );
}

function MobileMenu({ onClose, returnFocusTo }: { onClose: () => void; returnFocusTo: React.RefObject<HTMLButtonElement | null> }) {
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
          <ul>{NAV.map(n => <li key={n.to}><NavLink to={n.to} onClick={onClose}>{n.label}<Icon name="arrow" size={20} /></NavLink></li>)}</ul>
          <ul className="mobile-menu__sub">{MENU_EXTRA.map(n => <li key={n.to}><NavLink to={n.to} onClick={onClose}>{n.label}</NavLink></li>)}</ul>
        </nav>
        <div className="mobile-menu__actions">
          <CtaLink to="/signup" id="menu_get_started" variant="prism" className="btn--block">Join the loop</CtaLink>
          <CtaLink to="/login" id="menu_login" variant="secondary" className="btn--block">Log in</CtaLink>
        </div>
      </div>
    </div>
  );
}

function Header() {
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
    const mq = window.matchMedia('(min-width: 1024px)');
    const on = () => { if (mq.matches) setOpen(false); };
    mq.addEventListener('change', on); return () => mq.removeEventListener('change', on);
  }, []);
  return (
    <header className="site-header" data-scrolled={scrolled}>
      <div className="container site-header__bar">
        <Brand />
        <nav className="nav" aria-label="Main">
          <ul>{NAV.map(n => <li key={n.to}><NavLink to={n.to}>{n.label}</NavLink></li>)}</ul>
        </nav>
        <div className="header-actions">
          <ThemeToggle />
          <CtaLink to="/login" id="header_login" variant="secondary" size="sm">Log in</CtaLink>
          <CtaLink to="/signup" id="header_get_started" variant="prism" size="sm">Join the loop</CtaLink>
        </div>
        <button ref={toggleRef} type="button" className="icon-btn menu-toggle" aria-expanded={open} aria-controls="mobile-menu" aria-label="Open menu" onClick={() => setOpen(true)}>
          <Icon name="menu" size={24} />
        </button>
      </div>
      {open && <MobileMenu onClose={close} returnFocusTo={toggleRef} />}
    </header>
  );
}

const FOOT = [
  { h: 'Product', links: [['/features', 'All features'], ['/features/glow', 'Glow'], ['/features/hush', 'Hush'], ['/features/loops', 'Loops'], ['/features/hoods', 'Hoods'], ['/features/blinks', 'Blinks']] },
  { h: 'For you', links: [['/creators', 'Creators'], ['/business', 'Business'], ['/advertisers', 'Advertisers'], ['/safety', 'Safety & privacy'], ['/features/wellbeing', 'Wellbeing']] },
  { h: 'Dendo apps', links: [['/products/dendo', 'Dendo'], ['/products/nxa-ride', 'Nxa Ride'], ['/products/nxa-ride-partner', 'Nxa Ride Partner'], ['/products/dendo-restaurant-partner', 'Restaurant Partner'], ['/products/dendo-delivery-partner', 'Delivery Partner'], ['/products', 'All Dendo apps']] },
  { h: 'Company', links: [['/about', 'About Dendo'], ['/about#founder', 'Founder'], ['/help', 'Help'], ['/contact', 'Contact']] },
  { h: 'Legal', links: [['/privacy', 'Privacy'], ['/terms', 'Terms'], ['/refund', 'Refunds & cancellation'], ['/shipping', 'Shipping & delivery'], ['/cookies', 'Cookies'], ['/delete-account', 'Delete your account'], ['/child-safety', 'Child safety standards'], ['/contact', 'Contact']] },
];

function Footer() {
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div className="footer-brand">
            <Brand compact />
            <p>VibeLoop is a product of Dendo, crafted in Dharmapuri, Tamil Nadu. Share in Glow, talk privately in Hush, and find your people in Hoods.</p>
          </div>
          {FOOT.map(col => (
            <nav key={col.h} aria-label={col.h}>
              <h2>{col.h}</h2>
              <ul>{col.links.map(([to, label]) => <li key={to}><Link to={to}>{label}</Link></li>)}</ul>
            </nav>
          ))}
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} Dendo. VibeLoop is a product of Dendo.</span>
          <span>A product of Dendo · Crafted in Dharmapuri, Tamil Nadu</span>
        </div>
      </div>
    </footer>
  );
}

/** Scroll-reveal: content below the fold fades and rises into view. Applied only by JS (so content is never
 *  hidden without it) and skipped entirely when the visitor prefers reduced motion. */
const REVEAL = 'main .section-head, main .card, main .steps li, main .principles li, main .chapters li, main .shot-grid figure, main .org__fact, main .org__prod, main .spot__media, main .spot > div:not(.spot__media), main .cta-band, main .faq, main .timeline li, main .mission, main .pg, main .founder__card';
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
  useSeo();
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
      <Announcement />
      <Header />
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
    </>
  );
}
