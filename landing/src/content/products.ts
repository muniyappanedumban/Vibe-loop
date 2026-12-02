// Product-page content for the other apps the VibeLoop team publishes. Every feature below comes from the app's live Google Play
// listing, fetched 2026-11-26. R111: the three food-delivery app pages are in landing/archive/r111/products.before-r111.ts. Stories are written from those facts — nothing is invented.
export type Graphic = 'order-flow' | 'kitchen' | 'rider' | 'route' | 'driver';
export type ProductPage = {
  id: string;
  title: string;
  description: string;
  tagline: string;
  story: string[];
  graphic: Graphic;
  Glints: { icon: string; title: string; body: string }[];
  steps: { title: string; body: string }[];
  forWho: string[];
  where?: string;
  pairsWith: string[];
};

export const PRODUCT_PAGES: ProductPage[] = [
  {
    id: 'nxa-ride',
    title: 'Nxa Ride — cabs, autos, bikes, EVs and parcels',
    description: 'Nxa Ride: book cabs, autos, bikes and EV rides or send parcels, with upfront fares, OTP-verified starts, live tracking and in-app SOS.',
    tagline: 'Every way to get around, in one app.',
    story: [
      'Nxa Ride brings systems thinking to travel. One app covers the whole city: a cab for a long trip, an auto for a quick hop, a bike to beat traffic, an electric vehicle for a cleaner ride — or a parcel that needs to get across town.',
      'Safety and honesty are built in. You see an estimated fare before you book, share a START OTP to verify your driver before you step in, track the ride live and have an SOS button one tap away.',
    ],
    graphic: 'route',
    Glints: [
      { icon: 'pin', title: 'Cabs, autos, bikes & EVs', body: 'Choose the ride that fits the trip — including quiet, eco-friendly electric vehicles.' },
      { icon: 'download', title: 'Parcels', body: 'Send parcels, packages and documents with real-time tracking.' },
      { icon: 'check', title: 'Upfront pricing', body: 'See your estimated fare before you book. No surprises.' },
      { icon: 'lock', title: 'START OTP', body: 'Verify your driver with a secure OTP before the ride begins.' },
      { icon: 'shield', title: 'Emergency SOS', body: 'In-app emergency button and contact sharing.' },
      { icon: 'spark', title: 'UPI, cards or cash', body: 'Pay your way, then rate and tip your driver in the app.' },
    ],
    steps: [
      { title: 'Choose', body: 'Pick a cab, auto, bike, EV or parcel.' },
      { title: 'See the fare', body: 'Check the upfront estimate and book.' },
      { title: 'Verify', body: 'Share your START OTP with the driver.' },
      { title: 'Ride & track', body: 'Follow the trip live and pay your way.' },
    ],
    forWho: ['Daily commuters', 'Long trips', 'Quick errands', 'Small businesses sending parcels'],
    pairsWith: ['nxa-ride-partner'],
  },
  {
    id: 'nxa-ride-partner',
    title: 'Nxa Ride Partner — the app for drivers',
    description: 'Drive with Nxa: flexible hours, instant ride requests, built-in navigation, in-app chat, transparent earnings and fast bank payouts.',
    tagline: 'Drive on your terms.',
    story: [
      'Nxa Ride Partner was built in collaboration with drivers, for drivers. You decide when to go online; ride requests arrive in real time and you accept with a single tap.',
      'Everything a driver needs is in one place: step-by-step navigation to pickups and drops, secure chat with passengers, and a clear view of trips, daily income and wallet balance — with settlements straight to your bank.',
    ],
    graphic: 'driver',
    Glints: [
      { icon: 'wellbeing', title: 'Flexible schedule', body: 'Drive whenever you want — you control your hours.' },
      { icon: 'bell', title: 'Real-time bookings', body: 'Instant ride requests in your city, accepted with one tap.' },
      { icon: 'pin', title: 'Built-in navigation', body: 'Step-by-step routing for every pickup and drop.' },
      { icon: 'hush', title: 'In-app chat', body: 'Coordinate with passengers through secure real-time chat.' },
      { icon: 'dial', title: 'Transparent earnings', body: 'Ride statistics, daily income and wallet balance.' },
      { icon: 'download', title: 'Fast payouts', body: 'Request settlements straight to your bank account.' },
    ],
    steps: [
      { title: 'Download', body: 'Install Nxa Ride Partner.' },
      { title: 'Complete KYC', body: 'Upload your driving licence, vehicle RC and other documents.' },
      { title: 'Get verified', body: 'Our team checks your documents.' },
      { title: 'Go online', body: 'Start accepting rides.' },
    ],
    forWho: ['Cab drivers', 'Auto drivers', 'Bike riders', 'EV owners'],
    pairsWith: ['nxa-ride'],
  },
];

export const productPage = (id: string) => PRODUCT_PAGES.find(p => p.id === id);
