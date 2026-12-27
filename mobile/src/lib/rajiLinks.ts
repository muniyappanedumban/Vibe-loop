/* Connected accounts and the spending limit of one RAJI task (owner 21 Dec; features.rajiConnectors and features.rajiSpendGuard, OFF). Words and checks only;
   the server decides. A person links their own Google, Notion or GitHub on that service's page; LoopVib never sees the password. The limit is one amount for
   ONE named task, used once: RAJI never pays, the person pays in their own app. */
import { paiseOf } from './chatToolRules';

export type Linked = { id: string; name: string; linked: boolean; since?: number | null; open: boolean };
export type Limit = { max: number; used: number; at?: number };

/** What a service's row says under its name. t = the app's own translator. */
export function linkLine(s: Linked, t: (k: string, en: string) => string, when: (ms: number) => string): string {
  if (!s.open) return t('app.lib.rajiLinks.closed', 'Not open yet');
  if (!s.linked) return t('app.lib.rajiLinks.notlinked', 'Not linked. Read-only: RAJI may read, never send or change.');
  return s.since ? `${t('app.lib.rajiLinks.linked', 'Linked')} · ${when(s.since)}` : t('app.lib.rajiLinks.linked', 'Linked');
}

/** The task name the server takes: 2 to 60 letters, digits, spaces, dots or dashes. */
export const taskOk = (s: string): boolean => /^[\w .-]{2,60}$/.test(s.trim());

/** The typed amount as paise, between ₹1 and ₹1,00,000; null when it can't be sent. */
export function limitPaise(text: string): number | null { const p = paiseOf(text); return p !== null && p <= 10_000_000 ? p : null; }

/** One limit's line: what is left of it. */
export function limitLine(l: Limit, inr: (p: number) => string, t: (k: string, en: string) => string): string {
  const left = Math.max(0, l.max - l.used);
  return left === l.max ? t('app.lib.rajiLinks.unused', 'Not used yet') + ` · ${inr(l.max)}` : t('app.lib.rajiLinks.left', 'Left') + ` ${inr(left)} ${t('app.lib.rajiLinks.of', 'of')} ${inr(l.max)}`;
}
