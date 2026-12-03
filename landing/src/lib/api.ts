// Typed client for the few VibeLoop API endpoints the public site uses.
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

function friendly(status: number, detail?: string): string {
  if (detail && typeof detail === 'string' && detail.length < 160) return detail.endsWith('.') ? detail : detail + '.';
  if (status === 429) return 'Too many attempts. Please wait a minute and try again.';
  if (status >= 500) return 'VibeLoop is having trouble right now. Please try again shortly.';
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
    throw new ApiError('Couldn\'t reach VibeLoop. Check your connection and try again.', 0, 'network');
  }
  clearTimeout(timer);
  let data: unknown = null;
  try { data = await res.json(); } catch { /* empty or non-JSON body */ }
  if (!res.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    throw new ApiError(friendly(res.status, typeof detail === 'string' ? detail : undefined), res.status);
  }
  return data as T;
}

export const auth = {
  signup: (b: { name: string; handle: string; email: string; password: string; birthDate?: string }) => post<SessionOk>('/auth/signup', b),
  login: (b: { email: string; password: string }) => post<LoginResult>('/auth/login', b),
  verifyMfa: (b: { ticket: string; code: string }) => post<SessionOk>('/auth/mfa/verify', b),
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
