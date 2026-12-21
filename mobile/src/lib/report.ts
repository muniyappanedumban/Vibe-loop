/** "Reported" is said only after the server has taken the report. One at a time per target: a second tap sends nothing again. */
export type ReportState = 'idle' | 'sending' | 'sent';
const running = new Map<string, Promise<void>>();
export function sendReport(call: (m: string, p: string, b: object) => Promise<any>, target: string, reason: string, set: (s: ReportState) => void, refused: (words: string) => void, code?: string, onId?: (id: string) => void): Promise<void> {
  const now = running.get(target); if (now) return now;
  set('sending');
  const p = Promise.resolve().then(() => call('POST', '/reports', { target, reason, ...(code ? { code } : {}) })).then(r => { if (!r?.id) throw new Error(''); onId?.(r.id); set('sent'); })
    .catch((e: any) => { set('idle'); refused(`Your report wasn’t sent. ${e?.message || 'Please try again.'}`); });
  running.set(target, p); const done = () => { running.delete(target); }; p.then(done, done); return p;
}
export const reportWords = (s: ReportState, idle: string, sent: string) => (s === 'sent' ? sent : s === 'sending' ? 'Sending your report…' : idle);
/** The chips of Privacy & Safety open the real report with its category; copyright has its own screen. */
export const REPORT_CHIPS: { label: string; route: 'SpeakUp' | 'CopyrightReport'; params?: { category: string } }[] = [
  { label: 'Child safety', route: 'SpeakUp', params: { category: 'child_safety' } },
  { label: 'Spam', route: 'SpeakUp', params: { category: 'violation' } }, { label: 'Harassment', route: 'SpeakUp', params: { category: 'harassment' } }, { label: 'Impersonation', route: 'SpeakUp', params: { category: 'impersonation' } },
  { label: 'Misinformation', route: 'SpeakUp', params: { category: 'violation' } }, { label: 'Scam', route: 'SpeakUp', params: { category: 'scam' } }, { label: 'Copyright', route: 'CopyrightReport' }];
