/** A big CSV in pieces the server takes (1 MB each), cut only at the end of a row, each with the first line. A line break inside quotes is not the end of a row. */
export function csvParts(text: string, most = 200_000): string[] {
  const rows: string[] = []; let from = 0, quoted = false;
  for (let i = 0; i < text.length; i++) { if (text[i] === '"') quoted = !quoted; else if (text[i] === '\n' && !quoted) { rows.push(text.slice(from, i)); from = i + 1; } }
  if (from < text.length) rows.push(text.slice(from));
  if (text.length <= most || rows.length < 2) return [text];
  const head = /^\uFEFF?"?key"?\s*,/i.test(rows[0]) ? rows.shift()! : null; const out: string[] = []; let now: string[] = [], size = 0;
  for (const r of rows) { if (now.length && size + r.length > most) { out.push([...(head === null ? [] : [head]), ...now].join('\n')); now = []; size = 0; } now.push(r); size += r.length + 1; }
  if (now.length) out.push([...(head === null ? [] : [head]), ...now].join('\n'));
  return out;
}
