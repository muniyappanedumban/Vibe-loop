/** A VibeMoji staff gave its own picture (GET /app-config vibemojiPictures, empty while features.vibemojiPictures is OFF). Pure (test/moodList.test.ts).
 *  still: Reduce Motion. A GIF or WebP may move and the phone can't be told to hold it, so then the drawn one is shown. */
export function pictureFor(pictures: unknown, id: number, still: boolean): string | null {
  const u = pictures && typeof pictures === 'object' ? (pictures as Record<string, unknown>)[String(id)] : null;
  return typeof u === 'string' && u.startsWith('/media/') && (!still || /\.(png|jpe?g)(\?|$)/i.test(u)) ? u : null;
}
