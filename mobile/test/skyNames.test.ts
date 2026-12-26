import { readFileSync } from 'node:fs';
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { skyName, SKY_NAMES, LEXICON, TERMS } from '../src/lib/lexicon';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// R190 names (owner 12 Dec): plain English while Skyline is ON; display only.
test('whole labels map to plain English', () => {
  assert.equal(skyName('Hub'), 'Home'); assert.equal(skyName('Drift'), 'Find'); assert.equal(skyName('You'), 'Me');
  assert.equal(skyName('Flicks'), 'Videos'); assert.equal(skyName('New Drop'), 'New Post'); assert.equal(skyName('Search people, Drops, #tags'), 'Search people, Posts, #tags'); assert.equal(skyName('Adforge'), 'Ads Manager'); assert.equal(skyName('My Stash'), 'My Shop');
});
test('inside copy only coined words change; everyday words stay', () => {
  assert.equal(skyName('Share to Flicks'), 'Share to Videos');
  assert.equal(skyName('You have 3 Updates'), 'You have 3 Updates');
  assert.equal(skyName('Glow'), 'Glow');   // the app's name is not touched
});
test('no other platform section names among the new names', () => {
  // "Story" was on this list until the owner chose it as the one word for it (13 Dec, Simple LoopVib preview): an everyday English word.
  const banned = /^(Reels?|Explore|Shorts|Snaps?|Feed|For You|Spaces|Duets?|Streaks?|Highlights|Discover|Status|Communities|Threads)$/;
  for (const v of Object.values(SKY_NAMES)) assert.doesNotMatch(v, banned, v);
  void LEXICON; void TERMS;
});
test('owner 12 Dec: the last coined labels are plain too; Drop became Post on 13 Dec', () => {
  assert.equal(skyName('Pings'), 'Notifications'); assert.equal(skyName('Seek'), 'Search'); assert.equal(skyName('Kickoff'), 'New campaign');
  assert.equal(skyName('Seek people, Drops, #tags, Hoods…'), 'Search people, Posts, #tags, Local groups…');
  assert.equal(skyName('Your Blink'), 'Your Story'); assert.equal(skyName('Glowplus'), 'More in Glow'); assert.equal(skyName('New Drop'), 'New Post');
});
test('owner 13 Dec: the creator area reads in plain words, as a tile label and inside a sentence', () => {
  assert.equal(skyName('Makerspace'), 'Creator Studio'); assert.equal(skyName('Bag Check'), 'Earnings'); assert.equal(skyName('Flop Files'), 'Lessons');
  assert.equal(skyName('Brain Map'), 'What Works'); assert.equal(skyName('Cashout'), 'Withdraw'); assert.equal(skyName('New Loop'), 'New Post');
  assert.equal(skyName('Open Cashout to withdraw'), 'Open Withdraw to withdraw'); assert.equal(skyName('Loop'), 'Post');
});

test('the Make area reads in plain words', async () => {
  const { skyName } = await import('../src/lib/lexicon.ts');
  assert.equal(skyName('Vibeworks'), 'Create'); assert.equal(skyName('Memeforge'), 'Meme Maker'); assert.equal(skyName('Kiosk item'), 'Shop item');
  assert.equal(skyName('Soundlab'), 'Sounds'); assert.equal(skyName('Cutroom · several clips'), 'Video Editor · several clips');
});

test('the account area reads in plain words', async () => {
  const { skyName } = await import('../src/lib/lexicon.ts');
  assert.equal(skyName('Footprint'), 'Account Activity'); assert.equal(skyName('Knocks'), 'Follow Requests'); assert.equal(skyName('Guardrail'), 'Security');
  assert.equal(skyName('Lingo'), 'Language & Region'); assert.equal(skyName('Speak Up'), 'Report');
});

test('no coined Lexicon name is left under Skyline: unlisted ones fall back to the plain title they replaced', async () => {
  const { LEXICON, SKY_NAMES, skyName, skyTitle } = await import('../src/lib/lexicon.ts');
  for (const [plain, coined] of Object.entries(LEXICON)) { if (plain === coined) continue; const shown = skyTitle(coined, plain); assert.ok(shown === SKY_NAMES[coined] || shown in LEXICON, `${coined} -> ${shown}`); }
  assert.equal(skyName('Hideaway'), 'Hidden Vault'); assert.equal(skyName('Billbook'), 'Billing & invoices'); assert.equal(skyName('Helpdesk'), 'Help & Support');
  assert.equal(skyName('Send a Nudge now'), 'Send a Nudge now');   // inside a sentence: as written
});

test('notes under titles: the Lexicon words go back to plain ones', async () => {
  const { skyName, lexText } = await import('../src/lib/lexicon.ts');
  assert.equal(skyName(lexText('2 Followers · Explore more')), '2 Followers · Find more');
  assert.match(__RFS('src/components/UI.tsx', 'utf8'), /skyWords\(skyText\(/);
});

test('owner 13 Dec, the one word list: Story, Video, Post, Local group, Group; never LoopVib or "the loop"', () => {
  assert.equal(skyName('Hood'), 'Local group'); assert.equal(skyName('Start a Hood'), 'Start a Local group'); assert.equal(skyName('Squads'), 'Friends'); assert.equal(skyName('Squad only'), 'Friends only'); assert.equal(skyName('Clips'), 'Videos');
  assert.equal(skyName('Welcome to LoopVib'), 'Welcome to LoopVib'); assert.equal(skyName('Join the loop'), 'Join the loop'); assert.equal(skyName('Stay in the loop'), 'Stay in the loop');
  assert.equal(skyName('Loop'), 'Post'); assert.equal(skyName('Loop Battles'), 'Loop Battles');   // Loop and Clip change as a whole label only: inside a sentence they are also feature names
});

// 26 Dec, on the owner's phone: Tools said "Follow requests · Safehold", "Scheduled · Saved · Lovetrail", "Control Room"; Insights opened "Pulse Board", Question of the day "Daily Spark".
test('a list that joins several names says them as the pages do, and never a made-up word', async () => {
  const { skyTitle, lexName } = await import('../src/lib/lexicon.ts'); const { readFileSync } = await import('node:fs');
  const says = (l: string) => skyTitle(lexName(l), l);
  assert.deepEqual(['Privacy & Safety', 'Love Trail', 'Control Room', 'Hush Control Room', 'Pulse Board', 'Daily Spark', 'Star Box', 'Ring Log', 'Asset Locker', 'Level Up'].map(says),
    ['Privacy & Safety', 'My Reactions', 'Settings', 'Hush Settings', 'Insights', 'Question of the Day', 'Starred Messages', 'Call History', 'My Files', 'Learn']);
  for (const f of ['screens/MeSections.tsx', 'chat/screens/Me.tsx']) assert.doesNotMatch(readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8'), /lexName\(r\.label\)|lexName\(sec\./, f);
});
