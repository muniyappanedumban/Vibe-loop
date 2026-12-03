/** What the built panel may load (vibeloop3's security review): its own scripts only, data only from its own address and the API. Added by vite.config.ts.
 *  blob: held uploads and case files are fetched with the staff token and shown from memory. https: pictures of ads and promotions may be stored elsewhere.
 *  frame-ancestors can't be set in a page; Caddy sends X-Frame-Options. */
export function csp(apiUrl?: string): string {
  const api = new URL(apiUrl || 'http://localhost:8787').origin
  return `default-src 'self'; script-src 'self'; connect-src 'self' ${api}; img-src 'self' https: data: blob: ${api}; media-src 'self' https: blob: ${api}; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-src 'none'; base-uri 'self'; form-action 'self'`
}
