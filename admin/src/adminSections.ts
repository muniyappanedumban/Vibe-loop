/* Owner decision 34 (12 Dec) and the approved redesign: the numbered admin sidebar. PAGES in App.tsx stays the one list of pages;
   this file only says which numbered section and which sub-section each page sits in, so no page is listed twice.
   Server switch adminNav20 (ON, owner 12 Dec). admin/test/adminSections.test.ts fails if a page has no place here or two places. */
export const SECTIONS = [
  '01 Dashboard', '02 Platform and modules', '03 User app', '04 Website', '05 Landing page',
  '06 Learn Route', '07 Ads Manager', '08 Shared services', '09 Users and roles', '10 Locations',
  '11 Subscription and money', '12 APIs and integrations', '13 Security and compliance', '14 System', '15 Content and moderation',
  '16 Analytics and reports', '17 Staff and operations', '18 Additional settings', '19 Help, legal and about', '20 Admin settings',
] as const;
export type Section = typeof SECTIONS[number];

/** section number → [sub-section, page keys in order]. A page key appears once in the whole tree. */
export const TREE: Record<number, [string, string][]> = {
  1: [['Overview', 'dashboard search statusnotices'], ['Waiting for approval', 'approvals settingsapprovals']],
  2: [['Emergency', 'flags emergency'], ['Switches', 'launch switches switchdesk settingstools schedules'],
      ['Features and settings', 'catalog10k features settingsregistry settingshealth systemcheck phonestried']],
  3: [['App settings', 'userapp simpleplaces myday limits navigation blueprint screens sections preview'], ['Look and motion', 'appearance motion festivals obart'],
      ['Glow', 'discovery feedsearch moments matchvibes connect connections campus wordcards glowtools'], ['Hush', 'chat channels moods']],
  4: [['Website', 'websites publicwebsite pages blog']],
  5: [['Landing page', 'appfamily']],
  6: [['Learn Route', 'learnroute assessq internships competitions']],
  7: [['Ads and review', 'adsdesk promocentre branddesk campaigns'], ['Enterprise', 'enterprise'], ['Business API', 'bizapi'], ['Reach and promotion', 'reach controltower sparkboost boosts promolinks onetap mktplans']],
  8: [['Messages to people', 'push announcements'], ['Media and uploads', 'uploads sounds gifs render'],
      ['Filters, stickers and emoji', 'presets smartfilters filtermanager stickerpacks stickers emoji vibemarks hooks badges'],
      ['Studio and games', 'studioadmin maker gamesdesk gamerewards'], ['Calls and live', 'callsdesk calls realtime']],
  9: [['People', 'users accounttools identity kyc otp'], ['Roles and access', 'roles staffaccess accessdesk special team'], ['Trust', 'trustdesk professioncerts appeals']],
  10: [['Map and places', 'location travel geo'], ['Zones', 'zones countries'], ['Languages', 'languages i18n'], ['Trends by region', 'trends']],
  11: [['Pricing', 'joinfees workpricing adspricing compare coupons commission slabs'], ['Plans and subscriptions', 'plans subsdesk monetization creatorincome brandbooks'],
       ['Payments', 'paymethods money finance cashflow txmon recon'], ['Payouts, refunds and disputes', 'payouts refunds disputes'],
       ['Tax and books', 'taxdesk earn revenue'], ['Shop', 'shop'], ['Store and creators', 'stash plugs shopdelivery promos creators']],
  12: [['RAJI', 'rjiai aimodels'], ['Keys and security links', 'allkeys pinning e2ee']],
  13: [['Records and privacy', 'audit dailychecks privacy privacyctl retention breaches'], ['Law and compliance', 'lawful compliance'], ['Safety', 'childsafety safetydesk safetytools']],
  14: [['System', 'health costs incidents']],
  15: [['Review queues', 'moderation postdesk scan abuse reviews hooddesk'], ['Rules and words', 'safetyrules wordrules noticewords themesmod'],
       ['Copyright and rights', 'copyright rights uploadrights']],
  16: [['Reports', 'analytics peopledesk bi pulse']],
  17: [['Work and support', 'workdesk openwork supportdesk speakup'], ['Leads and feedback', 'leads ideas appfeedback']],
  18: [['Extras and add-ons', 'extras addondesk'], ['Experiments', 'earlyaccess explog']],
  19: [['Help', 'helpcentre learn'], ['Legal', 'grievance legaldesk companylegal']],
  20: [['General', 'settings']],
};

export const SECTION_OF: Record<string, Section> = {};
export const SUB_OF: Record<string, string> = {};
const ORDER: Record<string, number> = {}; let seq = 0;
for (const [n, subs] of Object.entries(TREE)) for (const [sub, keys] of subs) for (const k of keys.split(' ').filter(Boolean)) {
  if (SECTION_OF[k]) throw new Error(`admin page "${k}" is in two sections`);
  SECTION_OF[k] = SECTIONS[Number(n) - 1]; SUB_OF[k] = sub; ORDER[k] = seq++;
}

export const sectionOf = (k: string): Section | 'Other' => SECTION_OF[k] ?? 'Other';
export const subOf = (k: string): string => SUB_OF[k] ?? '';
/** The sub-sections of a section, in order (for the sidebar). */
export const subsOf = (s: string): string[] => { const i = (SECTIONS as readonly string[]).indexOf(s); return i < 0 ? [] : TREE[i + 1].map(x => x[0]); };
/** Pages in the order the tree lists them (the sidebar shows them in this order inside a sub-section). */
export const byTreeOrder = (a: string, b: string): number => (ORDER[a] ?? 1e9) - (ORDER[b] ?? 1e9);
