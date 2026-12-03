import { Fragment, type ReactNode } from 'react';
import { Link } from 'react-router-dom';

// Turns the first mention of each product/feature name in a sentence into a link to its page.
const TERMS: [string, string][] = [
  ['Streamdial', '/features/feed-dial'], ['Vibeworks', '/features/vibe-studio'], ['Looplab', '/features/loops'],
  ['Nxa Ride Partner', '/products/nxa-ride-partner'], ['Nxa Ride', '/products/nxa-ride'], ['Dendo Restaurant Partner', '/products/dendo-restaurant-partner'], ['Dendo Delivery Partner', '/products/dendo-delivery-partner'], ['Wellbeing', '/features/wellbeing'],
  ['Festcraft', '/features/festcraft'], ['Cinema Looks', '/features/vibe-studio'], ['Glassview', '/safety'], ['Glow', '/features/glow'], ['Hush', '/features/hush'], ['Blinks', '/features/blinks'], ['Loops', '/features/loops'],
  ['Hoods', '/features/hoods'], ['Moods', '/features/moods'], ['Vault', '/features/vault'], ['Echo', '/features/echo'],
  ['Facets', '/features/personas'], ['Roam', '/features/glow'], ['Flicks', '/features/loops'],
];
const RE = new RegExp(`\\b(${TERMS.map(t => t[0].replace(/ /g, '\\s')).join('|')})\\b`, 'g');

export function Linked({ text, skip = '' }: { text: string; skip?: string }) {
  const used = new Set<string>();
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(RE)) {
    const href = TERMS.find(t => t[0] === m[0])?.[1];
    if (!href || href === skip || used.has(href)) continue;
    used.add(href);
    out.push(text.slice(last, m.index), <Link key={m.index} to={href} className="inline-link">{m[0]}</Link>);
    last = m.index! + m[0].length;
  }
  out.push(text.slice(last));
  return <>{out.map((n, i) => <Fragment key={i}>{n}</Fragment>)}</>;
}
