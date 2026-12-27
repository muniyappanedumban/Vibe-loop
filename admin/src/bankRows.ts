export type BankRow = { date: string; amount: number; text: string };
/** both: money out counts too, below zero: "-500", "(500.00)", or a cell of its own that says Dr, Debit or Withdrawal. Without it such lines are left out.
    A bank's file pasted as it is: one line per payment in, with a date, an amount in rupees and the text. Commas, tabs or semicolons; quotes are understood. Lines without both are left out and counted. */
export function bankRows(raw: string, both = false): { rows: BankRow[]; left: number } {
  const rows: BankRow[] = []; let left = 0;
  for (const line of raw.split(/\r?\n/)) { if (!line.trim()) continue;
    const c = (line.match(/"(?:[^"]|"")*"|[^,;\t]+/g) ?? []).map(x => x.trim().replace(/^"|"$/g, '').replace(/""/g, '"')); let date = '', amount = 0, out = false; const text: string[] = [];
    for (const y of c) { const minus = /^\((.+)\)$/.exec(y)?.[1] ?? /^[-−]\s*(.+)$/.exec(y)?.[1]; const x = both && minus && /^(?:₹|Rs\.?)?\s*[\d,.]+$/.test(minus) ? minus : y; if (both && (x !== y || /^(?:dr|debit|withdrawal)\.?$/i.test(y))) out = true; if (both && x === y && /^(?:dr|cr|debit|credit|withdrawal|deposit)\.?$/i.test(y)) continue; const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(x) ?? (m => m && [m[0], m[3]!.length === 2 ? `20${m[3]}` : m[3]!, m[2]!.padStart(2, '0'), m[1]!.padStart(2, '0')])(/^(\d{1,2})[/-](\d{1,2})[/-](\d{2}|\d{4})$/.exec(x)); const n = /^(?:₹|Rs\.? ?)?([\d,]+)(?:\.(\d{1,2}))?$/.exec(x);
      if (!date && d) date = `${d[1]}-${d[2]}-${d[3]}`; else if (!amount && n && /[.,]|^\d{1,9}$/.test(x)) amount = Number(n[1]!.replace(/,/g, '')) * 100 + Number((n[2] ?? '').padEnd(2, '0')); else text.push(x); }
    if (date && amount > 0) rows.push({ date, amount: out ? -amount : amount, text: text.join(' ').slice(0, 300) }); else left++; }
  return { rows, left };
}
/** A payment company's settlement file, pasted as it is: the number of the order, then the amount in rupees; more columns after them do no harm. A line that can't be read
    for sure is named and never dropped in silence: 1,499 without quotes could be 1 and another column. Only the heading in the first line is no fault. */
export function settlementRows(raw: string): { rows: { orderId: string; amount: number }[]; left: { line: number; text: string }[] } {
  const rows: { orderId: string; amount: number }[] = [], left: { line: number; text: string }[] = [];
  raw.split(/\r?\n/).forEach((text, i) => {
    if (!text.trim()) return;
    const sep = text.includes('\t') ? '\t' : text.includes(';') ? ';' : ','; const cells = (sep === ',' ? text.match(/\s*"(?:[^"]|"")*"\s*|[^,]+/g) ?? [] : text.split(sep)).map(x => x.trim());
    const id = (cells[0] ?? '').replace(/^"|"$/g, '').trim(), whole = sep !== ',' || /^"/.test(cells[1] ?? ''); let n = (cells[1] ?? '').replace(/^"|"$/g, '').replace(/^(?:₹|Rs\.?)\s*/i, '').trim();
    if (whole) { if (/^\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?$/.test(n)) n = n.replace(/,/g, ''); } else if (/^(?:₹|Rs\.?)?\s*\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?\s*(,|$)/i.test(text.slice(text.indexOf(',') + 1).trim())) n = '';
    if (id && /^\d+(\.\d+)?$/.test(n)) rows.push({ orderId: id, amount: Math.round(Number(n) * 100) }); else if (i || /\d/.test(cells[1] ?? '')) left.push({ line: i + 1, text: text.trim().slice(0, 80) });
  });
  return { rows, left };
}
