// The search bar opens one account or order by its ID (backend/app/admin_exact.py; switch adminFindById, OFF).
export type ExactItem = { kind: 'account' | 'order' | 'record'; id: string; desk: string | null; title: string; sub: string };
export const exactHref = (x: ExactItem): string => x.kind === 'record' ? `#/${x.desk ?? 'dashboard'}?q=${encodeURIComponent(x.id)}` : x.kind === 'account' ? `#/users?open=${encodeURIComponent(x.id)}` : deskHref(x.desk ?? '', x.id);
/** One desk of the Shop page, with one row of it open when it is named. */
export const deskHref = (desk: string, open = ''): string => `#/shop?desk=${encodeURIComponent(desk)}${open ? `&open=${encodeURIComponent(open)}` : ''}`;
/** The desk and the row an address asks for. */
export const deskOf = (hash: string): [string, string] | null => { const p = new URLSearchParams(hash.split('?')[1] ?? ''); const d = p.get('desk'), o = p.get('open'); return hash.startsWith('#/shop?') && d ? [d, o ?? ''] : null; };
