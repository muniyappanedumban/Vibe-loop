/** WorthIt's rules that need no server. Nothing here opens a link, and nothing invents a price, a shop or a winner. */
/** A link a person may open: https, a real host name, no sign-in part, port, IP address or local name. Never fetched. */
export function cleanLink(raw: string): { url: string; host: string } | null {
  const t = raw.trim(); if (!t || t.length > 500 || /[\s\\\u0000-\u001f\u007f]/.test(t) || !/^https:\/\/[^/]/i.test(t)) return null;
  let u: URL; try { u = new URL(t); } catch { return null; }
  const h = u.hostname.toLowerCase();
  if (u.protocol !== 'https:' || u.username || u.password || u.port || t.slice(8).split(/[/?#]/)[0].includes('@')) return null;
  if (!/^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,24}|xn--[a-z0-9-]{2,59})$/.test(h) || /\.(local|localhost|internal|lan|home|corp|test|invalid|onion|arpa)$/.test(h)) return null;
  return { url: u.href, host: h };
}
/** EAN-8, UPC-A, EAN-13 or GTIN-14 with a right check digit. */
export function barcode(raw: string): string | null {
  const d = raw.replace(/[\s-]/g, ''); if (!/^(\d{8}|\d{12}|\d{13}|\d{14})$/.test(d) || /^0+$/.test(d)) return null;
  const n = [...d].map(Number); const last = n.pop()!; const sum = n.reverse().reduce((a, x, i) => a + x * (i % 2 ? 1 : 3), 0);
  return (10 - (sum % 10)) % 10 === last ? d : null;
}
export type Fact = { key: string; value: number; unit: string };
export type Item = { id: string; name: string; facts: Fact[] };
export type Want = { key: string; better: 'more' | 'less' };
export type Pick = { best: Item; why: string[] } | { best: null; reason: 'few' | 'nothing chosen' | 'missing' | 'tie' };
/** The best of 2 or 3 by what the person said matters: the most wins among those facts. A fact somebody doesn't state, states twice, or states in
 *  another unit isn't counted for anybody; if nothing is left, or two win equally often, there is no best. Order of the list decides nothing. */
export function bestPick(items: Item[], wants: Want[]): Pick {
  if (items.length < 2 || new Set(items.map(i => i.id)).size !== items.length) return { best: null, reason: 'few' };
  if (!wants.length) return { best: null, reason: 'nothing chosen' };
  const wins = new Map<string, string[]>(); let counted = 0;
  for (const w of new Map(wants.map(x => [x.key, x])).values()) {
    const vals = items.map(i => i.facts.filter(f => f.key === w.key)); if (vals.some(v => v.length !== 1 || !Number.isFinite(v[0].value))) continue;
    if (new Set(vals.map(v => v[0].unit)).size !== 1) continue;
    const top = Math[w.better === 'more' ? 'max' : 'min'](...vals.map(v => v[0].value)); counted++;
    const at = items.filter((_, i) => vals[i][0].value === top); if (at.length !== 1) continue;
    wins.set(at[0].id, [...(wins.get(at[0].id) ?? []), `${w.key}: ${top}${vals[0][0].unit ? ' ' + vals[0][0].unit : ''}, the ${w.better === 'more' ? 'most' : 'least'} of the ${items.length}`]);
  }
  if (!counted) return { best: null, reason: 'missing' };
  const most = Math.max(0, ...[...wins.values()].map(x => x.length)); const top = items.filter(i => (wins.get(i.id)?.length ?? 0) === most);
  return most === 0 || top.length !== 1 ? { best: null, reason: 'tie' } : { best: top[0], why: wins.get(top[0].id)! };
}
/** An average only from three reviews on, counted once per account. */
export function average(rs: { by: string; stars: number }[]): { avg: number; count: number } | null {
  const m = new Map(rs.filter(r => Number.isInteger(r.stars) && r.stars >= 1 && r.stars <= 5).map(r => [r.by, r.stars]));
  return m.size < 3 ? null : { avg: Math.round(([...m.values()].reduce((a, b) => a + b, 0) / m.size) * 10) / 10, count: m.size };
}
/** "Find in a shop": the shop's own search page for a name. `search` is a staff-kept address with {q} once, in its query or path, never in the host.
 *  Only shown: the person buys there with their own account. No partner mark, no id and nothing about the person is added. */
export function shopSearch(search: string, name: string): { url: string; host: string } | null {
  const q = name.normalize('NFKC').replace(/[\p{Cc}\p{Cf}\p{Cs}\p{Z}]+/gu, ' ').trim(); if (q.length < 2 || q.length > 120) return null;
  const parts = search.split('{q}'); if (parts.length !== 2 || parts[0].includes('#')) return null;
  if (/[?&#](tag|affid|affExtParam\d*|aff_id|ref|subid|utm_[a-z]+)=/i.test(search)) return null;
  const base = cleanLink(parts[0].includes('?') ? parts[0] + 'x' + parts[1] : parts.join('x')); const out = cleanLink(parts[0] + encodeURIComponent(q) + parts[1]);
  return base && out && base.host === out.host && parts[0].slice(8).includes('/') ? out : null;
}
