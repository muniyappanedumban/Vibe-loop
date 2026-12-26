/* U14 (26 Dec): a press on a column's name sorts the rows that are on the page; a third press gives the list its own order back. Every table a card or gate shows can do it
   (pages/AnyTable.tsx), also one whose rows are drawn by a component: the words are read from the page, the rows are moved in React, so nothing typed in a row is lost.
   Left alone: fewer than three rows, a table whose order means something (a column "Order", or data-sort="off"), heads that are days or numbers. Pure; test/tableSort.test.ts. */
import { Children, Fragment, cloneElement, isValidElement, type ReactElement, type ReactNode } from 'react';
type Any = ReactElement<any>;
export type Sort = { col: number; down: boolean };
const el = (n: ReactNode): n is Any => isValidElement(n);
const list = (n: ReactNode): Any[] => Children.toArray(n).filter(el);
const plain = (n: ReactNode): string => { const k = Children.toArray(n); return k.every(x => typeof x === 'string' || typeof x === 'number') ? k.join('').replace(/\s+/g, ' ').trim() : ''; };

/** The columns' names, '' for one that can't be sorted; null: this table is left alone. */
export function sortNames(table: Any): string[] | null {
  const parts = list(table.props.children), head = parts.filter(p => p.type === 'thead'), body = parts.filter(p => p.type === 'tbody');
  if (table.props['data-sort'] === 'off' || table.props.ref || head.length !== 1 || body.length !== 1 || list(body[0].props.children).length < 3) return null;
  const top = list(head[0].props.children); if (top.length !== 1 || top[0].type !== 'tr') return null;
  const cells = list(top[0].props.children); if (cells.some(c => c.type !== 'th' || c.props.colSpan)) return null;
  const names = cells.map(c => plain(c.props.children));
  return names.filter(Boolean).length < 2 || names.some(n => /^(\d|order$)/i.test(n)) ? null : names;
}
/** How many lines of the page a row of the list draws: a group of lines moves together, a component draws one. */
const lines = (row: Any): number => (row.type === Fragment ? list(row.props.children).reduce((s, r) => s + lines(r), 0) : 1);
/** The place of each row's first line on the page; null when the page has another number of lines than these rows draw. */
export function firstLines(rows: Any[], onPage: number): number[] | null { let at = 0; const out = rows.map(r => { const x = at; at += lines(r); return x; }); return at === onPage ? out : null; }
export const rowsOf = (table: Any): Any[] => list(list(table.props.children).find(p => p.type === 'tbody')?.props.children);
/** The table with a button in each sortable head and its rows in this order (keys; rows it doesn't name stay behind). */
export function sorted(table: Any, names: string[], sort: Sort | null, order: string[], button: (name: string, col: number) => ReactNode): Any {
  const place = new Map(order.map((k, i) => [k, i])); const rows = rowsOf(table); if (sort) rows.sort((a, b) => (place.get(String(a.key)) ?? 1e9) - (place.get(String(b.key)) ?? 1e9));
  return cloneElement(table, undefined, ...list(table.props.children).map(p => {
    if (p.type === 'tbody') return cloneElement(p, undefined, ...rows); if (p.type !== 'thead') return p; const tr = list(p.props.children)[0];
    return cloneElement(p, undefined, cloneElement(tr, undefined, ...list(tr.props.children).map((c, i) => (names[i] ? cloneElement(c, { 'aria-sort': sort?.col === i ? (sort.down ? 'descending' : 'ascending') : undefined }, button(names[i], i)) : c))));
  }));
}

