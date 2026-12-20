// One direct answer and real questions for each main page. The pages show them (components/Answers.tsx) and seo/structured.ts and seo/llms.ts read the same
// text, so search engines and AI answer sites never get a word that a visitor can't see. Only what the app does; no price, number, award or rating.
// Answers about a part with a switch must be true while it is on and while it is off.
import { featureBySlug } from './features';

export type QA = { q: string; a: string };
export type Answer = { ask: string; short: string; faq: QA[] };

const reach = (name: string): QA => ({ q: `Why can't I see ${name} in my app?`, a: `LoopVib switches new parts on for some people first. If ${name} isn't in your app yet, it has not reached you. Keep the app up to date; you don't need to do anything else.` });

export const ANSWERS: Record<string, Answer> = {
  '/': {
    ask: 'What is LoopVib?',
    short: 'LoopVib is a social app made in Dharmapuri, Tamil Nadu, with two sides in one account. Glow is the public side, where you post, watch short videos and discover people. Hush is the private side, where you chat and call. Stories, local groups, a travel guide and the assistant RAJI belong to the same app.',
    faq: [],      // the home page's own questions are in faqText.ts
  },
  '/features/glow': {
    ask: 'What is Glow?',
    short: 'Glow is the public side of LoopVib. You share photos, short videos, thoughts and polls there, follow people you like, and find new creators, tags and local groups in Find. You decide for each profile and post who can see it and who can comment.',
    faq: [
      { q: 'What can I post on Glow?', a: 'Photos, short videos, written thoughts and polls. You can add #tags, @mentions and a place.' },
      { q: 'How do people find my posts?', a: 'Through your followers\' feeds, through Find, and through the #tags you add. Nobody can promise you reach; how a post does depends on the people who see it.' },
      { q: 'Who can comment on my posts?', a: 'You choose. You can also hide comments with words you pick, and block or report anyone.' },
      { q: 'Does my location show on a post?', a: 'Only if you tag a place yourself. LoopVib does not add your place to a post on its own.' },
      { q: 'How is Glow different from Hush?', a: 'Glow is for everyone or your followers. Hush is for private chats and calls. Each has its own space and its own settings.' },
    ],
  },
  '/features/hush': {
    ask: 'How does Hush work?',
    short: 'Hush is the private side of LoopVib. You find a person by their @ID and write to them; if they don\'t know you yet, your message waits as a request until they accept. Then you can chat, send voice notes, photos and files, and start a voice or video call from the same chat.',
    faq: [
      { q: 'Can I hide that I am online?', a: 'Yes. Ghost hours hide your online status and typing. You can also switch read receipts and last seen off.' },
      { q: 'Can I take back a message?', a: 'Yes, for a limited time after sending you can edit or unsend it. You can also send a photo or video that opens only once, or use a chat whose messages disappear.' },
      { q: 'Can I lock a chat?', a: 'Yes. You can lock a chat on your phone. Hideaway is a separate space for private chats with its own PIN.' },
      { q: 'Are there ads in Hush?', a: 'No. There are no ads inside Hush conversations or calls.' },
      { q: 'Do people need my phone number to write to me?', a: 'No. People find you by your @ID. With hidden identity on, only someone who types your exact @ID can find you.' },
      { q: 'What can I do if somebody bothers me?', a: 'Block or report the person from the chat itself. You can also set that only your group, or nobody, can write to you.' },
    ],
  },
  '/features/raji': {
    ask: 'What is RAJI?',
    short: 'RAJI is the personal assistant inside LoopVib. You type or speak, and it sets reminders, helps you write, translates, finds the right page and answers questions. It asks before it sends, posts or pays, unless you made a rule that lets it.',
    faq: [
      { q: 'Which languages does RAJI understand?', a: 'RAJI is made for Indian languages and for mixed ones such as Hinglish.' },
      { q: 'Can RAJI make mistakes?', a: 'Yes. RAJI is automated and can be wrong. Check anything important, above all about health, money or the law.' },
      { q: 'Should I tell RAJI a password or an OTP?', a: 'Never. RAJI does not need a password, an OTP or a card number. Do not give them to anyone who asks.' },
      { q: 'Can I switch RAJI off?', a: 'Yes. You switch RAJI on or off for yourself in its settings.' },
    ],
  },
  '/features/shop': {
    ask: 'What is the VIBE STORE?',
    short: 'VIBE STORE is the name of the Shop inside LoopVib. You find products, food and shops near you, put things from more than one store in one cart, and follow the order until it reaches you. Sellers of every size can open a store, from a home cook to a clothes shop.',
    faq: [
      { q: 'Can I buy from more than one store at once?', a: 'Yes. One cart can hold things from several stores. Each store confirms its own part.' },
      { q: 'When is my order confirmed?', a: 'When the store says yes. Until then you can call the order off yourself.' },
      { q: 'Will I see the whole amount before I order?', a: 'Yes. You see the whole amount before you place the order.' },
      { q: 'What if something is wrong with my order?', a: 'Open the order and report the problem there. The report stays with that order, so you don\'t have to explain it twice.' },
      { q: 'Who can sell in the VIBE STORE?', a: 'Shops, home cooks, makers and other sellers. LoopVib looks at a store\'s details before it can sell.' },
      reach('the Shop'),
    ],
  },
  '/features/lift': {
    ask: 'How does Lift work?',
    short: 'Lift connects people who already drive somewhere with people who need to get there, on a bike, in an auto or in a car. You say where you start and where you want to go, see who can take you, and wait for the driver to say yes. A person on the way can also bring a parcel.',
    faq: [
      { q: 'Can a woman ask for a woman who drives?', a: 'Yes. You can ask for it when you look for a lift.' },
      { q: 'Are drivers checked?', a: 'Drivers have to give their papers before they can drive with Lift. Even so, use your own judgement, and call 112 if you are in danger.' },
      { q: 'Can I plan a lift for another day?', a: 'Yes. You can look for a lift now or plan one for later.' },
      { q: 'Is Lift open in every state?', a: 'No. The rules for lifts differ from state to state in India, so some kinds are not open everywhere.' },
      { q: 'Do I have to tip?', a: 'No. A thank-you for the driver is always your choice and never a must.' },
      reach('Lift'),
    ],
  },
  '/features/vibe-map': {
    ask: 'What is VibeMap?',
    short: 'VibeMap is the map of India inside LoopVib. It shows public places without leaving the app: a place named on a post, an event or a shop can open on it. You can keep a city on your phone and use its map without internet.',
    faq: [
      { q: 'Does VibeMap work without internet?', a: 'Yes, for a city you saved on your phone before. You can delete a saved city at any time.' },
      { q: 'Does VibeMap follow where I am?', a: 'It looks for places near you only when you ask it to.' },
      { q: 'Where do the places come from?', a: 'From open map data. LoopVib does not make up ratings or reviews.' },
      { q: 'Are private homes shown as places?', a: 'VibeMap shows public places only.' },
      { q: 'What is the difference between VibeMap and the Travel guide?', a: 'VibeMap finds and shows places. The Travel guide helps you plan a trip with an area guide, official links and a plan for the day.' },
      reach('VibeMap'),
    ],
  },
  '/creators': {
    ask: 'What does LoopVib offer creators?',
    short: 'LoopVib lets a creator test a draft with a small group before everyone sees it, make photos and videos in Create, and show the finished work on a profile with pinned posts. You can work with other creators on one post and see how your posts are doing.',
    faq: [
      { q: 'Do I need a special account to be a creator?', a: 'No. Every LoopVib account can post, use drafts and collaborate.' },
      { q: 'Who sees a draft I am testing?', a: 'Only the people you invite. It is not public until you release it.' },
      { q: 'Can I keep my work life separate?', a: 'Yes. Use Facets to show a work face to people on your work list and a different face to everyone else.' },
      { q: 'Who owns what I make?', a: 'You do. You own what you make and post.' },
      { q: 'Will LoopVib get me followers or income?', a: 'We don\'t promise reach, followers or income, and you should not trust anyone who does. LoopVib gives you tools; your audience decides.' },
      { q: 'How can I work with another creator?', a: 'Tag them as a collaborator on a post. Both names stand on the work, and people you worked with can vouch for you.' },
      { q: 'What can I use to make a post?', a: 'Create has a camera, Vibe Lenses, Cinema Looks for video, festival posters, captions and drafts you finish later.' },
    ],
  },
  '/business': {
    ask: 'How can a business use LoopVib?',
    short: 'A business can show what it does in Glow, run a local group for its regular customers and work with creators. In Ads Manager it can advertise to the right town instead of the whole country. One LoopVib account is enough to start.',
    faq: [
      { q: 'How do I start with my business?', a: 'Make a LoopVib account, share your first post and open a local group. Then set up a business account in Ads Manager if you want to advertise.' },
      { q: 'Can a small local shop use it?', a: 'Yes. Local groups, places on posts and adverts for one district or PIN code are made for exactly that.' },
      { q: 'Can several people look after one business?', a: 'Yes. In Ads Manager you invite colleagues and give each one a role.' },
      { q: 'Can I keep my private life apart?', a: 'Yes. With Facets, customers see your work face and friends see the rest.' },
      { q: 'Can I write to my customers in Hush?', a: 'Only to people who said yes or wrote to you first. Checked businesses can connect their own system with the Business Messaging API, which is open to some businesses so far.' },
      { q: 'Who helps me if I get stuck?', a: 'Our team. Write to us on the contact page and choose business.' },
    ],
  },
  '/advertisers': {
    ask: 'What is the LoopVib Ads Manager?',
    short: 'Ads Manager is where a business makes and follows its adverts on LoopVib, in the app or on a computer. You choose a goal, the people by place, language and interests, and how much a campaign may use. Our staff look at every campaign before it runs.',
    faq: [
      { q: 'Where do adverts appear on LoopVib?', a: 'On the public side, always marked as an ad. Never inside Hush chats or calls, and never in Hideaway.' },
      { q: 'Can I advertise in one town only?', a: 'Yes. You can choose a state, a district or a PIN code.' },
      { q: 'What can I not choose when I pick an audience?', a: 'Health, religion, caste, sexuality, political views and other sensitive things. Adverts are never aimed at anyone under 18.' },
      { q: 'What kinds of campaign are there?', a: 'Promote a post or your profile, ask for app installs, or collect leads with a form that people fill in with their consent.' },
      { q: 'How long until my advert runs?', a: 'It starts after our staff have looked at it. If something breaks a rule you are told what, and you can change it and send it again.' },
      { q: 'Can an agency look after several businesses?', a: 'Yes. You can switch between the businesses you manage, and each one stays separate.' },
    ],
  },
  '/safety': {
    ask: 'How does LoopVib keep you safe?',
    short: 'You decide who sees you, who can write to you and what you share. You can block or report from any profile, post or chat, see every device you are signed in on, download your data and delete your account. Reports go to a team of people.',
    faq: [
      { q: 'How old do I have to be to use LoopVib?', a: 'You must be 18 or older to create an account.' },
      { q: 'What happens after I report something?', a: 'Your report goes to the moderation team. They look at it and can remove the content or act on the account.' },
      { q: 'How do I keep strangers away?', a: 'Make your profile private and choose who can write to you. A message from someone you don\'t know waits as a request until you accept it.' },
      { q: 'How do I protect my account?', a: 'Turn on two-step sign-in, look at your list of devices now and then, and never share a one-time code. LoopVib tells you when a new device signs in.' },
      { q: 'Can I see what LoopVib knows about me?', a: 'Yes. Glassview shows what we hold about you. You can also download a copy of your data.' },
      { q: 'Whom do I call in danger?', a: 'In India call 112 for an emergency, 1930 for online fraud and 181 for the women helpline. Don\'t wait for an answer from us.' },
    ],
  },
};

/** Every question a page shows, in the order it shows them: the feature's own first. */
export function questionsOf(path: string): QA[] {
  const own = path.startsWith('/features/') ? featureBySlug(path.slice(10))?.faq ?? [] : [];
  return [...own, ...(ANSWERS[path]?.faq ?? [])];
}
