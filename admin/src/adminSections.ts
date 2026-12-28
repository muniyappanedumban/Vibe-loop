/* Owner decision 34 (12 Dec) and the approved redesign: the numbered admin sidebar. PAGES in App.tsx stays the one list of pages;
   this file only says which numbered section and which sub-section each page sits in, so no page is listed twice.
   Server switch adminNav20 (ON, owner 12 Dec). admin/test/adminSections.test.ts fails if a page has no place here or two places. */
export const SECTIONS = [      // owner 19 Dec: twelve groups, simpler than the twenty before; the same pages, each once
  '01 Overview', '02 Users and accounts', '03 Application management', '04 Content and moderation', '05 Commerce and services', '06 Finance',
  '07 Advertising', '08 Communication', '09 Analytics and reports', '10 Configuration', '11 Security and audit', '12 System and maintenance',
] as const;
export type Section = typeof SECTIONS[number];

/** section number → [sub-section, page keys in order]. A page key appears once in the whole tree. */
export const TREE: Record<number, [string, string][]> = {
  1: [['Home', 'dashboard wayfinder search statusnotices pulse'], ['Waiting for approval', 'approvals settingsapprovals']],
  2: [['People', 'users accountlife accounttools identity kyc otp'], ['Roles and staff', 'roles staffaccess accessdesk special team'], ['Trust and appeals', 'trustdesk professioncerts appeals badges']],
  3: [['App settings', 'userapp simpleplaces myday limits navigation blueprint screens sections preview'], ['Look and motion', 'appearance motion effects socialengines festivals obart'], ['Glow', 'discovery feedsearch moments matchvibes connections campus wordcards glowtools'], ['Hush', 'chat channels moods chatmoods'], ['RAJI', 'rjiai aimodels modelsengines'], ['Media and uploads', 'uploads sounds gifs render hooks'], ['Filters, stickers and emoji', 'presets smartfilters filtermanager stickerpacks stickers emoji vibemarks'], ['Studio, games and calls', 'studioadmin maker gamesdesk gamerewards callsdesk calls realtime'], ['Learning and internships', 'learnroute assessq internships competitions'], ['Extras', 'extras addondesk']],
  4: [['Review queues', 'moderation postdesk scan abuse reviews hooddesk workdesk madebypeople'], ['Rules and words', 'safetyrules wordrules themesmod'], ['Copyright and rights', 'copyright rights uploadrights'], ['Safety', 'childsafety safetydesk safetytools']],
  5: [['Shop', 'shop shopdelivery shopdispatch onetap'], ['Bookings, food and rides', 'bookall'], ['Store and creators', 'stash creators creatordeals'], ['Pricing and fees', 'joinfees workpricing compare coupons commission slabs earlyaccess countries']],
  6: [['Payments', 'myupi paymethods money finance burnrate cashflow txmon recon'], ['Plans and subscriptions', 'plans subsdesk personbilling monetization creatorincome brandbooks'], ['Payouts, refunds and disputes', 'payouts refunds disputes'], ['Tax and books', 'taxdesk earn revenue']],
  7: [['Ads and review', 'adsdesk promocentre branddesk campaigns adspricing freeads'], ['Enterprise and Business API', 'enterprise bizapi'], ['Reach and promotion', 'reach controltower sparkboost boosts promolinks mktplans promos']],
  8: [['Messages to people', 'push announcements commscal noticewords'], ['Support and complaints', 'openwork supportdesk speakup'], ['Leads and feedback', 'leads ideas appfeedback']],
  9: [['Reports', 'analytics bi trends peopledesk']],
  10: [['Switches', 'launch switches switchdesk a11y settingstools schedules smartrules'], ['Features and settings', 'catalog10k features handydesk morecontrols settingsregistry settingshealth explog settings'], ['Locations and languages', 'placelaunch location travel vibemap geo zones skydesk languages i18n'], ['Websites', 'websites publicwebsite pages blog appfamily sitesdesk'], ['Keys and integrations', 'allkeys pinning e2ee connect plugs otherapps']],
  11: [['Records and privacy', 'audit dailychecks privacy privacyctl retention breaches emergency'], ['Law and compliance', 'lawful compliance grievance legaldesk companylegal']],
  12: [['Emergency', 'flags'], ['System health', 'health costs incidents systemcheck mediacdn governance opsdesk phonestried'], ['Help', 'helpcentre learn tours taglines']],
};

export const SECTION_OF: Record<string, Section> = {};
export const SUB_OF: Record<string, string> = {};
const ORDER: Record<string, number> = {}; let seq = 0;
for (const [n, subs] of Object.entries(TREE)) for (const [sub, keys] of subs) for (const k of keys.split(' ').filter(Boolean)) {
  if (SECTION_OF[k]) throw new Error(`admin page "${k}" is in two sections`);
  SECTION_OF[k] = SECTIONS[Number(n) - 1]; SUB_OF[k] = sub; ORDER[k] = seq++;
}

/** Pages staff put somewhere else: page → the page it stands after (Admin panel pages, PUT /admin/menu). It takes that page's section and category in every menu. */
let after: Record<string, string> = {}; const built: Record<string, string> = {};
export const spot = (k: string): string => after[k] ?? k;
export const builtName = (k: string): string | undefined => built[k];
/** Names and places from the server onto the one list of pages. What is not named has its own name again. */
export function applyMenu(pages: readonly (readonly [string, string])[], m: { names?: Record<string, string>; after?: Record<string, string> } | null | undefined): void {
  if (!m) return; after = m.after ?? {}; for (const p of pages as unknown as [string, string][]) { built[p[0]] ??= p[1]; p[1] = m.names?.[p[0]] ?? built[p[0]]; }
}
export const sectionOf = (k: string): Section | 'Other' => SECTION_OF[spot(k)] ?? 'Other';
export const subOf = (k: string): string => SUB_OF[spot(k)] ?? '';
/** The sub-sections of a section, in order (for the sidebar). */
export const subsOf = (s: string): string[] => { const i = (SECTIONS as readonly string[]).indexOf(s); return i < 0 ? [] : TREE[i + 1].map(x => x[0]); };
/** Pages in the order the tree lists them (the sidebar shows them in this order inside a sub-section). */
export const byTreeOrder = (a: string, b: string): number => (ORDER[spot(a)] ?? 1e9) + (after[a] ? 0.5 : 0) - (ORDER[spot(b)] ?? 1e9) - (after[b] ? 0.5 : 0);
