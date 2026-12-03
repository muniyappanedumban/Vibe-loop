/** What of a message may be saved for reading offline. The opened words of a Sealed (v3) message stay out: its key is locked away, so a readable copy beside it would undo that.
 *  They are opened again when the chat loads. Older encrypted messages (v1, v2) keep theirs: in a browser their key is in the same place anyway, on a phone this storage is the app's own. */
export const forDisk = <M extends { enc?: any; plain?: string }>(m: M): M => { if (m.enc?.v !== 3 || m.plain === undefined) return m; const { plain, ...rest } = m; return rest as M; };
