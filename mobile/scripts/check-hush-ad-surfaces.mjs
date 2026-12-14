// Owner decision 28 Nov 2026: Hush ads may appear only in the Hush chat LIST, Moods and Channels discovery (plus the
// business directory when it exists). Fails if a Hush ad shows up anywhere else, or inside a screen function whose
// name is a conversation, call, Vault/lock, payment, security, support or sign-in screen.
// Run: node scripts/check-hush-ad-surfaces.mjs
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../src');
const ALLOWED = { 'chat/screens/Chats.tsx': 'ChatListClassic', 'chat/screens/People.tsx': 'Vibes', 'chat/screens/Channels.tsx': 'Channels',
  'chat/screens/ChatListSimple.tsx': 'ChatListSimple', 'chat/screens/UpdatesSimple.tsx': 'UpdatesSimple' };   // the simple version's two lists: the same two places (hush_inbox, hush_moods), never inside a chat
// the one list screen per file (Chats.tsx: ChatListClassic, renamed by the appLayoutV2 split)
const FORBIDDEN_FN = /^(ChatRoom|Conversation|.*Call.*|Vault.*|.*Lock.*|.*Pay.*|Checkout|Wallet|.*Security.*|TwoFactor|Devices|Support|Help.*|SignIn|Recovery|Sealed.*)$/;
const bad = [];
const walk = d => fs.readdirSync(d, { withFileTypes: true }).forEach(e => {
  const p = path.join(d, e.name); if (e.isDirectory()) return walk(p); if (!/\.tsx?$/.test(e.name)) return;
  const rel = path.relative(root, p).split(path.sep).join('/'); if (rel === 'components/Sponsored.tsx') return;
  const src = fs.readFileSync(p, 'utf8');
  // useAd(variable) could smuggle a Hush place past the literal check: outside Sponsored.tsx every useAd must take a string literal
  for (const m of src.matchAll(/useAd\(\s*([^)'"\s][^)]*)\)/g)) bad.push(`${rel}: useAd(${m[1]}) must be called with a literal place`);
  if (!/HushSponsoredRow|useAd\(\s*['"]hush_/.test(src)) return;
  if (!(rel in ALLOWED)) { bad.push(`${rel}: Hush ads aren't allowed in this file`); return; }
  // which exported function contains each use?
  const fns = [...src.matchAll(/export (?:default )?function (\w+)/g)].map(m => ({ name: m[1], at: m.index }));
  for (const m of src.matchAll(/<HushSponsoredRow|useAd\(\s*['"]hush_/g)) {
    const fn = fns.filter(f => f.at < m.index).pop()?.name ?? '?';
    if (FORBIDDEN_FN.test(fn) || (ALLOWED[rel] && fn !== ALLOWED[rel])) bad.push(`${rel}: Hush ad inside ${fn}`);
  }
});
walk(root);
console.log(bad.length ? bad.join('\n') : 'Hush ad surfaces OK: chat list, Moods, Channels discovery only'); process.exit(bad.length ? 1 : 0);
