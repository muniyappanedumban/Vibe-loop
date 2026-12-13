/* LoopVib for Enterprise: the help area of the company panel (switch entHelp, off). Pages come from GET /ent/help; staff write them and turn
   each one on or off in the admin. This file only finds and lays them out. */
export type HelpPage = { slug: string; title: string; summary: string; body: string };
export type Block = { kind: 'steps'; items: string[] } | { kind: 'text'; text: string };

/** The server lists "help" only while the help pages are on for this person. */
export const helpShown = (sections: string[] | undefined | null) => !!sections?.includes('help');

/** A page's text as blocks: lines that begin "1. ", "2. " … become one numbered list; every other line is a paragraph. */
export function blocks(body: string): Block[] {
  const out: Block[] = [];
  for (const raw of body.split('\n')) {
    const line = raw.trim(); if (!line) continue;
    const m = /^\d{1,2}\.\s+(.*)$/.exec(line); const last = out[out.length - 1];
    if (m) { if (last?.kind === 'steps') last.items.push(m[1]); else out.push({ kind: 'steps', items: [m[1]] }); }
    else out.push({ kind: 'text', text: line });
  }
  return out;
}

const norm = (s: string) => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9₹ ]+/g, ' ').replace(/\s+/g, ' ').trim();
/** Pages that hold every word asked for; a word in the title counts most, then the summary, then the text. No words = every page, as sent. */
export function find(pages: HelpPage[], query: string): HelpPage[] {
  const words = norm(query).split(' ').filter(Boolean).slice(0, 8); if (!words.length) return pages;
  const scored: [number, number, HelpPage][] = [];
  pages.forEach((p, i) => {
    const t = norm(p.title), s = norm(p.summary), b = norm(p.body); let score = 0;
    for (const w of words) { if (t.includes(w)) score += 5; else if (s.includes(w)) score += 3; else if (b.includes(w)) score += 1; else return; }
    scored.push([score, i, p]);
  });
  return scored.sort((a, b) => b[0] - a[0] || a[1] - b[1]).map(x => x[2]);
}

/** The picture of the real panel page a help page is about: file name and what it shows. A page not listed here has no picture. */
export const SHOTS: Record<string, [string, string]> = {
  'ent-request': ['request', 'The Enterprise request form on the Ads Manager website'],
  'ent-branches': ['branches', 'The Branches page of the company panel: the list of branches and the form to add one'],
  'ent-people': ['people', 'The People page of the company panel: each person, their role and the part of the company they see'],
  'ent-campaigns': ['campaigns', 'The Campaigns page of the company panel'],
  'ent-budgets': ['budgets', 'The Budgets page of the company panel'],
  'ent-payments': ['payments', 'The Payments page of the company panel'],
  'ent-deals': ['deals', 'The Deals page of the company panel'],
  'ent-map': ['map', 'The Branch map page of the company panel'],
  'ent-rji': ['rji', 'The RAJI answers page of the company panel'],
};
export const shotOf = (slug: string, base: string): { src: string; alt: string } | null => {
  const s = SHOTS[slug]; return s ? { src: `${base.replace(/\/?$/, '/')}help/ent/${s[0]}.webp`, alt: s[1] } : null;
};
