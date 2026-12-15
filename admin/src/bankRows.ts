export type BankRow = { date: string; amount: number; text: string };
/** A bank's file pasted as it is: one line per payment in, with a date, an amount in rupees and the text. Commas, tabs or semicolons; quotes are understood. Lines without both are left out and counted. */
export function bankRows(raw: string): { rows: BankRow[]; left: number } {
  const rows: BankRow[] = []; let left = 0;
  for (const line of raw.split(/\r?\n/)) { if (!line.trim()) continue;
    const c = (line.match(/"(?:[^"]|"")*"|[^,;\t]+/g) ?? []).map(x => x.trim().replace(/^"|"$/g, '').replace(/""/g, '"')); let date = '', amount = 0; const text: string[] = [];
    for (const x of c) { const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(x) ?? (m => m && [m[0], m[3]!.length === 2 ? `20${m[3]}` : m[3]!, m[2]!.padStart(2, '0'), m[1]!.padStart(2, '0')])(/^(\d{1,2})[/-](\d{1,2})[/-](\d{2}|\d{4})$/.exec(x)); const n = /^(?:₹|Rs\.? ?)?([\d,]+)(?:\.(\d{1,2}))?$/.exec(x);
      if (!date && d) date = `${d[1]}-${d[2]}-${d[3]}`; else if (!amount && n && /[.,]|^\d{1,9}$/.test(x)) amount = Number(n[1]!.replace(/,/g, '')) * 100 + Number((n[2] ?? '').padEnd(2, '0')); else text.push(x); }
    if (date && amount > 0) rows.push({ date, amount, text: text.join(' ').slice(0, 300) }); else left++; }
  return { rows, left };
}
