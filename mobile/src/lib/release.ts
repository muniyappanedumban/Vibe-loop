/** What a release does, as the server does it (main.py publish, routes_search2 loops). No imports. */
export const RELEASE_AS = 'public';
export const RELEASE_SAYS = 'Public: other people on VibeLoop can find this Loop’s title and template in search and see that it is yours. A release doesn’t show the drafts or reactions to anyone new.';
/** Older releases may carry a word that kept nobody out: the history says so. */
export const releasedAs = (v: unknown): string => (v === RELEASE_AS ? 'Public' : `Public (“${String(v || 'no choice').slice(0, 20)}” was chosen but never applied)`);
