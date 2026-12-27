// Post-build: render every public route to static HTML (real content for crawlers, AI answer engines, no-JS visitors
// and direct loads) and write: per-route <title>/description/robots/canonical/Open Graph/Twitter tags, schema.org
// JSON-LD, a 404 page, sitemap.xml (with priorities), robots.txt (search + AI crawlers), llms.txt, llms-full.txt,
// site.webmanifest and build.json. Canonical URLs, sitemap and indexing need VITE_SITE_URL + VITE_DEPLOY_ENV=production.
import { readFileSync, writeFileSync, mkdirSync, rmSync, existsSync } from 'node:fs';
import { execSync } from 'node:child_process';
import { loadEnv } from 'vite';
import { ROUTES } from './routes.mjs';
import { lastChanged } from './lastmod.mjs';

const mode = process.env.MODE || 'production';
const env = { ...loadEnv(mode, process.cwd(), ''), ...process.env };
const SITE = (env.VITE_SITE_URL || '').trim().replace(/\/$/, '');
const DEPLOY = env.VITE_DEPLOY_ENV || 'development';
const indexable = DEPLOY === 'production' && Boolean(SITE);

execSync('npx vite build --ssr src/entry-server.tsx --outDir dist-ssr --logLevel warn', { stdio: 'inherit' });
const { render, structuredData, llmsTxt, llmsFullTxt } = await import(new URL('../dist-ssr/entry-server.js', import.meta.url).href);
const template = readFileSync('dist/index.html', 'utf8');
if (!template.includes('<!--app-html-->')) throw new Error('dist/index.html was already prerendered — run the full `npm run build` (vite build first).');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
// JSON inside <script> must not contain "</script" or HTML comment openers.
const jsonLd = o => `<script type="application/ld+json">${JSON.stringify(o).replace(/</g, '\\u003c')}</script>`;

async function page(route, { title, description, index }) {
  const url = SITE && route ? `${SITE}${route}` : '';
  const img = SITE ? `${SITE}/og-image.png` : '/og-image.png';
  const ld = route ? structuredData(route, SITE).map(jsonLd).join('') : '';
  const html = template
    .replace(/<title>.*?<\/title>/, `<title>${esc(title)}</title>`)
    .replace(/(<meta name="description" content=")[^"]*/, `$1${esc(description)}`)
    .replace(/(<meta property="og:title" content=")[^"]*/, `$1${esc(title)}`)
    .replace(/(<meta property="og:description" content=")[^"]*/, `$1${esc(description)}`)
    .replace(/(<meta name="robots" content=")[^"]*/, `$1${indexable && index ? 'index,follow,max-image-preview:large,max-snippet:-1' : 'noindex,follow'}`)
    .replace('<!--canonical-->', url ? `<link rel="canonical" href="${url}" /><link rel="alternate" hreflang="en-IN" href="${url}" /><link rel="alternate" hreflang="x-default" href="${url}" />` : '')
    .replace('<!--og:extra-->', `${url ? `<meta property="og:url" content="${url}" />` : ''}<meta property="og:image" content="${img}" /><meta property="og:image:width" content="1200" /><meta property="og:image:height" content="630" /><meta property="og:image:alt" content="LoopVib — Post loud. Talk quiet. Stay in the loop." /><meta name="twitter:title" content="${esc(title)}" /><meta name="twitter:description" content="${esc(description)}" /><meta name="twitter:image" content="${img}" />${ld}`);
  return (route ? html : html.replace(/<html/, '<html data-missing')).replace('<!--app-html-->', await render(route || '/__not-found__'));      // data-missing: src/lib/missing.ts
}

for (const r of ROUTES) {
  const out = r.path === '/' ? 'dist/index.html' : `dist${r.path}/index.html`;
  mkdirSync(out.replace(/\/index\.html$/, ''), { recursive: true });
  writeFileSync(out, await page(r.path, r));
}
writeFileSync('dist/404.html', await page(null, { title: 'Page not found — LoopVib', description: 'This page could not be found.', index: false }));

// Sitemap priorities: home > product hubs > features/products > company > legal.
const priority = p => p === '/' ? '1.0' : ['/features', '/products', '/about'].includes(p) ? '0.9'
  : /^\/(features|products)\//.test(p) || ['/creators', '/business', '/safety'].includes(p) ? '0.8'
  : ['/privacy', '/terms', '/house-rules', '/grievance', '/cookies', '/refund', '/shipping', '/licences'].includes(p) ? '0.3' : '0.6';
const changefreq = p => (['/privacy', '/terms', '/house-rules', '/grievance', '/cookies', '/refund', '/shipping', '/licences'].includes(p) ? 'yearly' : p === '/' ? 'weekly' : 'monthly');
const today = new Date().toISOString().slice(0, 10);
if (SITE) {
  const urls = ROUTES.filter(r => r.index).map(r => `  <url><loc>${SITE}${r.path}</loc><lastmod>${lastChanged(r.path, today)}</lastmod><changefreq>${changefreq(r.path)}</changefreq><priority>${priority(r.path)}</priority></url>`).join('\n');
  writeFileSync('dist/sitemap.xml', `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`);
} else if (existsSync('dist/sitemap.xml')) rmSync('dist/sitemap.xml');

// Search engines and AI answer engines (ChatGPT search, Perplexity, Claude, Gemini, Copilot) are welcome in production.
const AI_BOTS = ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'PerplexityBot', 'Perplexity-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'Google-Extended', 'Applebot-Extended', 'Bingbot', 'Googlebot'];
const CLOSED = ['/login', '/signup', '/search', '/s/*/file/'].map(p => `Disallow: ${p}\n`).join('');
writeFileSync('dist/robots.txt', indexable
  ? `User-agent: *\nAllow: /\n${CLOSED}\n${AI_BOTS.map(b => `User-agent: ${b}\nAllow: /\n${CLOSED}`).join('\n')}\nSitemap: ${SITE}/sitemap.xml\nSitemap: ${SITE}/sitemap-pages.xml\n`      // the second: public posts, people who asked to be found, businesses, member sites (from the API, server/index.mjs)
  : `# ${DEPLOY} build${SITE ? '' : ' without a verified VITE_SITE_URL'}: keep crawlers out.\nUser-agent: *\nDisallow: /\n`);

writeFileSync('dist/llms.txt', llmsTxt(SITE));
writeFileSync('dist/llms-full.txt', llmsFullTxt(SITE));
writeFileSync('dist/site.webmanifest', JSON.stringify({
  name: 'LoopVib', short_name: 'LoopVib', start_url: '/', display: 'standalone', background_color: '#0b0a14', theme_color: '#5b4cf5', lang: 'en-IN',
  icons: [{ src: '/loopvib-icon.png', sizes: '512x512', type: 'image/png' }, { src: '/apple-touch-icon.png', sizes: '180x180', type: 'image/png' }, { src: '/favicon.svg', sizes: 'any', type: 'image/svg+xml' }],
}, null, 2));

let commit = 'no-git';
try { commit = execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim(); } catch { /* not a git repo */ }
const id = `${commit}-${Date.now().toString(36)}`;
writeFileSync('dist/build.json', JSON.stringify({ id, commit, builtAt: new Date().toISOString(), deployEnv: DEPLOY, siteUrl: SITE || null, indexable, routes: ROUTES.length }, null, 2));
rmSync('dist-ssr', { recursive: true, force: true });
console.log(`prerendered ${ROUTES.length} routes + 404 · indexable=${indexable} · sitemap=${SITE ? 'yes' : 'no (VITE_SITE_URL unset)'} · llms.txt · build ${id}`);
