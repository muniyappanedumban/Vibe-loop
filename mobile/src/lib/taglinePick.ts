/** Which line of a place shows: the first, the day's, or a new one each time the app opens (admin "rotate"). */
export function pickLine(lines: string[] | undefined, rotate: 'off' | 'daily' | 'open' | undefined, opened: number, now = Date.now()): string | null {
  if (!lines?.length) return null;
  const i = rotate === 'daily' ? Math.floor(now / 86_400_000) : rotate === 'open' ? opened : 0;
  return lines[i % lines.length];
}
