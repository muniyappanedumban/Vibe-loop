// /app/?s=<Screen> opens only the screens in mobile/src/lib/webTarget.ts; anything else lands on Home or onboarding. A script that walks
// screens by address must not scan the wrong screen and report it as fine, so it asks here first (same list the app uses).
import { registerHooks } from 'node:module';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
registerHooks({ resolve(spec, ctx, next) { if (spec.startsWith('.') && !/\.[cm]?[jt]sx?$/.test(spec) && ctx.parentURL) { const u = new URL(spec + '.ts', ctx.parentURL); if (existsSync(fileURLToPath(u))) return next(u.href, ctx); } return next(spec, ctx); } });
const { allowedWebTarget, webParams } = await import('../mobile/src/lib/webTarget.ts');
export const reachable = (name, query = '') => { const q = new URLSearchParams(query); return !!allowedWebTarget(name) && webParams(name, k => q.get(k)) !== null; };
/** The screens that can be opened by address. Stops the script when some can't, unless REACHABLE_ONLY=1; then it says what was left out. */
export function onlyReachable(list, name, query) {
  const out = list.filter(s => !reachable(name(s), query(s)));
  if (!out.length) return list;
  console.log(`NOT COVERED: ${out.length} of ${list.length} screens can't be opened by address: ${[...new Set(out.map(name))].join(', ')}`);
  if (process.env.REACHABLE_ONLY !== '1') { console.error('Stopped before checking anything, so a wrong screen is never counted as a pass. Open these by tapping, or set REACHABLE_ONLY=1 to check only the rest.'); process.exit(2); }
  return list.filter(s => !out.includes(s));
}
