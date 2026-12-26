// Why a file (invoice, receipt, statement, report) didn't come, in words a person can use. Pure; the app has the same (mobile/src/lib/fileSay.ts).
export function whyNoFile(status: number, detail: unknown): string {
  const said = typeof detail === 'string' ? detail : detail && typeof detail === 'object' && 'message' in detail && typeof detail.message === 'string' ? detail.message : '';
  if (status === 429) return 'Too many files at once. Wait a minute and try again.';
  if (status >= 500) return 'LoopVib could not make this file just now. Try again.';      // a fault of ours is never shown as a number or in its own words
  return said || 'This file is not open for you now.';
}
