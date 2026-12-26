// Outbox failures in words that say what to do next. Server sentences that already explain the rule are kept.
import { plural } from './plural';
export function sendHelp(status: number | undefined, detail: string | undefined): string {
  const d = (detail ?? '').trim();
  if (/empty chunk|out-of-order|more bytes than|upload incomplete|upload not found|checksum/i.test(d)) return 'The upload broke off. Tap Retry to send it again.';
  if (/can’t be sent|isn’t a real|too slow/i.test(d)) return d;
  if (/contents don.t match|file type isn.t allowed/i.test(d)) return 'This kind of file can’t be sent. Save it as a photo, video, PDF or Office file, then pick it again.';
  if (/empty or no longer on your phone/i.test(d)) return d;
  if (/upload the file first|fresh upload/i.test(d)) return 'The file didn’t reach the server. Discard this and send the file again.';
  if (/^not enabled$/i.test(d)) return 'This type of message is turned off right now. Discard it, or try again later.';
  if (/wait until they accept/i.test(d)) { const n = /up to (\d+)/.exec(d)?.[1] ?? '1'; return `Waiting for them to accept. Up to ${n} ${plural(Number(n), 'message', 'messages')} go before that; this one sends after. Tap Retry then.`; }
  if (/slow mode/i.test(d)) return `${d.replace(/[.!]?$/, '.')} Wait, then tap Retry.`;
  if (/accept the message request first/i.test(d)) return 'Accept this message request first, then tap Retry.';
  if (status === 0) return 'No connection. It sends by itself when you’re back online.';
  if (status === 401) return 'You were signed out. Sign in again, then tap Retry.';
  if (status === 413) return d || 'This file is too big. Pick a smaller one.';
  if (/haven.t replied yet/i.test(d)) return `${d.replace(/[.!]?$/, '.')} Tap Retry later.`;
  if (status === 429) return /unfinished uploads/i.test(d) ? 'Too many unfinished uploads. Discard the ones you don’t need, then tap Retry.' : 'You’re sending too fast. Wait a minute, then tap Retry.';
  if (status === 507) return d || 'Storage is full. Try again later.';
  if (status && status >= 500) return 'Our server had a problem. Tap Retry in a minute.';
  return d ? (/[.!?]$/.test(d) ? d : `${d}.`) : 'It didn’t send. Tap Retry.';
}
