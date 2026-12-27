// The sitemap's <lastmod>: the day a page's words last changed (its source files' newest commit), not the day of the build.
// Search engines read lastmod to decide what to fetch again; a date that is "today" on every page every build says nothing.
import { execSync } from 'node:child_process';

const P = 'src/pages/';
/** The files whose change means the page changed, by address (first match wins). The website's frame (Layout, styles) is not a change of a page. */
export const SOURCES = [
  [/^\/$/, [P + 'Home.tsx', 'src/components/RingHome.tsx', 'src/content/appShots.ts']],
  [/^\/features(\/|$)/, [P + 'Features.tsx', 'src/content/features.ts', 'src/components/RingFeature.tsx', 'src/components/RingStudio.tsx']],
  [/^\/products(\/|$)/, [P + 'Products.tsx']],
  [/^\/(creators|business|advertisers)$/, [P + 'Audience.tsx']],
  [/^\/enterprise$/, [P + 'Enterprise.tsx']],
  [/^\/(safety|about|help)$/, [P + 'Company.tsx', 'src/content/faqText.ts']],
  [/^\/(delete-account|child-safety|licences)$/, [P + 'PlayPages.tsx', 'src/content/licences.json']],
  [/^\/download$/, [P + 'Download.tsx']],
  [/^\/find$/, [P + 'Find.tsx']],
  [/^\/contact$/, [P + 'Contact.tsx']],
  [/^\/(compare|press|status|accessibility|partners|stories)$/, [P + 'More.tsx']],
  [/^\/(privacy|terms|house-rules|grievance|cookies|refund|shipping)$/, [P + 'Legal.tsx']],
  [/^\/(login|signup)(\/|$)/, [P + 'Auth.tsx']],
  [/^\/in(\/|$)/, [P + 'States.tsx', 'src/content/festivalStates.json']],
];

const days = new Map();
/** YYYY-MM-DD of the newest commit touching any of the files; `fallback` when git cannot say (no repository, file unknown). */
export function lastChanged(path, fallback, run = cmd => execSync(cmd, { stdio: ['ignore', 'pipe', 'ignore'] }).toString()) {
  const hit = SOURCES.find(([re]) => re.test(path));
  if (!hit) return fallback;
  const key = hit[1].join(' ');
  if (!days.has(key)) {
    let d = '';
    try { d = run(`git log -1 --format=%cs -- ${key}`).trim(); } catch { d = ''; }
    days.set(key, /^\d{4}-\d{2}-\d{2}$/.test(d) ? d : fallback);
  }
  return days.get(key);
}
export const _reset = () => days.clear();
