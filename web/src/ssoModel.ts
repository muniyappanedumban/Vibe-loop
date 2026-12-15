// Company sign-in, the plain parts (test/ssoModel.test.ts).
/** What the company's page sent back, only when it belongs to the sign-in this tab started. null: an ordinary visit. */
export function backFrom(search: string, state: string | null): { code: string; state: string } | { failed: true } | null {
  const q = new URLSearchParams(search); const s = q.get('state'); if (!s || !state || s !== state) return null;
  const code = q.get('code'); return code && !q.get('error') ? { code, state: s } : { failed: true };
}
/** The page is left only for https (plain http only while the website itself runs on this computer, for tests). */
export function awayOk(url: string, host: string): boolean {
  try { const u = new URL(url); return u.protocol === 'https:' || (u.protocol === 'http:' && u.hostname === '127.0.0.1' && host === '127.0.0.1'); } catch { return false; }
}
