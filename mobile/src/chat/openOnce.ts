// Opening a Zap spends the view on the server, and the answer holds the only link. Refreshing the list afterwards must never
// fail or delay that answer; a failed open is still reported.
export async function openOnce<T>(open: () => Promise<T>, refresh: () => Promise<unknown>): Promise<T> {
  const r = await open();
  Promise.resolve().then(refresh).catch(() => {});
  return r;
}
