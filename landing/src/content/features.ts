// Feature content. Only capabilities that exist in the LoopVib app are described here
// (checked against the vibeloop repo — see docs/CONTENT_SOURCES.md). Nothing here is sample data.

export type Visual = { src: string; alt: string };
export type Feature = {
  slug: string;
  name: string;
  icon: string;
  tile: string;
  tagline: string;
  summary: string;
  whoFor: string;
  steps: string[];
  controls: string[];
  safety: string;
  visuals: Visual[];
  related: string[];
  faq?: { q: string; a: string }[];
  /** Built, but not yet on for everyone: the page and its card say so. */
  soon?: boolean;
};

const S = (file: string, alt: string): Visual => ({ src: `/screens/${file}.jpg`, alt });

export const FEATURES: Feature[] = [
  {
    slug: 'glow', name: 'Glow', icon: 'glow', tile: '#2bd9a8;--tile-ink:#0a0a0f',
    tagline: 'Be seen — on your terms.',
    summary: 'Glow is the public side of LoopVib. Share posts — photos, short videos, thoughts and polls — give cheers to what you love, become a follower of the people you like, and browse Find to discover new creators, #tags and local groups.',
    whoFor: 'Anyone who wants to share with friends, followers or the wider community.',
    steps: ['Make a post: a photo, short video, thought or poll.', 'Choose who can see it and who can comment.', 'Add #tags, @mentions or a place if you want to.', 'Open Find to discover people, tags and local groups.'],
    controls: ['Private profile with follow requests', 'Choose who can comment on your posts', 'Save posts for later', 'Give cheers and VibeMoji reactions', 'Pin posts to your profile', 'Share a post into a Hush chat', 'Report or block from any post or profile'],
    safety: 'Blocked accounts are filtered out of your home feed and search. Private profiles only show posts to approved followers, and reported posts go to LoopVib\'s moderation team.',
    visuals: [S('drift', 'The Find discovery grid in LoopVib, with search and #tag filters'), S('onboarding', 'The Glow welcome screen in LoopVib: Share your world. Let it glow.')],
    related: ['blinks', 'loops', 'feed-dial', 'echo'],
    faq: [{ q: 'Can I keep my Glow profile private?', a: 'Yes. With a private profile, only followers you approve can see your posts.' }],
  },
  {
    slug: 'hush', name: 'Hush', icon: 'hush', tile: '#0f5f6e',
    tagline: 'The quiet side, for the people who matter.',
    summary: 'Hush is the private side of LoopVib: one-to-one and group chats, message requests, voice notes, photos, videos, files and one-to-one voice and video calls. It has its own space and its own tab bar, so private conversations stay apart from Glow.',
    whoFor: 'Friends, family and small groups who want to talk privately.',
    steps: ['Find someone by their @ID.', 'If they don\'t know you yet, your message arrives as a request they can accept.', 'Chat with text, voice notes, photos, video, files and polls.', 'Start a voice or video call right from the chat.'],
    controls: ['Who can slide into your messages: everyone, group only or nobody', 'Ghost hours: hide your online status and typing', 'Hidden identity: only friends with your exact @ID can find you', 'Read receipts and typing indicators — on or off', 'Edit or unsend within a time window', 'View-once media and disappearing chats', 'Lock a chat on your device', 'Folders, pins, mute and archive'],
    safety: 'Message requests keep strangers out of your inbox until you accept. You can block or report from any chat.',
    visuals: [S('hush-privacy', 'Hush privacy settings in LoopVib: who can message you, last seen, ghost hours, read receipts and hidden identity')],
    related: ['moods', 'vault', 'hoods'],
    faq: [{ q: 'Can someone I don\'t know message me?', a: 'Their message arrives as a request. Nothing lands in your inbox until you accept, and you can limit who can message you in settings.' }],
  },
  {
    slug: 'blinks', name: 'Stories', icon: 'blinks', tile: '#a99bff;--tile-ink:#0a0a0f',
    tagline: 'Moments that don\'t have to stay forever.',
    summary: 'Stories are photos, videos and text moments that disappear after a set time. Share them with everyone or only your close circle, see who viewed them, and keep your favourites as pinned stories.',
    whoFor: 'People who want to share the everyday without it living on their profile.',
    steps: ['Capture a story or pick one from your gallery.', 'Add a lens, a poll or a place.', 'Share it with everyone or your close circle.', 'See who viewed it and read the replies.'],
    controls: ['Close-circle audience', 'Viewers list', 'Private replies', 'Archive and pinned stories'],
    safety: 'Stories expire automatically, replies reach only you, and blocked accounts can\'t see your stories.',
    visuals: [S('create-studio', 'Making a story in LoopVib: choose Story, add a photo or record, then pick a Vibe Lens')],
    related: ['glow', 'moods', 'vibe-studio'],
  },
  {
    slug: 'loops', name: 'Videos', icon: 'loops', tile: '#5b4cf5',
    tagline: 'Try it small before you go big.',
    summary: 'Videos has two sides. The video feed is a full-screen run of short videos. Drafts lets you share a draft with a small group you choose, read their reactions and a score, and then decide when to release it.',
    whoFor: 'Creators who want honest feedback before they publish, and anyone who loves short video.',
    steps: ['Start a test from a draft video or idea.', 'Invite a small group to react.', 'Read their reactions and your score.', 'Release it, rework it or archive it.'],
    controls: ['Choose exactly who sees a test post', 'Withdraw or archive a test at any time', 'Reactions are private to you'],
    safety: 'Test videos are only visible to the people you invite.',
    visuals: [S('new-loop', 'Starting a new test in LoopVib: title, opening hook, template, group size and minimum score')],
    related: ['vibe-studio', 'glow', 'echo'],
  },
  {
    slug: 'raji', name: 'RAJI', icon: 'spark', tile: '#2f6bff', soon: true,
    tagline: 'Your personal agent, 24/7.',
    summary: 'RAJI is the assistant inside LoopVib. Ask by typing or speaking: it sets reminders, remembers what you tell it, finds the right page, helps you write and translates messages. It asks before it sends, posts or pays, unless you made a rule for it.',
    whoFor: 'Anyone who wants a hand with everyday things, in Indian languages and mixed ones like Hinglish.',
    steps: ['Open RAJI from the menu or from Search.', 'Type your question, or tap Speak.', 'Read the answer, or what RAJI suggests doing.', 'Say yes before anything is sent, posted or changed.'],
    controls: ['You switch RAJI on or off for yourself', 'See and delete everything it remembers', 'Choose whether it may speak its answers', 'It shows a change to your settings before it makes it', 'Alerts for scams, fake links and threats'],
    safety: 'RAJI is automated and says so. It can make mistakes. Never give it a password, an OTP or a card number: it does not need them. It says when it does not know something.',
    visuals: [S('app/raji-light', 'RAJI in LoopVib: ask a question by typing or speaking'), S('app/raji-settings-dark', 'RAJI settings in LoopVib: what it may do for you')],
    related: ['hush', 'my-day', 'vibe-studio'],
    faq: [
      { q: 'Is RAJI available to everyone?', a: 'Not yet. It is being switched on step by step. If you do not see RAJI in the app, it has not reached you.' },
      { q: 'Does RAJI send messages by itself?', a: 'Only if you made a rule that lets it. Otherwise it writes a draft and waits for your tap.' },
      { q: 'Can I delete what RAJI remembers?', a: 'Yes. RAJI settings show everything it remembers, and you can delete any of it.' },
    ],
  },
  {
    slug: 'my-day', name: 'My Day', icon: 'wellbeing', tile: '#22b98c;--tile-ink:#0a0a0f', soon: true,
    tagline: 'Move, eat, rest. One calm page.',
    summary: 'My Day keeps your everyday health notes together: walks and activities, food and water, a habit check, how you feel, and reminders. What you note stays on your phone. LoopVib never sees it.',
    whoFor: 'Adults who want a simple daily routine without sharing their health data.',
    steps: ['Open My Day from Tools on your profile.', 'Start a walk, jog or ride, or note an activity.', 'Tap what you ate and drank.', 'Look back over your day, week or month.'],
    controls: ['Your notes stay on your phone', 'Delete all of it in one tap', 'Your place is read only between Start and Stop', 'Set your own step goal, or none', 'No ads on any My Day page'],
    safety: 'My Day gives general tips only. It is not a doctor. Workouts and yoga are shown only after a named person has checked them. For pain, pregnancy, illness or any medicine, see a doctor.',
    visuals: [S('app/my-day-light', 'My Day in LoopVib: walks, food, habits and reminders'), S('app/my-day-habits-dark', 'Habit check in My Day: five short questions and your own habits')],
    related: ['wellbeing', 'raji', 'travel'],
    faq: [
      { q: 'Is My Day available now?', a: 'Not yet. It is being switched on step by step.' },
      { q: 'Can LoopVib see my steps or meals?', a: 'No. They are kept on your phone and are never sent to us. If you lose the phone or remove the app, they are gone.' },
    ],
  },
  {
    slug: 'travel', name: 'Travel guide', icon: 'pin', tile: '#2bd9a8;--tile-ink:#0a0a0f',
    tagline: 'Plan the trip where your people already are.',
    summary: 'The Travel guide helps you plan a trip inside LoopVib. Pick a place in India and see an area guide, real places, official links for tickets and permits, and a day plan ordered by distance. The Vibe Map, one in-app map of India, is coming soon.',
    whoFor: 'Friends planning a weekend, families visiting a new town, and anyone who wants the practical facts before they set out.',
    steps: ['Open Travel and choose a place in India.', 'Read the area guide and any current alerts for that area.', 'Browse real places and open a place card for details.', 'Build a day plan; stops are ordered by distance so you waste less time on the road.', 'Open a stop in your maps app for directions.'],
    controls: ['You pick the place by hand; Travel never reads your phone\'s location', 'Distances are measured from the middle of the area you chose', 'Bookings happen on the official site, not inside LoopVib'],
    safety: 'Places come from open map data and official sources. LoopVib does not make up prices, ratings or reviews, and it links to official sites for bookings.',
    visuals: [],
    related: ['hush', 'hoods', 'glow'],
    faq: [
      { q: 'Is the Travel guide available everywhere?', a: 'It is being switched on area by area in India. If you do not see Travel in the app yet, it has not reached your area.' },
      { q: 'Can I book tickets inside LoopVib?', a: 'No. LoopVib shows the official link for tickets and permits, and you book on that site.' },
      { q: 'Does Travel use my location?', a: 'No. Travel never reads your phone\'s location. You choose the area, and distances are measured from the middle of that area.' },
      { q: 'What is the Vibe Map?', a: 'One in-app map of India for places and plans. It is not in the app yet; it is coming soon.' },
    ],
  },
  {
    slug: 'hoods', name: 'Local groups', icon: 'hoods', tile: '#ffc23d;--tile-ink:#0a0a0f',
    tagline: 'Your crowd, with house rules.',
    summary: 'Local groups are communities. Each one has topic rooms, a notice board, house rules and roles, so people who share an interest — or a town — have a place to gather.',
    whoFor: 'Clubs, fan groups, neighbourhoods, classmates and interest groups.',
    steps: ['Create an open or secret local group, or join one with an invite code.', 'Talk in topic rooms.', 'Pin announcements to the notice board.', 'Owners and moderators set house rules and member approval.'],
    controls: ['Open or secret local groups', 'Invite codes you can revoke', 'Owner and moderator roles', 'House rules members accept before joining', 'Approve new members before they join'],
    safety: 'Owners and moderators run their local group, anyone can report content to LoopVib\'s moderation team, and the team can act on a local group that breaks the rules.',
    visuals: [S('new-hood', 'Starting a local group in LoopVib: name, about and open or secret')],
    related: ['hush', 'glow', 'moods'],
  },
  {
    slug: 'moods', name: 'Moods', icon: 'moods', tile: '#d4ff3f;--tile-ink:#0a0a0f',
    tagline: 'Let your group know what you\'re up to.',
    summary: 'Moods are quick status updates — a photo, a video, a line of text or just a feeling — for the people in your group. They disappear after 24 hours.',
    whoFor: 'Close friends who want an easy way to stay in touch.',
    steps: ['Open Moods in Hush.', 'Share a photo, video, text or mood.', 'Your group sees it for 24 hours.', 'Friends can reply straight into a chat.'],
    controls: ['Shared with your group', 'Disappears after 24 hours', 'Delete a Mood at any time'],
    safety: 'Moods are shown to your group, not the public.',
    visuals: [S('new-mood', 'Creating a Mood in LoopVib: text, emoji or photo and video, with who-can-see-it choices')],
    related: ['hush', 'blinks'],
  },
  {
    slug: 'vibe-studio', name: 'Create', icon: 'studio', tile: '#17171f;--tile-ink:#d4ff3f',
    tagline: 'Where posts, stories and videos get made.',
    summary: 'Create is LoopVib\'s creation studio: shoot or pick media, add a Vibe Lens, give a video a one-tap Cinema Look, write a caption with #tags and @mentions, design festival posters in Festcraft, and save drafts to finish later.',
    whoFor: 'Everyone who posts, from first-timers to full-time creators.',
    steps: ['Choose Post, Thought or Story.', 'Shoot with the camera or pick from your gallery.', 'Add a Vibe Lens and a caption.', 'Post now or save it as a draft.'],
    controls: ['Vibe Lenses with original colour grades', 'Cinema Looks: Slow reveal, Quick cut, Golden hour, Night drive, Old reel, Festival reel', 'Festcraft posters and invitations', 'Captions with #tags and @mentions', 'Drafts', 'Tag a place only when you choose to'],
    safety: 'A location is only added when you tag a place yourself.',
    visuals: [S('create-studio', 'Create in LoopVib with Post, Thought and Story modes and Vibe Lenses')],
    related: ['loops', 'glow', 'blinks'],
  },
  {
    slug: 'festcraft', name: 'Festcraft', icon: 'spark', tile: '#ffc23d;--tile-ink:#0a0a0f',
    tagline: 'Posters and invitations for every celebration.',
    summary: 'Festcraft turns your own photo into a festival poster or invitation. Pick a template — Diwali, Holi, Pongal, Onam, Ugadi, Eid, Wedding or Birthday — add a headline, the date, time and place, and who it is from, then share it as a post.',
    whoFor: 'Families, friends, shops and communities sharing greetings and invitations.',
    steps: ['Open Create and choose Fest & design.', 'Pick a festival, wedding or birthday template.', 'Add your photo and up to three short lines of text.', 'Share it as a post or send it into Hush.'],
    controls: ['Eight original templates with their own colour presets', 'Your photo, your words — three editable lines', 'Switching template keeps the text you edited'],
    safety: 'Templates use original colour presets and your own photo, so what you share is yours.',
    visuals: [S('festcraft', 'A Diwali poster in Festcraft, with festival templates, a headline and your own details')],
    related: ['vibe-studio', 'glow', 'hush'],
  },
  {
    slug: 'vault', name: 'Hideaway', icon: 'vault', tile: '#0a0a0f',
    tagline: 'A private keep, just for you.',
    summary: 'Hideaway is a PIN-locked space inside Hush for the chats you want to keep to yourself. It has its own 6-digit PIN, separate from your phone lock, and a decoy PIN — and it opens with a long-press on the Hush title.',
    whoFor: 'Anyone who wants somewhere private for their own things.',
    steps: ['Choose a 6-digit Vault PIN.', 'Move the chats you want to hide into the Vault.', 'Long-press the Hush title and enter your PIN to open it.'],
    controls: ['Own 6-digit PIN, separate from your phone lock', 'Decoy PIN', 'Hidden from your chat list'],
    safety: 'Your Vault PIN can\'t be recovered by anyone — if you forget it, resetting the Vault moves its chats back to your normal list.',
    visuals: [S('hidden-vault', 'Setting up Hideaway in LoopVib: choose a 6-digit Vault PIN')],
    related: ['hush', 'personas'],
  },
  {
    slug: 'echo', name: 'Voice replies', icon: 'echo', tile: '#7c6cff',
    tagline: 'React with your voice.',
    summary: 'Voice replies lets you react to a post with a voice clip of up to 10 seconds — up to three voice replies per post — and the author gets a notification.',
    whoFor: 'People who\'d rather say it than type it.',
    steps: ['Open a post.', 'Hold to record a voice reaction of up to 10 seconds.', 'The author is notified.'],
    controls: ['Delete your own voice replies', 'Voice replies from blocked accounts are hidden'],
    safety: 'You only see voice replies on posts you\'re allowed to see.',
    visuals: [],
    related: ['glow', 'loops'],
  },
  {
    slug: 'feed-dial', name: 'Feed settings', icon: 'dial', tile: '#3d30e0',
    tagline: 'Turn your feed up or down.',
    summary: 'Feed settings lets you nudge what your Glow feed shows — more of some things, less of others — instead of leaving it all to the app.',
    whoFor: 'Anyone who wants more say over what they see.',
    steps: ['Open feed settings from Glow.', 'Turn up what you want more of and down what you want less of.', 'Your feed follows your settings.'],
    controls: ['Your settings stay on your account'],
    safety: 'Your feed settings are private to you.',
    visuals: [],
    related: ['glow', 'wellbeing'],
  },
  {
    slug: 'personas', name: 'Facets', icon: 'persona', tile: '#ddf8ef;--tile-ink:#0f5f6e',
    tagline: 'One account, the right face for each audience.',
    summary: 'Facets let you show different profile details to different people: a public face for everyone, an inner-circle face for close friends, and a work face for people on your work list.',
    whoFor: 'People who want to keep friends, followers and work contacts apart without juggling accounts.',
    steps: ['Set up your public face.', 'Turn on an inner-circle face and choose who sees it.', 'Turn on a work face for your work list.', 'Each person sees the face meant for them.'],
    controls: ['Public, inner-circle and work faces', 'Switch any face off'],
    safety: 'People only see the face meant for them.',
    visuals: [],
    related: ['glow', 'hush', 'vault'],
  },
  {
    slug: 'wellbeing', name: 'Wellbeing', icon: 'wellbeing', tile: '#ecebfe;--tile-ink:#3d30e0',
    tagline: 'Your time, your rules.',
    summary: 'Wellbeing tools help you use LoopVib on your own terms: see your time in the app, set a daily limit, get take-a-break reminders, set a bedtime and switch on quiet mode.',
    whoFor: 'Everyone.',
    steps: ['Open Wellbeing in settings.', 'See your time in the app over the last 7 days.', 'Set a daily limit, break reminders or a bedtime.', 'Turn on quiet mode or a once-a-day digest.'],
    controls: ['Daily time limit', 'Take-a-break reminders', 'Bedtime window', 'Quiet mode and notification quiet hours', 'Choose which pings you get', 'Daily digest instead of every notification'],
    safety: 'Your wellbeing data is shown only to you.',
    visuals: [S('wellbeing', 'The Wellbeing screen in LoopVib with daily limit, break reminder and bedtime options'), S('notifications', 'Notification settings in LoopVib with per-category pings and quiet hours')],
    related: ['feed-dial', 'personas'],
  },
];

export const featureBySlug = (slug: string) => FEATURES.find(f => f.slug === slug);
export const ECOSYSTEM = FEATURES.map(f => f.slug);
