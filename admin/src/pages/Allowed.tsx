/* Shows only the cards the signed-in person has the permission for: [permission, card]. The server checks again. */
import type { ReactNode } from 'react';
import { useApi } from '../api';
import { Off } from '../TurnOn';

export function Allowed({ cards }: { cards: [string, () => ReactNode][] }) {
  const p = useApi<{ perms: string[] }>('/admin/me/permissions');
  if (p.error) return <Off r={p} />;
  if (!p.data) return <p className="muted">Loading…</p>;
  const mine = cards.filter(([k]) => p.data!.perms.includes(`${k}.read`));
  return <div className="grid">{mine.length ? mine.map(([, C], i) => <C key={i} />) : <p className="muted">You have no access to anything on this page.</p>}</div>;
}
