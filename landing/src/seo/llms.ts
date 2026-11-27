// llms.txt (https://llmstxt.org) — a plain-text guide for AI assistants and answer engines (ChatGPT search,
// Perplexity, Claude, Gemini). Generated from the same verified content as the pages.
import { COMPANY, DENDO_APPS, FOUNDER, MISSION } from '../content/company';
import { FEATURES } from '../content/features';
import { PRODUCT_PAGES } from '../content/products';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT } from '../content/faqText';
import routes from '../content/routes.json';

const u = (site: string, p: string) => (site ? site + p : p);

export function llmsTxt(site: string): string {
  const L: string[] = [];
  L.push('# VibeLoop by Dendo', '', `> VibeLoop is a social app made by ${COMPANY.name}, a technology company from ${COMPANY.home}, India, founded in ${COMPANY.founded}${FOUNDER ? ` by ${FOUNDER.name}` : ''}. Glow is VibeLoop's public side (posts and discovery); Hush is its private side (chats and calls). Dendo also makes the Dendo food-delivery app and Nxa Ride (cabs, autos, bikes, EVs and parcels).`, '');
  L.push(`Contact: ${COMPANY.email}`, '');
  L.push('## VibeLoop features');
  for (const f of FEATURES) L.push(`- [${f.name}](${u(site, '/features/' + f.slug)}): ${f.tagline} ${f.summary}`);
  L.push('', '## Dendo apps');
  for (const a of DENDO_APPS) L.push(`- [${a.name}](${u(site, '/products/' + a.id)}): ${a.kind}. ${a.summary} Download: ${a.links.map(l => `${l.store} ${l.href}`).join('; ')}`);
  L.push('', '## Company');
  L.push(`- [About Dendo](${u(site, '/about')}): mission, story, founder, philosophy and innovations.`);
  L.push(`- [Safety and privacy](${u(site, '/safety')})`, `- [Privacy policy](${u(site, '/privacy')})`, `- [Terms of service](${u(site, '/terms')})`, `- [Refund and cancellation policy](${u(site, '/refund')})`, `- [Shipping and delivery](${u(site, '/shipping')}): digital features only; nothing is shipped.`, `- [Help](${u(site, '/help')})`, `- [Contact](${u(site, '/contact')})`);
  L.push('', '## Optional', `- [Full text for AI assistants](${u(site, '/llms-full.txt')})`);
  return L.join('\n') + '\n';
}

export function llmsFullTxt(site: string): string {
  const L: string[] = [];
  L.push('# VibeLoop by Dendo — full reference', '');
  L.push('## Dendo (company)', `- Name: ${COMPANY.name}`, `- Based in: ${COMPANY.home}, India`, `- Founded: ${COMPANY.founded}`, `- Mission: ${MISSION}`, `- Email: ${COMPANY.email}`);
  if (FOUNDER) {
    L.push('', `## Founder: ${FOUNDER.name}`, `- Role: ${FOUNDER.role}`, ...FOUNDER.education.map(e => `- Education: ${e}`), '', FOUNDER.intro, '');
    for (const c of FOUNDER.chapters) L.push(`### ${c.title}`, c.body, '');
    L.push('### How Dendo builds (principles)');
    for (const p of FOUNDER.philosophy) L.push(`- ${p.title}: ${p.body}`);
    L.push('', '### Innovations');
    for (const i of FOUNDER.innovations) L.push(`- ${i.title}: ${i.body}`);
  }
  L.push('', '## VibeLoop features');
  for (const f of FEATURES) {
    L.push('', `### ${f.name} — ${f.tagline}`, `URL: ${u(site, '/features/' + f.slug)}`, f.summary, `Who it's for: ${f.whoFor}`, 'How it works:', ...f.steps.map((s, i) => `${i + 1}. ${s}`), 'Controls:', ...f.controls.map(c => `- ${c}`), `Privacy & safety: ${f.safety}`);
  }
  L.push('', '## Dendo apps');
  for (const p of PRODUCT_PAGES) {
    const a = DENDO_APPS.find(x => x.id === p.id)!;
    L.push('', `### ${a.name} (${a.kind})`, `URL: ${u(site, '/products/' + a.id)}`, p.tagline, ...p.story, 'Features:', ...p.highlights.map(h => `- ${h.title}: ${h.body}`), ...(p.where ? [`Where: ${p.where}`] : []), `Download: ${a.links.map(l => `${l.store} ${l.href}`).join('; ')}`);
  }
  L.push('', '## Frequently asked questions');
  for (const f of [...HOME_FAQ_TEXT, ...HELP_FAQ_TEXT]) L.push('', `Q: ${f.q}`, `A: ${f.a}`);
  L.push('', '## All pages');
  for (const r of routes.filter(r => r.index)) L.push(`- ${u(site, r.path)} — ${r.title}: ${r.description}`);
  return L.join('\n') + '\n';
}
