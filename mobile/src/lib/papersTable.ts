// The table behind "Papers to a table" (screens/PapersTable.tsx). Pure: tested without a phone.
export type What = 'bill' | 'form';
export type PaperRow = { cells: Record<string, string>; read: boolean };
export const BILL = ['Paper', 'From', 'Bill number', 'Bill day', 'Last day', 'Amount', 'GST number'];      // raji_paper.BILL
export const MOST = 200;
/** How many photos may be chosen now: ten at a time, never past the table's end or what RAJI still reads today (null: no limit known). */
export const roomFor = (have: number, left: number | null): number => Math.max(0, Math.min(10, MOST - have, left ?? 10));
export const MOST_COLUMNS = 40;      // raji_save.TableIn

/** One answer of the server becomes a row; columns and cells belong together by their place. */
export const addRow = (rows: PaperRow[], r: { columns: string[]; cells: string[]; read: boolean }): PaperRow[] => [...rows, { read: r.read, cells: Object.fromEntries(r.columns.map((c, i) => [c, r.cells[i] ?? ''])) }];
/** Every column any form has, in the order they first came; "Name" and "name" are one. A missing cell is empty, never moved. */
export function asTable(rows: PaperRow[], what: What): { columns: string[]; rows: string[][] } {
  if (what === 'bill') return { columns: BILL, rows: rows.map(r => BILL.map(c => r.cells[c] ?? '')) };
  const columns: string[] = []; for (const r of rows) for (const c of Object.keys(r.cells)) if (columns.length < MOST_COLUMNS && !columns.some(x => x.toLowerCase() === c.toLowerCase())) columns.push(c);
  if (!columns.length) columns.push('Name');
  return { columns, rows: rows.map(r => columns.map(c => r.cells[c] ?? Object.entries(r.cells).find(([k]) => k.toLowerCase() === c.toLowerCase())?.[1] ?? '')) };
}
