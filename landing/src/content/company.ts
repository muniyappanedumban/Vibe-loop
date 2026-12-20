// Verified company facts (checked 2026-11-26). R111 (owner, 2 Dec 2026): the name of the parent company is not shown on the site;
// the earlier facts and the food-delivery apps are kept in landing/archive/r111/company.before-r111.ts.
// Do not add anything here that hasn't been verified.

// Owner decision (2026-11-26): publish only the organisation name and support email —
// no address, GSTIN or phone number anywhere on the site.
export const COMPANY = {
  name: 'LoopVib',
  /** Registered business name, as on the payment-gateway account (owner, 27 Nov 2026). R111a (owner, 2 Dec): the earlier
   *  registered name is not shown anywhere; OWNER TO CONFIRM the registered name the legal pages and invoices must carry. */
  legalName: 'LoopVib',
  email: 'support@dendo.store',
  home: 'Dharmapuri, Tamil Nadu',
};

/** Grievance Officer (IT Rules 2021 / DPDP Act 2023). Owner asked Claude to fill required details (2026-11-26);
 *  the law asks for a named officer — change here if someone else is appointed. */
export const GRIEVANCE = { name: 'Muniyappan Edumban', title: 'Grievance Officer' };

/** Owner, 17 Dec 2026: "A Product of Dendo" beside the logo. It replaces the R111 rule for these words only; scripts/check-brand.mjs allows exactly them. Admin > Websites can change both lines. */
export const MAKER = 'A product of DENDO';
/** Owner 19 Dec: the second brand line. */
export const MADE_IN = 'Made in India · Crafted in Dharmapuri';
export const TAGLINE = 'Post loud. Talk quiet. Stay in the loop.';

export type StoreLink = { store: 'Google Play' | 'App Store'; href: string };
export type Product = { id: string; name: string; logo: string; logoBg: string; kind: string; summary: string; points: string[]; links: StoreLink[] };

const play = (id: string): StoreLink => ({ store: 'Google Play', href: `https://play.google.com/store/apps/details?id=${id}` });
const ios = (href: string): StoreLink => ({ store: 'App Store', href });

/** The other apps the LoopVib team publishes (R111: the food-delivery apps are no longer listed). */
export const OTHER_APPS: Product[] = [
  {
    id: 'nxa-ride', name: 'NXA Ride', logo: '/brands/nexa-ride.png', logoBg: '#111318', kind: 'Rides & parcels',
    summary: 'Book cabs, autos, bikes and EV rides, or send parcels — matched with nearby drivers, with upfront fares before you book.',
    points: ['Cabs, autos, bikes and EVs', 'Upfront fare estimates', 'Parcel delivery with real-time tracking'],
    links: [play('com.nexaride.userapp'), ios('https://apps.apple.com/in/app/nexa-ride/id6791447323')],
  },
  {
    id: 'nxa-ride-partner', name: 'NXA Ride Partner', logo: '/brands/nexa-ride.png', logoBg: '#2b2f3a', kind: 'For drivers',
    summary: 'The driver app for NXA Ride. Drive when you want, get ride requests in your city, navigate pickups and drops, and track your earnings.',
    points: ['Flexible hours', 'Instant ride requests', 'Built-in navigation and chat'],
    links: [play('com.nexadriver'), ios('https://apps.apple.com/app/id6797983546')],
  },
];

/** No founder profile on the site (owner, 13 Dec 2026). Kept as null so the SEO builders that read it stay simple. */
export type Chapter = { title: string; body: string };
export const FOUNDER: null | { name: string; role: string; education: string[]; photo?: string; headline: string; intro: string; chapters: Chapter[]; philosophy: Chapter[]; innovations: Chapter[]; built: [string, string][] } = null;

/** Mission statement written for the site at the owner's request (2026-11-26). */
export const MISSION = 'Build everyday apps that work for every town — food, travel, parcels and now social — crafted in Dharmapuri, Tamil Nadu, for India.';
