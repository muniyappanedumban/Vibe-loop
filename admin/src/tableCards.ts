/** On a phone every table with a header row is shown as cards: one card per row, each cell with its column name.
 *  This labels the cells from the header; the CSS in index.css (table.cards) does the layout. No data is changed. */
export const cellLabels = (heads: string[], cells: number): (string | null)[] =>
  cells === heads.length ? heads.map(h => h.trim() || null) : Array(cells).fill(null);   // a spanning row (empty state, group heading) gets no labels

/** A table with a heading and no line below it says so (index.css, table.norows), instead of a heading over nothing. */
export const noRows = (heads: number, rows: number): boolean => heads > 0 && rows === 0;

export function labelTable(t: HTMLTableElement): void {
  const empty = noRows(t.querySelectorAll('thead th').length, t.querySelectorAll('tbody tr').length); if (t.classList.contains('norows') !== empty) t.classList.toggle('norows', empty);
  if (t.classList.contains('strings') || t.classList.contains('nocards')) return;
  const heads = Array.from(t.querySelectorAll('thead th')).map(h => h.textContent ?? '');
  if (!heads.length) return;
  t.classList.add('cards');
  for (const tr of Array.from(t.querySelectorAll('tbody tr'))) {
    const tds = Array.from(tr.children) as HTMLElement[];
    const span = tds.some(td => (td as HTMLTableCellElement).colSpan > 1);
    const labels = cellLabels(heads, span ? 0 : tds.length);
    tds.forEach((td, i) => { const l = labels[i]; if (l) { if (td.dataset.label !== l) td.dataset.label = l; } else if (td.dataset.label) delete td.dataset.label; });
    tr.classList.toggle('spanrow', span);
  }
}

let wired = false;
export function wireTableCards(): void {
  if (wired || typeof document === 'undefined') return; wired = true;
  let queued = false;
  const run = () => { queued = false; document.querySelectorAll('table').forEach(t => labelTable(t as HTMLTableElement)); };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(run); } }).observe(document.body, { childList: true, subtree: true });
  run();
}
