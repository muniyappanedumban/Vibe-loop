// Glow's "Private account" and Hush's "Glow · private profile" are one switch: profile.social_private on the server (backend/app/private_account.py).
export type PrivateDeps = { call: (method: string, path: string, body?: any) => Promise<any>; account: () => string | null; show: (on: boolean, profile: any) => void };

/** What the server says. null: it can't be said (no answer, an answer without it, or another account by now). */
export async function readPrivate(d: PrivateDeps): Promise<boolean | null> {
  const me = d.account(); const r = await d.call('GET', '/me/profile').catch(() => null);
  return r && typeof r.social_private === 'boolean' && d.account() === me ? r.social_private : null;
}

/** Saves, and shows what the server answered, never what was asked for. Throws when it wasn't saved. */
export async function savePrivate(d: PrivateDeps, on: boolean): Promise<boolean | null> {
  const me = d.account(); const r = await d.call('PATCH', '/me/profile', { social_private: on });
  if (typeof r?.social_private !== 'boolean') throw new Error('Not saved. Please try again.');
  if (d.account() !== me) return null;      // it is the other account's: nothing to show here
  d.show(r.social_private, r); return r.social_private;
}
