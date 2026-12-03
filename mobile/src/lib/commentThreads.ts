// R95 collapsible comment threads (features.commentThreads, OFF by default). Pure helpers, tested.
/** A thread is folded when it has replies and the person hasn't opened it. */
export const threadFolded = (replies: number, opened: boolean) => replies > 0 && !opened;
/** Every reply under a comment, at any depth (the "View N replies" number). */
export function countReplies(items: { id: string; replyTo?: string | null }[], id: string): number {
  let n = 0; const stack = [id]; const seen = new Set<string>();
  while (stack.length) { const cur = stack.pop()!; if (seen.has(cur)) continue; seen.add(cur); for (const c of items) if (c.replyTo === cur) { n++; stack.push(c.id); } }
  return n;
}
