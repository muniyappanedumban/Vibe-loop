import { useEffect } from 'react';
import { api } from './api';
import { brandLine, here, LANG_KEY, LANG_NAMES, MAKER, readLook, type LookLink } from './siteLookModel';
import { useLoad } from './ui';

/** What staff set for the Ads Manager website. Nothing set, or it fails: nothing is shown. */
export function useSiteLook() {
  const look = useLoad(() => api<unknown>('/web-properties').then(j => readLook(j, 'adsPortal', Date.now())).catch(() => null), []).data ?? null;
  useEffect(() => {
    if (!look) return; if (look.title) document.title = look.title;
    const meta = (name: string, v: string) => { const el = document.head.querySelector(`meta[name="${name}"]`) ?? document.head.appendChild(Object.assign(document.createElement('meta'), { name })); el.setAttribute('content', v); };
    if (look.description) meta('description', look.description);
    if (look.hideFromSearch) meta('robots', 'noindex,follow');
  }, [look]);
  return look;
}
type Look = ReturnType<typeof useSiteLook>;
const Links = ({ xs }: { xs: LookLink[] }) => <>{xs.map(l => <a key={l.link + l.text} href={here(l.link)} rel="noopener">{l.text}</a>)}</>;
export const SiteBanner = ({ look }: { look: Look }) => look?.banner ? <div className="card" role="region" aria-label="Announcement"><p style={{ margin: 0 }}>{look.banner.text} {look.banner.link ? <a href={here(look.banner.link)} rel="noopener">Learn more</a> : null}</p></div> : null;
export const SiteMenu = ({ look }: { look: Look }) => look ? <Links xs={look.header} /> : null;
/** The line beside the logo. */
export const SiteMaker = ({ look }: { look: Look }) => { const v = brandLine(look?.maker, MAKER); return v ? <small className="muted" style={{ display: 'block', fontWeight: 400 }}>{v}</small> : null; };
export const SiteFooter = ({ look }: { look: Look }) => { const maker = brandLine(look?.maker, MAKER), tag = brandLine(look?.tagline, '');
  return look?.footer.length || look?.note || maker || tag ? <footer className="small muted row">{look?.footer.length ? <Links xs={look.footer} /> : null}{look?.note ? <span>{look.note}</span> : null}{[tag, maker].filter(Boolean).map(v => <span key={v}>{v}</span>)}</footer> : null; };
/** webLanguages (OFF): pick a language staff listed as checked by a native speaker. The page loads again in it. */
export const SiteLangPick = ({ look, lang }: { look: Look; lang: string }) => {
  if (!look?.langs?.length) return null;
  const pick = (c: string) => { try { localStorage.setItem(LANG_KEY, c); } catch { /* private mode */ } location.reload(); };
  return <label className="small muted">Language{' '}<select value={lang} onChange={e => pick(e.target.value)}>{['en', ...look.langs].map(c => <option key={c} value={c} lang={c}>{LANG_NAMES[c] ?? c}</option>)}</select></label>;
};
