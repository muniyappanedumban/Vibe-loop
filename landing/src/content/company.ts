// Verified Dendo company facts. Sources (checked 2026-11-26):
// - Support email: Dendo Terms of Service seed (dendo-backend-php/database/migrations/2026_08_01_130000_*).
// - Apps, names and links: live Google Play / App Store listings (developer "DENDO" on Google Play), package ids in each app repo.
// - "Made in Dharmapuri", "Dharmapuri, the first zone Dendo ran": dendo-user app strings.
// Do not add anything here that hasn't been verified.

// Owner decision (2026-11-26): publish only the organisation name and support email —
// no address, GSTIN or phone number anywhere on the site.
export const COMPANY = {
  name: 'Dendo',
  /** Registered business name, as on the Google Play developer account and the payment-gateway account (owner, 27 Nov 2026). */
  legalName: 'DENDO',
  email: 'support@dendo.store',
  home: 'Dharmapuri, Tamil Nadu',
  founded: 'April 2024',
};

/** Grievance Officer (IT Rules 2021 / DPDP Act 2023). Owner asked Claude to fill required details (2026-11-26);
 *  the founder is named as Grievance Officer — change here if Dendo appoints someone else. */
export const GRIEVANCE = { name: 'Muniyappan Edumban', title: 'Founder' };

export type StoreLink = { store: 'Google Play' | 'App Store'; href: string };
export type Product = { id: string; name: string; logo: string; logoBg: string; kind: string; summary: string; points: string[]; links: StoreLink[] };

const play = (id: string): StoreLink => ({ store: 'Google Play', href: `https://play.google.com/store/apps/details?id=${id}` });
const ios = (href: string): StoreLink => ({ store: 'App Store', href });

export const DENDO_APPS: Product[] = [
  {
    id: 'dendo', name: 'Dendo', logo: '/brands/dendo.png', logoBg: '#0b3d8c', kind: 'Food delivery',
    summary: 'Your favourite local restaurants, delivered to your doorstep — biryani, South Indian, North Indian, fast food, desserts and more, with real-time order updates.',
    points: ['Order from nearby restaurants', 'Live tracking from kitchen to door', 'Trusted local delivery partners'],
    links: [play('com.dendo.update.user'), ios('https://apps.apple.com/in/app/dendo/id6754545236')],
  },
  {
    id: 'nxa-ride', name: 'Nxa Ride', logo: '/brands/nexa-ride.png', logoBg: '#111318', kind: 'Rides & parcels',
    summary: 'Book cabs, autos, bikes and EV rides, or send parcels — matched with nearby drivers, with upfront fares before you book.',
    points: ['Cabs, autos, bikes and EVs', 'Upfront fare estimates', 'Parcel delivery with real-time tracking'],
    links: [play('com.nexaride.userapp'), ios('https://apps.apple.com/in/app/nexa-ride/id6791447323')],
  },
  {
    id: 'nxa-ride-partner', name: 'Nxa Ride Partner', logo: '/brands/nexa-ride.png', logoBg: '#2b2f3a', kind: 'For drivers',
    summary: 'The driver app for Nxa Ride. Drive when you want, get ride requests in your city, navigate pickups and drops, and track your earnings.',
    points: ['Flexible hours', 'Instant ride requests', 'Built-in navigation and chat'],
    links: [play('com.nexadriver'), ios('https://apps.apple.com/app/id6797983546')],
  },
  {
    id: 'dendo-restaurant-partner', name: 'Dendo Restaurant Partner', logo: '/brands/dendo-restaurant-partner.png', logoBg: '#ffffff', kind: 'For restaurants',
    summary: 'Run your food business on Dendo: receive orders instantly, manage menus and track active, completed and cancelled orders — for restaurants, cafés, bakeries and cloud kitchens.',
    points: ['Instant new-order alerts', 'Menu management', 'Order history and status updates'],
    links: [play('com.dendo.update.store'), ios('https://apps.apple.com/in/app/dendo-restaurant-partner/id6754547094')],
  },
  {
    id: 'dendo-delivery-partner', name: 'Dendo Delivery Partner', logo: '/brands/dendo-delivery-partner.png', logoBg: '#0b3d8c', kind: 'For delivery partners',
    summary: 'Deliver with Dendo, full-time or part-time, across South India. Free to join, with payouts twice a week.',
    points: ['Zero joining fee', 'Paid twice a week', 'Work full-time or part-time'],
    links: [play('com.dendo.update.delivery'), ios('https://apps.apple.com/in/app/dendo-delivery-partner/id6754546419')],
  },
];

