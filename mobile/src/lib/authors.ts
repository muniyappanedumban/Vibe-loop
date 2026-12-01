// Who wrote a post, comment or Blink. The server sends the author WITH the content; the creators list is only some accounts.
export type Author = { id: string; name: string; handle: string; hue: number; badge?: string | null; avatar?: string | null };
export function resolveAuthor<T extends { id: string }>(id: string, listed: T[], sent?: Record<string, Author> | null): T | Author | undefined {
  return listed.find(c => c.id === id) ?? (id === 'me' ? undefined : sent?.[id]);
}
