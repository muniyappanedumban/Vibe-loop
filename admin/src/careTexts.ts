// Care texts: which ones wait, and what stands under each. Used by pages/CareTextsCard.tsx.
export type CareText = { key: string; lang: string; english: string; text: string; mark: string; reader: string | null; by: string | null; at: number | null; changed: boolean };
export type CareDoc = { names: Record<string, string>; rows: CareText[]; waiting: number };
export const waits = (rows: CareText[], lang: string) => rows.filter(r => r.lang === lang && !r.reader).length;
export const named = (s: string) => (s.match(/\p{L}/gu) ?? []).length >= 2;
export const says = (r: CareText) => r.reader ? `Read by ${r.reader}. Kept by ${r.by}, ${new Date(r.at ?? 0).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}`
  : r.changed ? 'The words have changed since somebody read them. Please let them be read again.' : 'Nobody has read it yet. People see it together with the English line.';
