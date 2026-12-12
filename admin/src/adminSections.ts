/* Owner decision 34 (12 Dec): the numbered admin sidebar. Source of truth: PAGES in App.tsx stays the one list of pages;
   this file only says which numbered section each page sits in, so no page is duplicated. Shown only when the server
   switch adminNav20 is true (OFF by default); otherwise the six V2 groups or the classic groups apply.
   admin/test/adminSections.test.ts fails if a page in PAGES has no section here. */
export const SECTIONS = [
  '01 Dashboard & Overview', '02 Platform & Modules', '03 User App', '04 Website', '05 Landing Page',
  '06 Learn Route', '07 Ads Manager', '08 Shared Services', '09 Users, Roles & Permissions', '10 Locations',
  '11 Subscriptions & Money', '12 APIs & Integrations', '13 Security & Compliance', '14 System', '15 Content & Moderation',
  '16 Analytics & Reports', '17 Staff & Operations', '18 Additional Settings', '19 Help, Legal & About', '20 Admin Settings',
] as const;
export type Section = typeof SECTIONS[number];

const S = (n: number) => SECTIONS[n - 1];
const put = (n: number, keys: string) => Object.fromEntries(keys.split(' ').map(k => [k, S(n)]));

export const SECTION_OF: Record<string, Section> = {
  ...put(1, 'dashboard approvals settingsapprovals controltower statusnotices'),
  ...put(2, 'flags switches switchdesk schedules catalog10k features settingsregistry settingshealth systemcheck emergency explog earlyaccess'),
  ...put(3, 'userapp navigation blueprint appearance themes screens sections limits preview motion festivals discovery feedsearch chat channels moods matchvibes moments obart connect connections campus wordcards glowtools'),
  ...put(4, 'websites pages blog publicwebsite'),
  ...put(5, 'appfamily'),
  ...put(6, 'learnroute assessq internships competitions'),
  ...put(7, 'adsdesk adspricing campaigns reach promocentre promolinks sparkboost boosts mktplans compare onetap'),
  ...put(8, 'push announcements location travel uploads sounds gifs presets smartfilters filtermanager stickerpacks stickers emoji vibemarks hooks badges studioadmin gamesdesk gamerewards render callsdesk calls realtime'),
  ...put(9, 'users roles staffaccess accessdesk accounttools identity kyc otp trustdesk professioncerts appeals'),
  ...put(10, 'geo zones countries languages i18n trends'),
  ...put(11, 'shopdelivery finance money paymethods plans subsdesk slabs commission monetization payouts refunds disputes recon cashflow txmon taxdesk earn revenue coupons promos workpricing stash plugs extras addondesk creators'),
  ...put(12, 'allkeys aimodels rjiai pinning e2ee'),
  ...put(13, 'audit privacy privacyctl retention breaches lawful compliance childsafety safetydesk safetytools'),
  ...put(14, 'health costs incidents settings'),
  ...put(15, 'moderation postdesk scan abuse safetyrules wordrules noticewords themesmod copyright rights uploadrights reviews hooddesk'),
  ...put(16, 'analytics bi pulse'),
  ...put(17, 'workdesk leads openwork ideas appfeedback speakup supportdesk'),
  ...put(18, 'search'),
  ...put(19, 'helpcentre grievance legaldesk companylegal learn'),
};

export const sectionOf = (k: string): Section | 'Other' => SECTION_OF[k] ?? 'Other';
