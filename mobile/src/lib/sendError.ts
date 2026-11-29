// Outbox failures in words that say what to do next. Server sentences that already explain the rule are kept.
export function sendHelp(status: number | undefined, detail: string | undefined): string {
  const d = (detail ?? '').trim();
  if (/empty chunk|out-of-order|more bytes than|upload incomplete|upload not found|checksum/i.test(d)) return 'The upload broke off. Tap Retry to send it again.';
  if (/contents don.t match|file type isn.t allowed/i.test(d)) return 'This kind of file can’t be sent. Save it as a photo, video, PDF or Office file, then pick it again.';
  if (/empty or no longer on your phone/i.test(d)) return d;
  if (/upload the file first|fresh upload/i.test(d)) return 'The file didn’t reach the server. Discard this and send the file again.';
  if (/^not enabled$/i.test(d)) return 'This type of message is turned off right now. Discard it, or try again later.';
  if (status === 0) return 'No connection. It sends by itself when you’re back online.';
  if (status === 401) return 'You were signed out. Sign in again, then tap Retry.';
  if (status === 413) return d || 'This file is too big. Pick a smaller one.';
  if (status === 429) return /unfinished uploads/i.test(d) ? 'Too many unfinished uploads. Discard the ones you don’t need, then tap Retry.' : 'You’re sending too fast. Wait a minute, then tap Retry.';
  if (status === 507) return d || 'Storage is full. Try again later.';
  if (status && status >= 500) return 'Our server had a problem. Tap Retry in a minute.';
  return d ? (/[.!?]$/.test(d) ? d : `${d}.`) : 'It didn’t send. Tap Retry.';
}
