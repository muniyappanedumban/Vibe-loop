import { Fragment, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { pathHidden, useSiteLook } from '../lib/siteLook';

// Turns the first mention of each product/feature name in a sentence into a link to its page. Plain names (word list, section K): the pages keep their old addresses.
const TERMS: [string, string][] = [
  ['Feed settings', '/features/feed-dial'], ['Drafts', '/features/loops'],
  ['NXA Ride Partner', '/products/nxa-ride-partner'], ['NXA Ride', '/products/nxa-ride'], ['Wellbeing', '/features/wellbeing'],
  ['Festcraft', '/features/festcraft'], ['Cinema Looks', '/features/vibe-studio'], ['Glassview', '/safety'], ['Glow', '/features/glow'], ['Hush', '/features/hush'],
  ['Stories', '/features/blinks'], ['stories', '/features/blinks'], ['Videos', '/features/loops'],
  ['RAJI', '/features/raji'], ['My Day', '/features/my-day'], ['Local groups', '/features/hoods'], ['local groups', '/features/hoods'], ['Moods', '/features/moods'], ['Vault', '/features/vault'], ['Voice replies', '/features/echo'], ['voice replies', '/features/echo'],
  ['Facets', '/features/personas'],
];
const RE = new RegExp(`\\b(${TERMS.map(t => t[0].replace(/ /g, '\\s')).join('|')})\\b`, 'g');

export function Linked({ text, skip = '' }: { text: string; skip?: string }) {
  const look = useSiteLook(); const used = new Set<string>();
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(RE)) {
    const href = TERMS.find(t => t[0] === m[0])?.[1];
    if (!href || href === skip || used.has(href) || pathHidden(look, href)) continue;
    used.add(href);
    out.push(text.slice(last, m.index), <Link key={m.index} to={href} className="inline-link">{m[0]}</Link>);
    last = m.index! + m[0].length;
  }
  out.push(text.slice(last));
  return <>{out.map((n, i) => <Fragment key={i}>{n}</Fragment>)}</>;
}
