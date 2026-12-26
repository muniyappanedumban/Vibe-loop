// UX 47: a strong line across the top of every admin page saying which server this is. Pure; test/uxLane5.test.ts.
export type Health = { ok?: boolean; environment?: string } | null;
export type EnvLine = { tone: 'live' | 'test' | 'down'; text: string } | null;
export function envLine(h: Health, failed: boolean): EnvLine {
  if (failed) return { tone: 'down', text: 'The server is not answering. Changes can’t be saved until it is back.' };
  if (!h?.ok) return null;
  return h.environment === 'live'
    ? { tone: 'live', text: 'LIVE SERVER: every change here reaches real people at once.' }
    : { tone: 'test', text: 'TEST SERVER: practice freely, real people never see these changes.' };
}
