// Ads Manager app (variant APP_VARIANT=ads): pure helpers, no network, no React.

export const ADS_VARIANT = 'ads';

export function rupees(paise: number | null | undefined): string {
  const n = Math.round((paise ?? 0) / 100);
  const neg = n < 0;
  const digits = String(Math.abs(n));
  const last3 = digits.slice(-3), rest = digits.slice(0, -3);
  const grouped = rest ? rest.replace(/\B(?=(\d{2})+(?!\d))/g, ',') + ',' + last3 : last3;
  return (neg ? '-₹' : '₹') + grouped;
}

export type Tone = 'ok' | 'warn' | 'bad' | 'muted';

const TONE: Record<string, Tone> = {
  active: 'ok', approved: 'ok', paid: 'ok', verified: 'ok', credited: 'ok', scheduled: 'ok',
  pending: 'warn', changes: 'warn', draft: 'muted', paused: 'muted', completed: 'muted',
  rejected: 'bad', cancelled: 'bad', failed: 'bad', on_hold: 'bad', suspended: 'bad', archived: 'muted', ended: 'muted',
};

export function toneOf(status: string): Tone {
  return TONE[status] ?? 'muted';
}

export function statusLabel(status: string): string {
  return status.replace(/_/g, ' ');
}

/** An approved ad whose start is still ahead is "scheduled"; the same rule as the website's statusOf (web/src/ui.tsx). */
export const statusOf = (c: { status: string; startAt?: number | null }, now = Date.now()) => c.status === 'approved' && c.startAt != null && c.startAt > now ? 'scheduled' : c.status;

type Row = { status: string; spent: number; remaining: number };

export function summarize(rows: Row[]) {
  const count = (s: string) => rows.filter(r => r.status === s).length;
  return {
    total: rows.length,
    active: count('active'),
    needsAttention: rows.filter(r => r.status === 'pending' || r.status === 'changes').length,
    rejected: count('rejected'),
    spent: rows.reduce((s, r) => s + (r.spent || 0), 0),
    remaining: rows.reduce((s, r) => s + (r.remaining || 0), 0),
  };
}
