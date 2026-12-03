// R151: older app versions started with made-up people, posts, chats and money, and saved them on the phone. These are their ids, only so that a
// phone that is updated drops them. Nothing here is ever shown.
const row = (letter: string, n: number) => Array.from({ length: n }, (_, i) => letter + (i + 1));
const OLD: Record<string, string[]> = {
  creators: row('u', 6), posts: row('p', 8), sparks: row('s', 5), chats: row('c', 4), tribes: row('t', 6), lives: row('v', 3),
  loops: row('l', 3), txns: row('t', 6), assets: row('a', 5), notices: row('n', 4), clips: row('c', 5), insights: row('i', 3),
  following: row('u', 6), saved: row('p', 8), joined: row('t', 6),
};
const idOf = (x: any) => (typeof x === 'string' ? x : x?.id);
/** A saved store without the made-up rows. Everything a person made or the server sent has long ids and stays. */
export function withoutOldDemo<T>(saved: T): T {
  if (!saved || typeof saved !== 'object') return saved;
  const out: any = { ...saved };
  for (const k of Object.keys(OLD)) if (Array.isArray(out[k])) out[k] = out[k].filter((x: any) => !OLD[k].includes(idOf(x)));
  if (Array.isArray(out.published)) out.published = out.published.filter((p: any) => p?.tokenId !== 'tok_seed');
  if (Array.isArray(out.neverIdeas)) out.neverIdeas = out.neverIdeas.filter((t: any) => t !== 'Full-room desk pans over 60s');
  if (out.user?.handle === '@riya.makes') out.user = { ...out.user, name: '', handle: '' };
  if (typeof out.bio === 'string' && out.bio.startsWith('Comedy shorts about office chai life')) out.bio = '';
  return out;
}
