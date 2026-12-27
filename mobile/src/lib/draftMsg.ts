// A message of mine that has no answer from the server yet: on its way, or waiting in the outbox. Every field a row reads is here, and the types say so (no `any`): a row without
// `reactions` broke the whole chat at each sent text (22 to 27 Dec 2026), and a reply carried only the id of what it answers. Tested in test/draftMsg.test.ts.
import type { Msg } from '../chat/useChat';

export const blankRow = (convId: string, id: string, at: number): Msg => ({ id, convId, from: 'me', kind: 'text', text: '', replyTo: null, reactions: [], starred: false, pinned: false, edited: false, deleted: false, at, expiresAt: null, sendAt: null,
  poll: null, ref: null, opened: false, pending: true });
/** The words a reply answers, from the chat on this phone; null when that message is not here (the server's copy brings them). */
export function quoteOf(id: string | undefined, all: Msg[]): Msg['replyTo'] {
  const m = id ? all.find(x => x.id === id) : undefined; return m ? { id: m.id, text: m.deleted ? '' : (m.enc ? m.plain : m.text) ?? '', from: m.from } : null;
}
export const draftRow = (convId: string, id: string, b: { text: string; replyTo?: string; effect?: string }, at: number, all: Msg[]): Msg => ({ ...blankRow(convId, id, at), text: b.text, replyTo: quoteOf(b.replyTo, all), ...(b.effect ? { effect: b.effect } : {}) });
/** What can change a bubble's height, or must be seen again at once. */
export const rowSig = (m: Msg, look: string) => [look, m.text, m.plain, m.edited, m.deleted, m.reactions?.length ?? 0, m.starred, m.pinned, m.opened, m.status, m.failed, m.attachment?.url ? 1 : 0, m.poll?.options.map(o => o.votes).join(), (m.ref as { steps?: unknown[] } | null | undefined)?.steps?.length ?? 0].join('|');
