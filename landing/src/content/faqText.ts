// Single source for FAQ answers: rendered on the site (src/content/faq.tsx) and emitted as FAQPage structured data.
import { COMPANY } from './company';

export type FaqItem = { q: string; a: string; link?: { to: string; label: string } };

export const HOME_FAQ_TEXT: FaqItem[] = [
  { q: 'What is VibeLoop?', a: 'VibeLoop is a social app with a public side and a private side. Glow is for posts and discovery, Hush is for private chats and calls, and Loops, Blinks, Hoods and Moods cover short video, disappearing moments, communities and status updates.', link: { to: '/features', label: 'See all features' } },
  { q: 'Who makes VibeLoop?', a: 'VibeLoop is a product of Dendo, crafted in Dharmapuri, Tamil Nadu.', link: { to: '/about', label: 'About Dendo' } },
  { q: 'What is Dendo?', a: 'Dendo is a technology company from Dharmapuri, Tamil Nadu, founded in April 2024 by Muniyappan Edumban. It makes the Dendo food-delivery app, Nxa Ride for rides and parcels, partner apps for restaurants, delivery partners and drivers — and VibeLoop.', link: { to: '/products', label: 'All Dendo apps' } },
  { q: 'Who founded Dendo?', a: 'Dendo was founded in April 2024 by Muniyappan Edumban, an engineer with a B.Tech from Sri Krishna College of Technology and an M.Tech from PES University.', link: { to: '/about#founder', label: 'Meet the founder' } },
  { q: 'Is VibeLoop for creators?', a: 'Yes. Looplab lets you test a draft with a small group before publishing, and creator profiles support collaborations, vouches and insights.', link: { to: '/creators', label: 'For creators' } },
  { q: 'Can businesses use VibeLoop?', a: 'Yes — share what you do in Glow, build a Hood for your community and work with creators.', link: { to: '/business', label: 'For businesses' } },
  { q: 'How does Hush work?', a: 'Hush is VibeLoop\'s private messaging space: one-to-one and group chats, message requests, voice notes, files, and voice and video calls. It has its own tab bar, so private conversations stay apart from Glow.', link: { to: '/features/hush', label: 'More about Hush' } },
  { q: 'What are Glow, Loops and Hoods?', a: 'Glow is where you post and discover. Loops is for short video and for testing drafts with a small group. Hoods are communities with topic rooms and moderators.', link: { to: '/features', label: 'See all features' } },
  { q: 'How do privacy controls work?', a: 'You can make your profile private, choose who can message you, hide your last-seen, turn off read receipts, use Facets, block and report, download your data and delete your account.', link: { to: '/safety', label: 'Safety and privacy' } },
  { q: 'Is VibeLoop available on mobile?', a: 'VibeLoop is built for Android and iPhone. Dendo\'s other apps — Dendo, Nxa Ride and the partner apps — are on Google Play and the App Store.', link: { to: '/products', label: 'Get Dendo apps' } },
  { q: 'How do I sign in to VibeLoop?', a: 'Enter your phone number or email and we send you a one-time code — no password needed. You can also sign in with your @ID, and approve a new device from one you already use.', link: { to: '/safety', label: 'Account security' } },
  { q: 'What new names does VibeLoop use?', a: 'VibeLoop has its own words: Glows instead of likes, Fans instead of followers, Whispers instead of DMs, the Stream instead of a feed, Roam to explore, Glints for saved Blinks, Facets for profile faces and Hideaway for your private chats.' },
  { q: 'How can I contact support?', a: `Email ${COMPANY.email} or use the contact page. If you're in danger, call 112.`, link: { to: '/contact', label: 'Contact us' } },
];

export const HELP_FAQ_TEXT: FaqItem[] = [
  { q: 'How do I delete my account?', a: 'In the app, open your account settings and choose Delete account. You\'re signed out and your account is hidden at once, and there\'s a waiting time and a review before it\'s erased, in case you change your mind.' },
  { q: 'How do I download my data?', a: 'In the app, open your account settings and choose Download my data.' },
  { q: 'How do I report someone?', a: 'Open their profile, post or chat, tap the menu and choose Report. You can block them from the same menu.' },
  { q: 'How do I keep my profile private?', a: 'Turn on private profile in your privacy settings. Only Fans you approve will see your Drops.', link: { to: '/features/glow', label: 'About Glow' } },
  { q: 'Who can see my Blinks and Moods?', a: 'Blinks go to everyone or your close circle — your choice — and disappear after a set time. Moods are shown to your Squad for 24 hours.', link: { to: '/features/blinks', label: 'About Blinks' } },
  { q: 'How do I order food or book a ride?', a: 'Use the Dendo app for food delivery and Nxa Ride for cabs, autos, bikes, EVs and parcels. Both are on Google Play and the App Store.', link: { to: '/products', label: 'Get the apps' } },
];