const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], DAY = 86_400_000;
const UNIT: Record<string, number> = { d: DAY, h: 3_600_000, m: 60_000, s: 1000 }, TIMES: Record<string, number> = { k: 1e3, lakh: 1e5, lakhs: 1e5, l: 1e5, cr: 1e7, crore: 1e7, crores: 1e7 };
const clock = (s: string): number => { const m = /(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?/i.exec(s); return m ? ((m[4] ? (+m[1] % 12) + (/pm/i.test(m[4]) ? 12 : 0) : +m[1]) * 60 + +m[2]) * 60_000 + (+(m[3] ?? 0)) * 1000 : 0; };
type Value = { kind: 'time' | 'num' | 'text'; v: number | string } | null;
/** What a cell says, as something to compare: a time, a number or words. Nothing, a dash or "never": null, always last. */
export function valueOf(words: string, now: number): Value {
  const s = words.replace(/\s+/g, ' ').trim(); if (!s || /^(—|–|-|never|none|not yet|n\/a)$/i.test(s)) return null; let m: RegExpExecArray | null;
  if (/^(just )?now\b/i.test(s)) return { kind: 'time', v: now };
  if ((m = /^((?:\d+(?:\.\d+)?\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|min|m|seconds?|secs?|s)\b\s*)+)ago\b/i.exec(s))) return { kind: 'time', v: now - [...m[1].matchAll(/(\d+(?:\.\d+)?)\s*([dhms])/gi)].reduce((t, x) => t + +x[1] * UNIT[x[2].toLowerCase()], 0) };
  if ((m = /^(?:[a-z]{3,9},? )?(\d{1,2}) (jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?,?(?: (\d{4}))?\b(.*)/i.exec(s))) { const mo = MONTHS.indexOf(m[2].slice(0, 3).toLowerCase()), y = new Date(now).getUTCFullYear();
    const at = (yr: number) => Date.UTC(yr, mo, +m![1]) + clock(m![4].slice(0, 24)); return { kind: 'time', v: m[3] ? at(+m[3]) : [y - 1, y, y + 1].map(at).reduce((a, b) => (Math.abs(b - now) < Math.abs(a - now) ? b : a)) }; }      // no year written: the nearest one
  if ((m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})\b(.*)/.exec(s))) return { kind: 'time', v: Date.UTC(+m[3], +m[2] - 1, +m[1]) + clock(m[4].slice(0, 24)) };
  if ((m = /^(\d{4})-(\d{2})-(\d{2})\b(.*)/.exec(s))) return { kind: 'time', v: Date.UTC(+m[1], +m[2] - 1, +m[3]) + clock(m[4].slice(0, 24)) };
  if ((m = /^([−-])?\s*₹?\s*([−-])?(\d[\d,]*(?:\.\d+)?)\s*([a-z]+)?/i.exec(s))) return { kind: 'num', v: (m[1] || m[2] ? -1 : 1) * +m[3].replace(/,/g, '') * (TIMES[(m[4] ?? '').toLowerCase()] ?? 1) };
  return { kind: 'text', v: s };
}
const words = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });
/** The rows' numbers in order. All times or all numbers compare as that, anything else as words; equal ones keep their places. */
export function orderOf(cells: (string | null)[], down: boolean, now: number): number[] {
  const v = cells.map(c => (c === null ? null : valueOf(c, now))), first = v.find(Boolean), same = v.every(x => !x || x.kind === first?.kind);
  const cmp = (a: number, b: number) => (same && first?.kind !== 'text' ? (v[a]!.v as number) - (v[b]!.v as number) : words.compare(cells[a]!.trim(), cells[b]!.trim()));
  return cells.map((_, i) => i).sort((a, b) => (!v[a] || !v[b] ? +!v[a] - +!v[b] : cmp(a, b) * (down ? -1 : 1)) || a - b);
}
/** The first press: newest, or largest, on top for times and numbers; A to Z for words. */
export const startsDown = (cells: (string | null)[], now: number): boolean => { const v = cells.map(c => (c === null ? null : valueOf(c, now))).filter(Boolean); return v.length > 0 && v.every(x => x!.kind !== 'text'); };
export const nextSort = (was: Sort | null, col: number, firstDown: boolean): Sort | null => (was?.col !== col ? { col, down: firstDown } : was.down === firstDown ? { col, down: !firstDown } : null);
/** U14: the server cuts a long list at one of these. A table with exactly so many rows is most likely cut, and staff should not take it for all there is. */
const CUTS = new Set([100, 200, 300, 400, 500, 1000, 2000, 5000]);
export const mayBeCut = (rows: number, buttons: string[]): boolean => CUTS.has(rows) && !buttons.some(b => /^\s*(?:(?:show|load)\b.*\bmore|more|older|next)\b(?! settings| choices)/i.test(b));