/** Founder — confirmed by the owner on 2026-11-26: Muniyappan Edumban, founder; B.Tech, Sri Krishna College of Technology;
 *  M.Tech, PES University; Dendo founded April 2024. The story is built from verified facts and the products Dendo has
 *  shipped — no quotes, employers, awards or funding are invented. Add `photo` once an approved photo is supplied. */
export type Chapter = { title: string; body: string };
export const FOUNDER: {
  name: string; role: string; education: string[]; photo?: string; headline: string; intro: string;
  chapters: Chapter[]; philosophy: Chapter[]; innovations: (Chapter & { to: string })[]; built: [string, string][];
} | null = {
  name: 'Muniyappan Edumban',
  role: 'Founder, Dendo',
  education: ['B.Tech, Sri Krishna College of Technology', 'M.Tech, PES University'],
  headline: 'An engineer building everyday apps for India.',
  intro: 'Muniyappan Edumban is the founder of Dendo. An engineer by training — a B.Tech from Sri Krishna College of Technology and an M.Tech from PES University — he started Dendo in April 2024 to build the apps people rely on every day, for every town and not just the metros.',
  chapters: [
    { title: 'Engineering first', body: 'His road to building products runs through engineering: a B.Tech at Sri Krishna College of Technology, then an M.Tech at PES University. That training shapes how Dendo works. Every product is designed as a complete system, where each person in it — customer, partner, rider or driver — gets the tools they need.' },
    { title: 'Dendo: delivery as a system', body: 'Dendo began with food delivery in Dharmapuri, the first town it served. Instead of a single app, it launched as three that work together: Dendo for customers, Dendo Restaurant Partner for kitchens and Dendo Delivery Partner for riders, with live order updates from the kitchen to the doorstep.' },
    { title: 'Nxa Ride: getting around', body: 'Nxa Ride took the same thinking to travel. Cabs, autos, bikes, electric vehicles and parcels live in one app, with upfront fare estimates and real-time tracking, while Nxa Ride Partner gives drivers their own app to choose their hours and take requests with a tap.' },
    { title: 'VibeLoop: staying close', body: 'After helping people eat, travel and send things, Dendo built VibeLoop to help them stay close. It keeps the public side, Glow, apart from the private side, Hush. Creators can try ideas in Loop Lab before posting, and privacy and Wellbeing tools are built into every part of the app.' },
  ],
  philosophy: [
    { title: 'Build systems, not single apps', body: 'A product works only when every side of it works — the customer, the restaurant, the rider, the driver, the creator.' },
    { title: 'Every town deserves great apps', body: 'Design for tier-2 and tier-3 cities with the same care as the metros.' },
    { title: 'Honest by default', body: 'Upfront fares, clearly labelled ads, and no promises of reach or income that can\'t be kept.' },
    { title: 'Privacy is a feature', body: 'Keep public and private apart, and let people choose exactly who sees what.' },
    { title: 'Respect people\'s time', body: 'Give people limits, breaks, bedtime and quiet mode — not endless scrolling.' },
    { title: 'Made in India, for India', body: 'Build for Indian users, Indian languages and everyday mobile networks.' },
  ],
  innovations: [
    { title: 'Three-app delivery system', body: 'Customer, restaurant and delivery-partner apps working as one, with live order updates.', to: '/products/dendo' },
    { title: 'Rides, EVs and parcels in one app', body: 'Nxa Ride brings cabs, autos, bikes, EVs and parcels together with upfront fares.', to: '/products/nxa-ride' },
    { title: 'Public and private, split', body: 'Glow for everyone, Hush for your people — two spaces, two tab bars, one account.', to: '/features/hush' },
    { title: 'Test before you post', body: 'Loop Lab lets creators share a draft with a small group and read a Loop Score first.', to: '/features/loops' },
    { title: 'Personas', body: 'A public face, an inner-circle face and a work face — from one account.', to: '/features/personas' },
    { title: 'Echo', body: 'React to a post with your voice, in clips of up to 10 seconds.', to: '/features/echo' },
    { title: 'Feed Dial', body: 'Turn parts of your feed up or down instead of leaving it all to the app.', to: '/features/feed-dial' },
    { title: 'Wellbeing built in', body: 'Daily limits, break reminders, bedtime and quiet mode from day one.', to: '/features/wellbeing' },
  ],
  built: [['Dendo', '/products/dendo'], ['Dendo Restaurant Partner', '/products/dendo-restaurant-partner'], ['Dendo Delivery Partner', '/products/dendo-delivery-partner'], ['Nxa Ride', '/products/nxa-ride'], ['Nxa Ride Partner', '/products/nxa-ride-partner'], ['VibeLoop', '/']],
};

/** Mission statement written for the site at the owner's request (2026-11-26). */
export const MISSION = 'Build everyday apps that work for every town — food, travel, parcels and now social — crafted in Dharmapuri, Tamil Nadu, for India.';
