// Product-page content for every Dendo app. Every feature below comes from the app's live Google Play listing
// (developer "DENDO"), fetched 2026-11-26. Stories are written from those facts — nothing is invented.
export type Graphic = 'order-flow' | 'kitchen' | 'rider' | 'route' | 'driver';
export type ProductPage = {
  id: string;
  title: string;
  description: string;
  tagline: string;
  story: string[];
  graphic: Graphic;
  highlights: { icon: string; title: string; body: string }[];
  steps: { title: string; body: string }[];
  forWho: string[];
  where?: string;
  pairsWith: string[];
};

export const PRODUCT_PAGES: ProductPage[] = [
  {
    id: 'dendo',
    title: 'Dendo — food delivery from your favourite local restaurants',
    description: 'Dendo is Dendo\'s food delivery app: order from nearby restaurants, track your order live from kitchen to doorstep, and pay with UPI, cards, wallets or cash.',
    tagline: 'Your favourite local food, at your door.',
    story: [
      'Dendo is where it all began. Dharmapuri was the first town Dendo served, with one idea: the food people love from their own local restaurants should be just a few taps away.',
      'Dendo was built as a system from day one. Customers order in the Dendo app, restaurants run their kitchens in Dendo Restaurant Partner, and riders deliver with Dendo Delivery Partner — so every order is tracked live, from confirmation to the doorstep.',
    ],
    graphic: 'order-flow',
    highlights: [
      { icon: 'store', title: 'Nearby restaurants', body: 'Biryani, South Indian, North Indian, pizza, burgers, desserts, beverages and everyday favourites.' },
      { icon: 'pin', title: 'Live order tracking', body: 'Follow your order from restaurant confirmation and preparation to pickup and delivery.' },
      { icon: 'spark', title: 'Quick checkout', body: 'Browse menus, add to cart, order in a few steps and reorder favourites easily.' },
      { icon: 'lock', title: 'Flexible payments', body: 'UPI, cards, wallets, net banking and cash on delivery.' },
      { icon: 'creator', title: 'Offers and savings', body: 'Discounts, combo deals and cashback offers on your favourite food.' },
      { icon: 'people', title: 'Supports local', body: 'Every order helps a local restaurant reach more customers.' },
    ],
    steps: [
      { title: 'Find', body: 'Discover nearby restaurants and browse their menus.' },
      { title: 'Order', body: 'Add dishes to your cart and pay the way you like.' },
      { title: 'Track', body: 'Watch your order move from kitchen to rider to you.' },
      { title: 'Enjoy', body: 'Rate it, and reorder your favourites in a tap.' },
    ],
    forWho: ['Food lovers', 'Families', 'Students', 'Office lunches'],
    where: 'Selected areas of Bengaluru, Coimbatore and Dharmapuri — with more on the way.',
    pairsWith: ['dendo-restaurant-partner', 'dendo-delivery-partner', 'nxa-ride'],
  },
  {
    id: 'dendo-restaurant-partner',
    title: 'Dendo Restaurant Partner — run your kitchen on Dendo',
    description: 'Dendo Restaurant Partner helps restaurants, cafés, hotels, bakeries and cloud kitchens manage orders, menus, hours and performance in one app.',
    tagline: 'Your kitchen, in control.',
    story: [
      'Behind every Dendo order is a kitchen that has to move fast. Dendo Restaurant Partner puts that kitchen in control: new orders arrive instantly, staff update status as food is prepared, and the menu stays accurate so customers always see what is really available.',
      'It is built for every kind of food business — from a neighbourhood bakery to a busy cloud kitchen — and it grows with them through order history and performance insights.',
    ],
    graphic: 'kitchen',
    highlights: [
      { icon: 'bell', title: 'Instant order alerts', body: 'New orders, status updates and important platform updates in real time.' },
      { icon: 'check', title: 'Order management', body: 'Accept, prepare and update orders; track active, completed and cancelled ones.' },
      { icon: 'studio', title: 'Menu control', body: 'Add items, edit names and prices, organise categories and mark items unavailable.' },
      { icon: 'store', title: 'Business settings', body: 'Update restaurant details, operating hours, service settings and location.' },
      { icon: 'dial', title: 'Performance tracking', body: 'Order history, daily performance and order trends.' },
      { icon: 'people', title: 'Built for food businesses', body: 'Restaurants, hotels, cafés, bakeries, cloud kitchens and fast-food outlets.' },
    ],
    steps: [
      { title: 'Receive', body: 'A new order arrives with an instant alert.' },
      { title: 'Accept', body: 'Check the details and accept it in a tap.' },
      { title: 'Prepare', body: 'Update the status as the kitchen works.' },
      { title: 'Hand over', body: 'A Dendo Delivery Partner picks it up.' },
    ],
    forWho: ['Restaurants', 'Cafés', 'Hotels', 'Bakeries', 'Cloud kitchens'],
    pairsWith: ['dendo', 'dendo-delivery-partner'],
  },
  {
    id: 'dendo-delivery-partner',
    title: 'Dendo Delivery Partner — deliver with Dendo',
    description: 'Deliver with Dendo full-time or part-time across Tamil Nadu and Karnataka. Zero joining fee, payouts twice a week, bonuses and 24/7 support.',
    tagline: 'Ride with Dendo. Be your own boss.',
    story: [
      'Riders are the last mile of every Dendo order. Dendo Delivery Partner is built to make that work fair and simple: free to join, paid twice a week, and clear about every trip and every rupee earned.',
      'Riders work full-time or part-time, see their trips and earnings on a simple dashboard, and can reach support day or night — by phone or on WhatsApp — whenever they are on the road.',
    ],
    graphic: 'rider',
    highlights: [
      { icon: 'download', title: 'Paid twice a week', body: 'Earnings go straight to your bank account two times every week.' },
      { icon: 'spark', title: 'Daily & weekly bonuses', body: 'Hit your delivery targets and earn extra.' },
      { icon: 'pin', title: 'Petrol allowance', body: 'Regular riders get help with petrol costs.' },
      { icon: 'check', title: 'Zero joining fee', body: 'Free to join — plus a Dendo bag and T-shirt for great work.' },
      { icon: 'dial', title: 'Simple dashboard', body: 'See your trips and exactly what you earned, plus a city leaderboard.' },
      { icon: 'help', title: '24/7 support', body: 'Call customer care any time or message on WhatsApp.' },
    ],
    steps: [
      { title: 'Sign up', body: 'Download the app and join for free.' },
      { title: 'Go online', body: 'Work when it suits you, full-time or part-time.' },
      { title: 'Deliver', body: 'Pick up from restaurants and deliver to customers.' },
      { title: 'Get paid', body: 'Payouts twice a week, straight to your bank.' },
    ],
    forWho: ['Full-time riders', 'Part-time riders', 'Students', 'Anyone with a two-wheeler'],
    where: 'Tamil Nadu and Karnataka.',
    pairsWith: ['dendo', 'dendo-restaurant-partner', 'nxa-ride-partner'],
  },
  {
    id: 'nxa-ride',
    title: 'Nxa Ride — cabs, autos, bikes, EVs and parcels',
    description: 'Nxa Ride by Dendo: book cabs, autos, bikes and EV rides or send parcels, with upfront fares, OTP-verified starts, live tracking and in-app SOS.',
    tagline: 'Every way to get around, in one app.',
    story: [
      'Nxa Ride brings Dendo\'s systems thinking to travel. One app covers the whole city: a cab for a long trip, an auto for a quick hop, a bike to beat traffic, an electric vehicle for a cleaner ride — or a parcel that needs to get across town.',
      'Safety and honesty are built in. You see an estimated fare before you book, share a START OTP to verify your driver before you step in, track the ride live and have an SOS button one tap away.',
    ],
    graphic: 'route',
    highlights: [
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
    pairsWith: ['nxa-ride-partner', 'dendo'],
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
    highlights: [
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
    pairsWith: ['nxa-ride', 'dendo-delivery-partner'],
  },
];

export const productPage = (id: string) => PRODUCT_PAGES.find(p => p.id === id);
