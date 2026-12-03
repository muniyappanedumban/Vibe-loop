/** Block, restrict, follow, save, join, remind. An older server only turns over what is there: asked to block someone who is blocked already (a second tap, a retry after
 *  a lost answer, another device), it unblocks them. So the wanted state is sent ({on}; an older server ignores it) and the answer must say that it is so, else it is asked
 *  again, a few times. Nothing may be shown as done before this resolves. One request at a time per account, person and kind; whose it is is taken at the tap, and nothing
 *  more is sent once another account is active: call() would send it as theirs. Screens use lib/edge. */
export type EdgeKind = 'block' | 'restrict' | 'follow' | 'save' | 'join' | 'remind';
export type EdgeAnswer = { on: boolean; state?: string };
type Post = (path: string, body: { on: boolean }) => Promise<EdgeAnswer>;
export const EDGE_TRIES = 3;
const NOT: Record<EdgeKind, [string, string]> = {   // what it may be when it couldn't be confirmed: [wanted on, wanted off]
  block: ['They are NOT blocked as far as we know', 'They may still be blocked'], restrict: ['They are NOT restricted as far as we know', 'They may still be restricted'],
  follow: ['You may not be following', 'You may still be following'], save: ['It may not be saved', 'It may still be saved'], join: ['You may not have joined', 'You may still be a member'], remind: ['The reminder may be off', 'The reminder may still be on'],
};
export class Unconfirmed extends Error { constructor(kind: EdgeKind, want: boolean) { super(`Couldn’t confirm. ${NOT[kind][want ? 0 : 1]}. Please try again.`); } }
/** An older server turned over what was there: they WERE blocked, and our own request has just taken that off. Every ending but a confirmed "on" says so (a switch, a lost answer, a
 *  refusal); what kind of ending it was stays readable in the error's class and status. */
const TURNED = { block: 'They may be UNBLOCKED now. Please check.', restrict: 'They may be UNRESTRICTED now. Please check.' };
/** A request to follow a private account is what was wanted, too. */
const is = (kind: EdgeKind, a: EdgeAnswer): boolean => (kind === 'follow' ? a?.on === true || a?.state === 'following' || a?.state === 'requested' : a?.on === true);
const running = new Map<string, { want: boolean; p: Promise<EdgeAnswer> }>();
export class AccountChanged extends Error { constructor() { super('The account was changed, so this wasn’t finished. Please check and try again.'); } }
export function setEdgeFor(who: () => string | null, post: Post, kind: EdgeKind, id: string, want: boolean): Promise<EdgeAnswer> {
  const mine = who(); const k = JSON.stringify([mine, kind, id]); const now = running.get(k); if (now?.want === want) return now.p;   // a second tap: nothing is sent again
  const before: Promise<unknown> = now?.p ?? Promise.resolve();
  const p = before.catch(() => {}).then(async () => {
    let turned = false; const guards = want && (kind === 'block' || kind === 'restrict'); const end = (e: any) => (turned ? Object.assign(e instanceof Error ? e : new Error(), { message: TURNED[kind as 'block' | 'restrict'] }) : e);
    for (let i = 0; i < EDGE_TRIES; i++) {
      if (who() !== mine) throw end(new AccountChanged());   // also the second half of a tap: it would go out with somebody else's sign-in
      let a: EdgeAnswer; try { a = await post(`/edges/${kind}/${encodeURIComponent(id)}`, { on: want }); }
      catch (e: any) { throw end(e?.status ? e : new Unconfirmed(kind, want)); }   // refused: the server's words; no answer: nobody knows
      if (typeof a?.on === 'boolean' && is(kind, a) === want) return a;
      if (guards && a?.on === false) turned = true;   // and at once again, as part of the same tap
    }
    throw end(new Unconfirmed(kind, want));
  });
  running.set(k, { want, p }); const done = () => { if (running.get(k)?.p === p) running.delete(k); }; p.then(done, done); return p;
}
