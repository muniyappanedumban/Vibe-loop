// Typed client for the few LoopVib API endpoints the public site uses.
// Contracts mirror backend/app/main.py (/auth/signup, /auth/login), routes_security.py (/auth/mfa/verify,
// /auth/logout). Never logs request bodies — they contain passwords.
import { config } from '../config';

export type ApiUser = { id: string; handle: string; name: string; role?: string };
export type SessionOk = { token: string; user?: ApiUser };
export type MfaChallenge = { mfaRequired: true; mfaTicket: string; expiresIn: number };
export type LoginResult = SessionOk | MfaChallenge;

export class ApiError extends Error {
  constructor(message: string, public status: number, public kind: 'network' | 'http' | 'not-configured' | 'timeout' = 'http') { super(message); }
}

const TIMEOUT_MS = 15000;

const TROUBLE = 'LoopVib is having trouble right now. Please try again shortly.';
function friendly(status: number, detail?: string): string {
  if (status === 500 || status === 502 || status === 504) return TROUBLE;      // what a broken server says of itself ("Server error") helps nobody; a 503 may carry a reason
  if (detail && typeof detail === 'string' && detail.length < 160) return detail.endsWith('.') ? detail : detail + '.';
  if (status === 429) return 'Too many attempts. Please wait a minute and try again.';
  if (status >= 500) return TROUBLE;
  return 'Something went wrong. Please check your details and try again.';
}

export async function post<T>(path: string, body: unknown, opts: { base?: string; token?: string; fetchImpl?: typeof fetch } = {}): Promise<T> {
  const base = opts.base ?? config.apiBaseUrl;
  if (!base) throw new ApiError('This isn\'t available right now. Please try again later.', 0, 'not-configured');
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  let res: Response;
  try {
    res = await (opts.fetchImpl ?? fetch)(base + path, {
      method: 'POST', signal: ctrl.signal, credentials: 'omit', referrerPolicy: 'strict-origin-when-cross-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...(opts.token ? { Authorization: `Bearer ${opts.token}` } : {}) },
      body: JSON.stringify(body),
    });
  } catch (e) {
    clearTimeout(timer);
    if ((e as Error).name === 'AbortError') throw new ApiError('The request timed out. Check your connection and try again.', 0, 'timeout');
    throw new ApiError('Couldn\'t reach LoopVib. Check your connection and try again.', 0, 'network');
  }
  clearTimeout(timer);
  let data: unknown = null; const text = await res.text().catch(() => '');
  try { data = text ? JSON.parse(text) : null; } catch { data = undefined; /* a page, not an answer */ }
  if (!res.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    throw new ApiError(friendly(res.status, typeof detail === 'string' ? detail : undefined), res.status);
  }
  if (data === undefined) throw new ApiError(TROUBLE, res.status);      // "all well" with a page we can't read, for example the sign-in page of a Wi-Fi: never taken for a yes
  return data as T;
}

/** These answers are needed: an empty one is a fault, not a yes. */
const needed = <T>(r: T): T => { if (!r) throw new ApiError(TROUBLE, 0); return r; };
export const auth = {
  signup: (b: { name: string; handle: string; email: string; password: string; birthDate?: string }) => post<SessionOk>('/auth/signup', b).then(needed),
  login: (b: { email: string; password: string }) => post<LoginResult>('/auth/login', b).then(needed),
  verifyMfa: (b: { ticket: string; code: string }) => post<SessionOk>('/auth/mfa/verify', b).then(needed),
  /** Ends the session the site just opened: the public site has no signed-in area, so it never keeps tokens. */
  logout: (token: string) => post<unknown>('/auth/logout', {}, { token }).catch(() => undefined),
};

export const isMfa = (r: LoginResult): r is MfaChallenge => (r as MfaChallenge).mfaRequired === true;

export type ContactPayload = { name: string; email: string; topic: string; message: string; company: string; page: string };
/** POSTs JSON to VITE_CONTACT_ENDPOINT. Success only on a 2xx response. */
export async function sendContact(p: ContactPayload, fetchImpl: typeof fetch = fetch): Promise<void> {
  if (!config.contactEndpoint) throw new ApiError('The contact form isn\'t available right now, so your message was not sent.', 0, 'not-configured');
  const url = new URL(config.contactEndpoint, typeof location !== 'undefined' ? location.href : 'http://localhost');
  const path = url.pathname + url.search;
  await post<unknown>(path, p, { base: url.origin, fetchImpl });
}
