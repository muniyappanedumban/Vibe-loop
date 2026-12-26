/** R72 / tab vibeloop6: several Hush chats picked at once (features.chatMultiSelect, strict OFF). Pure: test/multiSelect.test.ts. */
/** null = not picking. Taking the last one away ends picking. */
import { count } from './plural';
export const toggle = (picked: string[] | null, id: string): string[] | null => {
  if (!picked) return [id];
  const next = picked.includes(id) ? picked.filter(x => x !== id) : [...picked, id];
  return next.length ? next : null;
};
/** Only chats still listed count: one that went away (archived elsewhere, blocked, into the vault) is dropped. */
export const stillThere = (picked: string[] | null, listed: readonly string[]): string[] | null => {
  if (!picked) return null; const next = picked.filter(x => listed.includes(x)); return next.length ? next : null;
};
/** What the person is told after a bulk action. */
export const outcome = (done: number, failed: number, what: string): { text: string; bad: boolean } =>
  failed ? { text: `${what}: ${done} done, ${failed} couldn't be changed. Try those again.`, bad: true } : { text: `${what}: ${count(done, 'chat', 'chats')}`, bad: false };
/** Runs one action on every picked chat; one failure doesn't stop the rest. */
export async function forEach(ids: string[], act: (id: string) => Promise<unknown>): Promise<{ done: number; failed: number }> {
  const r = await Promise.allSettled(ids.map(act)); const failed = r.filter(x => x.status === 'rejected').length; return { done: r.length - failed, failed };
}
