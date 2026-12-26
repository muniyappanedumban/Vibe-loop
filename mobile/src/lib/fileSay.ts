// What a person reads when a file (receipt, invoice, statement, bill, report) could not be made. Pure, so it is tested without a phone.
import { plainError } from './plainError';

type Say = (key: string, english: string) => string;
export const MIME: Record<string, string> = { pdf: 'application/pdf', png: 'image/png', csv: 'text/csv', xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', ics: 'text/calendar', txt: 'text/plain' };
export const endOf = (file: string): string => /\.([a-z0-9]{2,5})$/i.exec(file)?.[1].toLowerCase() ?? '';
export const mimeOf = (file: string): string => MIME[endOf(file)] ?? 'application/octet-stream';
/** A name with no folder in it, and never without its ending. */
export const safeName = (file: string): string => { const end = endOf(file); return `${(end ? file.slice(0, -end.length - 1) : file).replace(/[^\p{L}\p{M}\p{N}_-]+/gu, '-').replace(/^-+|-+$/g, '').slice(0, 80) || 'file'}${end ? `.${end}` : ''}`; };

/** The server's own reason, from the body it sent in place of the file. A page of a proxy is not a reason. */
export function saidBy(body: string): string {
  try { const d = JSON.parse(body)?.detail; const s = typeof d === 'string' ? d : typeof d?.message === 'string' ? d.message : ''; return s ? plainError(s) : ''; } catch { return ''; }
}
/** status 0: no answer at all. A fault of the server is never shown in its own words. */
export function fileWords(status: number, said: string, $t: Say): string {
  if (!status) return $t('app.file.offline', 'No answer from LoopVib. Check your internet and try again.');
  if (status === 401) return $t('app.file.signin', 'Your sign-in has ended. Sign in again, then open this page once more.');
  if (status === 429) return $t('app.file.wait', 'Too many files at once. Wait a minute and try again.');
  if (status >= 500) return $t('app.file.server', 'LoopVib could not make this file just now. Try again.');
  return said || $t('app.file.closed', 'This file is not open for you now.');
}
