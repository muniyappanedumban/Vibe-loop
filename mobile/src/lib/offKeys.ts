/** What staff read on a page that is off: the switches it needs that aren't on, or the page's own name. Empty for everybody else; `staff` comes from the server only. */
export function offKeys(cfg: unknown, of?: string[], page?: string): string {
  const c = cfg as { staff?: unknown; features?: Record<string, unknown> } | null | undefined;
  if (c?.staff !== true) return '';
  return [...(of ?? []).filter(k => c.features?.[k] !== true), ...(page ? [page] : [])].join(', ');
}
