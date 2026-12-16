// The search bar opens one account or order by its ID (backend/app/admin_exact.py; switch adminFindById, OFF).
export type ExactItem = { kind: 'account' | 'order'; id: string; desk: string | null; title: string; sub: string };
export const exactHref = (x: ExactItem): string => x.kind === 'account' ? `#/users?open=${encodeURIComponent(x.id)}` : `#/shop?desk=${encodeURIComponent(x.desk ?? '')}&open=${encodeURIComponent(x.id)}`;
/** The desk and the row an address asks for. */
export const deskOf = (hash: string): [string, string] | null => { const p = new URLSearchParams(hash.split('?')[1] ?? ''); const d = p.get('desk'), o = p.get('open'); return hash.startsWith('#/shop?') && d && o ? [d, o] : null; };
