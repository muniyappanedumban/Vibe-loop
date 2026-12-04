/** R72 / tab vibeloop6: "jump to the mention" in a Hush chat (features.mentionJump, strict OFF). Pure: test/mentionJump.test.ts. */
type M = { id: string; from: string; deleted?: boolean; text?: string; plain?: string };
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
/** @handle as a whole word, any case; my own messages never count. */
export function mentionsMe(m: M, handle: string | null | undefined): boolean {
  const h = (handle ?? '').replace(/^@/, '').trim(); if (!h || m.from === 'me' || m.deleted) return false;
  return new RegExp(`(^|[^\\w@])@${esc(h)}(?![\\w])`, 'i').test(m.plain ?? m.text ?? '');
}
/** The nearest message above the screen that mentions me: its id, or null. boxes: where each drawn message is (y from the top of the list). */
export function mentionAbove(msgs: M[], boxes: Record<string, { y: number; h: number } | undefined>, top: number, handle: string | null | undefined): string | null {
  for (let i = msgs.length - 1; i >= 0; i--) { const b = boxes[msgs[i].id]; if (b && b.y + b.h <= top && mentionsMe(msgs[i], handle)) return msgs[i].id; }
  return null;
}
