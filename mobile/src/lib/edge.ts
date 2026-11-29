/** Block, restrict: the server's route only turns over what is there. Asked to block someone who is blocked already (a second tap, a retry after a lost answer, another
 *  device), it would unblock them. This asks for a state and doesn't stop before the server has said that it is so. One at a time per person. */
export type EdgeKind = 'block' | 'restrict';
type Post = (path: string) => Promise<{ on: boolean }>;
const running = new Map<string, { want: boolean; p: Promise<void> }>();
export function setEdge(post: Post, kind: EdgeKind, id: string, want: boolean): Promise<void> {
  const k = `${kind}/${id}`; const now = running.get(k); if (now?.want === want) return now.p;   // a second tap: nothing is sent again
  const before = now?.p ?? Promise.resolve();
  const p = before.catch(() => {}).then(async () => {
    for (let i = 0; i < 3; i++) if ((await post(`/edges/${kind}/${encodeURIComponent(id)}`)).on === want) return;
    throw new Error('Couldn’t be changed. Look at your muted and blocked list, and try again.');   // someone else keeps turning it over
  });
  running.set(k, { want, p }); const done = () => { if (running.get(k)?.p === p) running.delete(k); }; p.then(done, done); return p;
}
