// Pages opened without the chat or the item they need (26 Dec, the visit of every page): a plain sentence, and no "Try again" that can't help.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('no page says "this my store"; the sentence fits every title', () => { const s = src('components/RouteGuard.tsx'); assert.match(s, /Nothing to show here\./); assert.doesNotMatch(s, /find this \$\{/); });
test('a chat tool opened without a chat offers no retry', () => { for (const n of [6, 7, 8, 9, 14, 15, 16, 17]) { const s = src(`screens/extras/B${n}.tsx`), w = s.slice(s.indexOf('const Wait ='), s.indexOf('</Card>', s.indexOf('const Wait ='))); assert.match(w, /err === 'Open this from a chat' \? null : <Btn/, `B${n}`); } });
test('pages of one item say so when the item is missing, never an empty page or a wait without end', () => {
  for (const [f, n] of [['chat/screens/Channels', 'Channel'], ['learn/LearnRoute', 'LearnRouteDetail'], ['screens/GlowCreator', 'LoopRules'], ['shop/StorePage', 'ShopStorePage'], ['chat/screens/HushPerson', 'HushPerson'], ['screens/Travel', 'TravelPlace'], ['engines/Draw', 'FairDraw'], ['screens/ShopVisits', 'ShopVisit'], ['screens/EchoChain', 'EchoChain'], ['screens/ForgeTeam', 'ForgeTeam'], ['screens/GlowCreator', 'ContactNote'], ['engines/PictureWords', 'PictureWords'], ['screens/BusinessCases', 'BusinessComplain']]) assert.match(src(`${f}.tsx`), new RegExp(`export const ${n} = withParams\\(${n}Page, `), n);
  assert.match(src('chat/screens/ChatGames.tsx'), /withVault\('ChatGameRoom', withParams\(ChatGameRoomScreen, /);
});
