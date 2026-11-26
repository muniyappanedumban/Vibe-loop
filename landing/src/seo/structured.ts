// Schema.org JSON-LD for search engines and AI answer engines. Built at prerender time from the same verified
// content the pages use — no ratings, review counts or download numbers are ever emitted.
import { COMPANY, DENDO_APPS, FOUNDER, MISSION } from '../content/company';
import { FEATURES, featureBySlug } from '../content/features';
import { PRODUCT_PAGES } from '../content/products';
import routes from '../content/routes.json';
import { HOME_FAQ_TEXT, HELP_FAQ_TEXT } from '../content/faqText';

type Json = Record<string, unknown>;

export function structuredData(path: string, site: string): Json[] {
  const abs = (p: string) => (site ? site + p : undefined);
  const orgId = site ? `${site}/#organization` : undefined;
  const out: Json[] = [];

  const founder: Json | undefined = FOUNDER ? {
    '@type': 'Person', name: FOUNDER.name, jobTitle: 'Founder',
    alumniOf: [
      { '@type': 'CollegeOrUniversity', name: 'Sri Krishna College of Technology' },
      { '@type': 'CollegeOrUniversity', name: 'PES University' },
    ],
  } : undefined;

  const organization: Json = {
    '@context': 'https://schema.org', '@type': 'Organization', ...(orgId ? { '@id': orgId } : {}),
    name: COMPANY.name, ...(site ? { url: site + '/about', logo: site + '/brands/dendo.png' } : {}),
    email: COMPANY.email, foundingDate: '2024-04', slogan: MISSION, description: MISSION,
    foundingLocation: { '@type': 'Place', name: COMPANY.home + ', India' },
    areaServed: 'India', ...(founder ? { founder } : {}),
    brand: ['VibeLoop', ...DENDO_APPS.map(a => a.name)].map(name => ({ '@type': 'Brand', name })),
    contactPoint: { '@type': 'ContactPoint', contactType: 'customer support', email: COMPANY.email, availableLanguage: ['en'] },
  };

  if (path === '/') {
    out.push(organization);
    out.push({
      '@context': 'https://schema.org', '@type': 'WebSite', name: 'VibeLoop by Dendo', inLanguage: 'en-IN',
      ...(site ? { url: site + '/', publisher: { '@id': orgId } } : {}),
    });
    out.push({
      '@context': 'https://schema.org', '@type': 'SoftwareApplication', name: 'VibeLoop',
      applicationCategory: 'SocialNetworkingApplication', operatingSystem: 'Android, iOS',
      description: 'VibeLoop is a social app from Dendo: Glow for posts and discovery, Hush for private chats and calls, Loops for short video and testing drafts, Blinks, Moods and Hoods communities.',
      featureList: FEATURES.map(f => `${f.name}: ${f.tagline}`),
      publisher: { '@type': 'Organization', name: COMPANY.name },
    });
    out.push(faq(HOME_FAQ_TEXT));
  }
  if (path === '/about') { out.push(organization); if (founder) out.push({ '@context': 'https://schema.org', ...founder, worksFor: { '@type': 'Organization', name: COMPANY.name } }); }
  if (path === '/help') out.push(faq([...HOME_FAQ_TEXT, ...HELP_FAQ_TEXT]));
  if (path === '/contact') out.push({ '@context': 'https://schema.org', '@type': 'ContactPage', name: 'Contact VibeLoop', about: organization });

  const prod = PRODUCT_PAGES.find(p => path === `/products/${p.id}`);
  if (prod) {
    const app = DENDO_APPS.find(a => a.id === prod.id)!;
    out.push({
      '@context': 'https://schema.org', '@type': 'MobileApplication', name: app.name, description: prod.description,
      applicationCategory: prod.id.startsWith('nxa-ride') && prod.id !== 'nxa-ride-partner' ? 'TravelApplication' : prod.id === 'dendo' ? 'FoodAndDrinkApplication' : 'BusinessApplication',
      operatingSystem: app.links.map(l => (l.store === 'App Store' ? 'iOS' : 'Android')).join(', '),
      installUrl: app.links.map(l => l.href), sameAs: app.links.map(l => l.href),
      featureList: prod.highlights.map(h => `${h.title}: ${h.body}`),
      offers: { '@type': 'Offer', price: '0', priceCurrency: 'INR' },
      publisher: { '@type': 'Organization', name: COMPANY.name },
    });
  }
  if (path === '/products') {
    out.push({
      '@context': 'https://schema.org', '@type': 'ItemList', name: 'Dendo apps',
      itemListElement: DENDO_APPS.map((a, i) => ({ '@type': 'ListItem', position: i + 1, name: a.name, ...(site ? { url: `${site}/products/${a.id}` } : {}) })),
    });
  }
  const feat = path.startsWith('/features/') ? featureBySlug(path.slice(10)) : undefined;
  if (feat?.faq) out.push(faq(feat.faq.map(f => ({ q: f.q, a: f.a }))));

  // Breadcrumbs need absolute URLs, so they're only emitted once the canonical domain is configured.
  if (site && path !== '/') {
    const parts = path.split('/').filter(Boolean);
    const items = [{ name: 'Home', url: site + '/' }];
    let acc = '';
    for (const p of parts) {
      acc += '/' + p;
      const r = routes.find(x => x.path === acc);
      items.push({ name: r ? r.title.split(/ [—|] /)[0] : p, url: abs(acc)! });
    }
    out.push({ '@context': 'https://schema.org', '@type': 'BreadcrumbList', itemListElement: items.map((it, i) => ({ '@type': 'ListItem', position: i + 1, name: it.name, item: it.url })) });
  }
  return out;
}

function faq(items: { q: string; a: string }[]): Json {
  return { '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: items.map(i => ({ '@type': 'Question', name: i.q, acceptedAnswer: { '@type': 'Answer', text: i.a } })) };
}
