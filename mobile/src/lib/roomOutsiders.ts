/** People inside a room who aren't in its group (they got in before the server checked). The server sends them to group admins only. */
export type Room = { id: string; title: string; myRole?: string; outsiders?: { id: string; name: string }[] };
/** One line per person; removing is the room admin's own choice, and the room's own remove route decides. */
export const outsiderRows = (rooms: readonly Room[]) => rooms.flatMap(r => (r.outsiders ?? []).map(p => ({ key: `${r.id}/${p.id}`, title: `${p.name} isn’t in this group`, sub: `In the room “${r.title}”${r.myRole === 'owner' || r.myRole === 'admin' ? '' : ' · only a room admin can remove them'}`,
  path: r.myRole === 'owner' || r.myRole === 'admin' ? `/conv/${r.id}/members/${p.id}` : null })));
