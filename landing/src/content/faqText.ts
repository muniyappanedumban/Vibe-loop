// Single source for FAQ answers: rendered on the site (src/content/faq.tsx) and emitted as FAQPage structured data.
import { COMPANY } from './company';

/** `id`: the short name staff use for a question the website was built with (admin Websites → Questions and answers). It never changes, also when the words do. */
export type FaqItem = { id?: string; q: string; a: string; link?: { to: string; label: string } };

export const HOME_FAQ_TEXT: FaqItem[] = [
  { id: 'what', q: 'What is LoopVib?', a: 'LoopVib is a social app with a public side and a private side. Glow is for posts and discovery, Hush is for private chats and calls, and videos, stories, local groups and Moods cover short video, disappearing moments, communities and status updates.', link: { to: '/features', label: 'See all features' } },
  { id: 'makers', q: 'Who makes LoopVib?', a: 'A small team in Dharmapuri, Tamil Nadu.', link: { to: '/about', label: 'About LoopVib' } },
  { id: 'creators', q: 'Is LoopVib for creators?', a: 'Yes. Drafts lets you test a draft with a small group before publishing, and creator profiles support collaborations, vouches and insights.', link: { to: '/creators', label: 'For creators' } },
  { id: 'business', q: 'Can businesses use LoopVib?', a: 'Yes — share what you do in Glow, build a local group for your community and work with creators.', link: { to: '/business', label: 'For businesses' } },
  { id: 'hush', q: 'How does Hush work?', a: 'Hush is LoopVib\'s private messaging space: one-to-one and group chats, message requests, voice notes, files, and voice and video calls. It has its own tab bar, so private conversations stay apart from Glow.', link: { to: '/features/hush', label: 'More about Hush' } },
  { id: 'places', q: 'What are Glow, Videos and Local groups?', a: 'Glow is where you post and discover. Videos is for short video and for testing drafts with a small group. Local groups are communities with topic rooms and moderators.', link: { to: '/features', label: 'See all features' } },
  { id: 'privacy', q: 'How do privacy controls work?', a: 'You can make your profile private, choose who can message you, hide your last-seen, turn off read receipts, use Facets, block and report, download your data and delete your account.', link: { to: '/safety', label: 'Safety and privacy' } },
  { id: 'mobile', q: 'Is LoopVib available on mobile?', a: 'Yes. LoopVib is ready for Android; the page Get the app says when the iPhone app is out. Our other apps, NXA Ride and NXA Ride Partner, are ready for Android and iPhone.', link: { to: '/products', label: 'Get our other apps' } },
  { id: 'sign-in', q: 'How do I sign in to LoopVib?', a: 'Enter your phone number or email and we send you a one-time code — no password needed. You can also sign in with your @ID, and approve a new device from one you already use.', link: { to: '/safety', label: 'Account security' } },
  { id: 'words', q: 'What words does LoopVib use?', a: 'Plain ones: posts, stories, videos, followers, messages and local groups. Glow is the public side and Hush is the private side.' },
  { id: 'support', q: 'How can I contact support?', a: `Email ${COMPANY.email} or use the contact page. If you're in danger, call 112.`, link: { to: '/contact', label: 'Contact us' } },
];

export const HELP_FAQ_TEXT: FaqItem[] = [
  { id: 'delete-account', q: 'How do I delete my account?', a: 'In the app, open your account settings and choose Delete account. You\'re signed out and your account is hidden at once, and there\'s a waiting time and a review before it\'s erased, in case you change your mind.' },
  { id: 'download-data', q: 'How do I download my data?', a: 'In the app, open your account settings and choose Download my data.' },
  { id: 'report', q: 'How do I report someone?', a: 'Open their profile, post or chat, tap the menu and choose Report. You can block them from the same menu.' },
  { id: 'private-profile', q: 'How do I keep my profile private?', a: 'Turn on private profile in your privacy settings. Only followers you approve will see your posts.', link: { to: '/features/glow', label: 'About Glow' } },
  { id: 'stories-moods', q: 'Who can see my stories and Moods?', a: 'Stories go to everyone or your close circle — your choice — and disappear after a set time. Moods are shown to your group for 24 hours.', link: { to: '/features/blinks', label: 'About stories' } },
  { id: 'ride', q: 'How do I book a ride?', a: 'Use NXA Ride for cabs, autos, bikes, EVs and parcels. It is ready for Android and iPhone.', link: { to: '/products', label: 'Get the apps' } },
];
