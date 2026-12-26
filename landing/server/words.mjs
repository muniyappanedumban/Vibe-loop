// What staff wrote for this website in the admin (Websites): the title and description each page has in search results, the questions and answers, and the parts of the
// home page that are not shown. The page's script puts them in as well (src/lib/siteLook.ts), but most AI assistants, link previews and some search engines run no script:
// they read only what the server sends, so it is written into the page here. Nothing set = the page exactly as built.

/** The parts of the home page, the same list as in src/lib/siteLook.ts, and the title each part's section is named by. "offers" is drawn by the script only. */
export const HOME_PARTS = { inside: 'eco-title', main: 'parts-title', who: 'who-title', safety: 'safety-title', travel: 'travel-title', ads: 'adworks-title', learn: 'learnroute-title', offers: '',
  how: 'how-title', values: 'values-title', lang: 'lang-title', faq: 'faq-title', get: 'get-title', join: 'cta-title' };
const line = (v, max) => (typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '');
const list = v => (Array.isArray(v) ? v : []);
const entries = v => (v && typeof v === 'object' && !Array.isArray(v) ? Object.entries(v).filter(([, x]) => x && typeof x === 'object') : []);
const PAGE = /^\/[a-z0-9][a-z0-9-]{0,40}(?:\/[a-z0-9][a-z0-9-]{0,40}){0,2}$/, NAME = /^[a-z0-9-]{2,41}$/;
/** The part of the server's answer this website needs, or an empty one. Asked again of a file on our own disk, so nothing in it is taken as given. */
export function wordsOf(l) {
  const x = l && typeof l === 'object' ? l : {};
  return {
    title: line(x.title, 70), description: line(x.description, 300), noindex: x.hideFromSearch === true || x.noindex === true,
    pages: Object.fromEntries(entries(x.pages).filter(([k]) => PAGE.test(k)).map(([k, v]) => [k, { title: line(v.title, 70), description: line(v.description, 300), hide: v.hide === true }]).slice(0, 120)),
    homeHide: list(x.homeHide).filter(k => typeof k === 'string' && Object.hasOwn(HOME_PARTS, k)),
    hideFaq: list(x.hideFaq).filter(k => typeof k === 'string' && NAME.test(k)).slice(0, 60),
    faqWords: Object.fromEntries(entries(x.faqWords).filter(([k]) => NAME.test(k)).map(([k, v]) => [k, { q: line(v.q, 160), a: line(v.a, 900) }]).slice(0, 60)),
    questions: list(x.questions).map(v => ({ q: line(v?.q, 160), a: line(v?.a, 900), page: v?.page === 'help' ? 'help' : 'home' })).filter(v => v.q && v.a).slice(0, 30),
  };
}

const html = v => v.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const LD = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/g;
const parsed = text => { try { return JSON.parse(text); } catch { return null; } };
/** The questions a page was built with: [{ id, q, a }]. */
export function builtQuestions(page) {
  for (const [, text] of page.matchAll(LD)) { const o = parsed(text);
    if (o?.['@type'] === 'FAQPage') return list(o.mainEntity).map(m => ({ id: String(m?.['@id'] ?? '').replace(/^#q-/, ''), q: String(m?.name ?? ''), a: String(m?.acceptedAnswer?.text ?? '') })).filter(m => m.q && m.a); }
  return [];
}
/** Those questions as staff have them; `pages`: whose own questions stand behind them. */
const asked = (built, w, pages) => {
  const own = w.questions.filter(x => pages.includes(x.page)).map(x => ({ id: '', q: x.q, a: x.a }));
  const mine = built.filter(b => !w.hideFaq.includes(b.id)).map(b => { const s = w.faqWords[b.id]; return s ? { ...b, q: s.q || b.q, a: s.a || b.a } : b; });
  return [...mine.filter(b => !own.some(o => o.q.toLowerCase() === b.q.toLowerCase())), ...own];
};

/** The page as it is sent. `path` is its address ("/" or "/features/hush"). */
export function dressed(page, path, w) {
  let out = page; const put = (re, v) => { out = out.replace(re, (_, a) => a + html(v)); };      // a function: "$&" in somebody's words is two plain letters
  const own = path === '/' ? { title: w.title, description: w.description, hide: false } : Object.hasOwn(w.pages, path) ? w.pages[path] : null;
  if (own?.title) { put(/(<title>)[^<]*/, own.title); put(/(<meta property="og:title" content=")[^"]*/, own.title); put(/(<meta name="twitter:title" content=")[^"]*/, own.title); }
  if (own?.description) { put(/(<meta name="description" content=")[^"]*/, own.description); put(/(<meta property="og:description" content=")[^"]*/, own.description); put(/(<meta name="twitter:description" content=")[^"]*/, own.description); }
  if (w.noindex || own?.hide) put(/(<meta name="robots" content=")[^"]*/, 'noindex,follow');
  const withQuestions = path === '/' || path === '/help';
  if (withQuestions && (w.hideFaq.length || w.questions.length || Object.keys(w.faqWords).length)) out = out.replace(LD, (whole, text) => { const o = parsed(text); if (o?.['@type'] !== 'FAQPage') return whole;
    const items = asked(builtQuestions(whole), w, path === '/' ? ['home'] : ['home', 'help']).map(i => ({ '@type': 'Question', ...(i.id ? { '@id': `#q-${i.id}` } : {}), name: i.q, acceptedAnswer: { '@type': 'Answer', text: i.a } }));
    return items.length ? `<script type="application/ld+json">${JSON.stringify({ ...o, mainEntity: items }).replace(/</g, '\\u003c')}</script>` : ''; });
  // hidden from the first paint, before the script has run; the script takes this line away once it has staff's answer itself (src/components/Layout.tsx)
  const gone = [...(path === '/' ? w.homeHide.filter(k => HOME_PARTS[k]).map(k => `[aria-labelledby="hero-title"]~[aria-labelledby="${HOME_PARTS[k]}"]`) : []), ...(withQuestions ? w.hideFaq.map(k => `.faq>[data-q="${k}"]`) : [])];
  if (gone.length) out = out.replace('</head>', () => `<style id="first-look">${gone.join(',')}{display:none}</style></head>`);
  return out;
}

/** llms-full.txt with the questions as staff have them. `built`: the help page's (it has all of them). */
export function llmsWith(text, built, w) {
  let out = text; const cut = (b, v) => { out = out.split(`\n\nQ: ${b.q}\nA: ${b.a}`).join(v); };
  for (const b of built) { const s = w.faqWords[b.id]; if (w.hideFaq.includes(b.id)) cut(b, ''); else if (s) cut(b, `\n\nQ: ${s.q || b.q}\nA: ${s.a || b.a}`); }
  const own = w.questions.map(x => `\n\nQ: ${x.q}\nA: ${x.a}`).join('');
  return own ? out.replace('\n## Frequently asked questions', m => m + own) : out;
}
const esc = p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** sitemap.xml without the pages staff asked search engines to leave out: only that page, not the pages under it. The whole website left out: no page at all. */
export function sitemapAsked(xml, w) {
  if (w.noindex) return xml.replace(/[ \t]*<url>[\s\S]*?<\/url>[ \t]*\n?/g, '');
  const pages = Object.keys(w.pages).filter(k => w.pages[k].hide);
  return !pages.length ? xml : xml.replace(new RegExp(`[ \\t]*<url>(?:(?!</url>)[\\s\\S])*?<loc>https?://[^/<]*(?:${pages.map(esc).join('|')})</loc>(?:(?!</url>)[\\s\\S])*?</url>[ \\t]*\\n?`, 'g'), '');
}
