import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
// Owner 19 Dec: icons come from our own set (Icon / SkyGlyph), one stroke style, never emoji. Emoji stay only where they are the
// content itself (reactions, stickers, quick replies) or a SkyGlyph fallback. This list may only shrink.
const ALLOW = new Set([
  'src/chat/BlinkReplyBar.tsx',
  'src/chat/ChannelThread.tsx',
  'src/chat/StatusMark.tsx',
  'src/chat/media.tsx',
  'src/chat/screens/Channels.tsx',
  'src/components/AudioPost.tsx',
  'src/components/BlinkStickers.tsx',
  'src/components/Look360.tsx',
  'src/components/MediaEditor.tsx',
  'src/components/MediaViewer.tsx',
  'src/components/ProfileHero.tsx',
  'src/components/RajiCallLayer.tsx',
  'src/components/SkyGlyph.tsx',
  'src/components/TopicsBar.tsx',
  'src/lib/businessMore.ts',
  'src/lib/games5/content.ts',
  'src/lib/momentScenes.ts',
  'src/screens/Addons.tsx',
  'src/screens/BrandDrops.tsx',
  'src/screens/Business.tsx',
  'src/screens/BusinessMore.tsx',
  'src/screens/Connect.tsx',
  'src/screens/FindByNumber.tsx',
  'src/screens/FollowList.tsx',
  'src/screens/Games5c.tsx',
  'src/screens/GetStarted.tsx',
  'src/screens/Hub.tsx',
  'src/screens/Jobs.tsx',
  'src/screens/LifeReel.tsx',
  'src/screens/LiveRoom.tsx',
  'src/screens/Onboarding.tsx',
  'src/screens/Payments.tsx',
  'src/screens/PosterMaker.tsx',
  'src/screens/SearchAll.tsx',
  'src/screens/SettingsFinder.tsx',
  'src/screens/SignIn.tsx',
  'src/screens/Social.tsx',
  'src/screens/SupportTickets.tsx',
  'src/screens/extras/B11.tsx',
  'src/screens/extras/B13.tsx',
  'src/screens/extras/B14.tsx',
  'src/screens/extras/B16.tsx',
  'src/screens/extras/B17.tsx',
  'src/screens/extras/B2.tsx',
  'src/screens/extras/B3.tsx',
  'src/screens/extras/B4.tsx',
  'src/screens/extras/B6.tsx',
  'src/screens/extras/B7.tsx',
  'src/screens/extras/B8.tsx',
  'src/screens/extras/B9.tsx',
  'src/screens/pro/Pro.tsx',
  'src/screens/shop/Product.tsx',
]);
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u;
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = `${d}/${f}`; return statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(f) ? [p] : []; });
test('no emoji or old glyph used as an icon outside the allow-list', () => {
  const bad = walk('src').filter(f => !ALLOW.has(f) && EMOJI.test(readFileSync(f, 'utf8')));
  assert.deepEqual(bad, []);
});
