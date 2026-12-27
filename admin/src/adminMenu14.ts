/* The owner's 14 parts (17 Dec), a second order of the same pages: switch adminMenu14, OFF. adminSections.ts stays the one list of pages. Here stands only where each of
   its sub-sections, or a single page, goes. A new page follows its sub-section by itself; test/adminMenu14.test.ts fails if a sub-section has no part. */
import { SECTIONS, SECTION_OF, sectionOf, spot, subOf, subsOf } from './adminSections';
export type Menu = { parts: readonly string[]; of: (k: string) => string; sub: (k: string) => string; subs: (p: string) => string[] };
/** Categories are dropdowns of their own only where a section has more than one. */
export const hasFolders = (m: Menu, part: string): boolean => m.subs(part).length > 1;
export const MENU20: Menu = { parts: SECTIONS, of: sectionOf, sub: subOf, subs: subsOf };

export const PARTS14 = ['01 Platform and people', '02 Creators and income', '03 Brand collaborators', '04 Brand ambassadors', '05 Ads manager and websites', '06 Our brands', '07 Shop and services',
  '08 LoopVib and Hush', '09 Employees and institutions', '10 Family and personal accounts', '11 Money', '12 Coupons and special benefits', '13 Rules and safety', '14 Features on and off'] as const;
const SUB: Record<string, number> = {
  Home: 1, 'Waiting for approval': 1, People: 1, Trust: 1, Reports: 1, System: 1, General: 1, 'Keys and security links': 1, 'Leads and feedback': 1, Help: 1, RAJI: 1,
  'Store and creators': 2, Website: 5, 'Landing page': 5, 'Ads and review': 5, 'Reach and promotion': 5, Shop: 7, 'Bookings, food and rides': 7, 'Business API': 7, Enterprise: 3, 'Map and places': 7, Zones: 7,
  'App settings': 8, 'Look and motion': 8, Glow: 8, Hush: 8, 'Messages to people': 8, 'Media and uploads': 8, 'Filters, stickers and emoji': 8, 'Studio and games': 8, 'Calls and live': 8, Languages: 8, 'Trends by region': 8,
  'Learning and internships': 9, 'Roles and access': 9, 'Work and support': 9,
  Pricing: 11, 'Plans and subscriptions': 11, Payments: 11, 'Payouts, refunds and disputes': 11, 'Tax and books': 11,
  'Records and privacy': 13, 'Law and compliance': 13, Safety: 13, 'Review queues': 13, 'Rules and words': 13, 'Copyright and rights': 13, Legal: 13,
  Emergency: 14, Switches: 14, 'Features and settings': 14, 'Extras and add-ons': 14, Experiments: 14,
  'Roles and staff': 9, 'Trust and appeals': 1, 'Studio, games and calls': 8, Extras: 14, 'Pricing and fees': 11, 'Enterprise and Business API': 3,
  'Support and complaints': 9, 'Locations and languages': 7, Websites: 5, 'Keys and integrations': 1, 'System health': 1,
};
/** Single pages that belong somewhere else than the rest of their sub-section. Pages of parts still being built join here (special accounts, ambassadors, family). */
const PAGE: Record<string, number> = { shopdelivery: 7, shopdispatch: 7, adspricing: 11, trends: 8, pulse: 1, peopledesk: 1, systemcheck: 14, earlyaccess: 14, explog: 14, settings: 1, grievance: 13, legaldesk: 13, companylegal: 13, location: 7, travel: 7, vibemap: 7, geo: 7, zones: 7, countries: 7, languages: 8, i18n: 8, appfamily: 6, branddesk: 6, earn: 2, monetization: 2, badges: 2, coupons: 12, promos: 12, accessdesk: 14, accounttools: 10, privacyctl: 10, creators: 2 };
export const part14 = (k: string): number => PAGE[spot(k)] ?? SUB[subOf(k)] ?? 0;
const of = (k: string) => PARTS14[part14(k) - 1] ?? 'Other';
export const MENU14: Menu = { parts: PARTS14, of, sub: subOf, subs: p => [...new Set(Object.keys(SECTION_OF).filter(k => of(k) === p).map(subOf))] };
export const subsWithoutPart = () => [...new Set(Object.keys(SECTION_OF).map(subOf))].filter(s => !SUB[s]);
