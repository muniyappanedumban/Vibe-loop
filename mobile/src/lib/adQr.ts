// Brand QR Connect helpers (pure): the full link a code opens, and the total of its daily scan counts.
export type QrRow = { creativeId: string; code: string; path: string; scans: Record<string, number> };

export const qrLink = (apiUrl: string, path: string) => `${(apiUrl || '').replace(/\/+$/, '')}${path.startsWith('/') ? path : `/${path}`}`;

export const scansTotal = (scans: Record<string, number> | null | undefined) =>
  Object.values(scans ?? {}).reduce((s, n) => s + (Number.isFinite(n) && n > 0 ? n : 0), 0);
