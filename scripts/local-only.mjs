// Scripts that sign in, publish, pay or change settings may only talk to this machine. Checking API_URL is not enough: a release web build
// has its server address baked in and ignores API_URL, so the browser itself is locked too.
const HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);
export const isLocal = u => { try { const x = new URL(u); return /^(https?|wss?):$/.test(x.protocol) && HOSTS.has(x.hostname) && !x.username && !x.password; } catch { return false; } };
export function assertLocal(...urls) { for (const u of urls) if (!isLocal(u)) { console.error(`Refused: ${String(u).replace(/\/\/[^@/]*@/, '//***@')} is not this machine. This script writes data and only runs against localhost.`); process.exit(2); } }
/** Blocks every request and socket from a page or context that leaves this machine. Await it before the first goto; call check() at the end. */
export async function lockToLocal(target) {
  const tried = new Set();
  await target.route('**/*', (route, req) => { const u = req.url(); if (/^(data|blob|about):/.test(u) || isLocal(u)) return route.fallback(); if (['fetch', 'xhr', 'document', 'ping'].includes(req.resourceType())) tried.add(new URL(u).host); return route.abort(); });
  await target.routeWebSocket(u => !isLocal(u.href), ws => { tried.add(new URL(ws.url()).host); ws.close(); });
  return { check() { if (!tried.size) return true; console.error(`✗ The app tried to reach ${[...tried].join(', ')}; blocked. Rebuild it with EXPO_PUBLIC_API_URL set to your local API.`); process.exitCode = 2; return false; } };
}
