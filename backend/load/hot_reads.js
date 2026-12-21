// Load test of the hot read paths. LOCAL COPY ONLY (never the live server): run load/run_local.sh.
// Signs in once per seeded account in setup, then every virtual user reads the feed, the Videos list, Hush lists, search and admin lists.
import http from 'k6/http';
import { check } from 'k6';
const BASE = __ENV.BASE || 'http://127.0.0.1:8765';
if (!/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE)) throw new Error('local copies only');
const VUS = Number(__ENV.VUS || 100);
export const options = { scenarios: { reads: { executor: 'constant-vus', vus: VUS, duration: __ENV.DUR || '30s' } }, summaryTrendStats: ['p(50)', 'p(95)', 'max'],
  // one line per path in the summary (the limit is only there to make k6 report it)
  thresholds: Object.fromEntries(['feed', 'feed_v2', 'hush', 'lists', 'search', 'admin_users', 'admin_reports'].flatMap(n => [[`http_req_duration{name:${n}}`, ['p(95)<60000']], [`http_req_failed{name:${n}}`, ['rate<1']]])) };
const USERS = ['riya@vibeloop.app', 'u1@demo.vibeloop.app', 'u2@demo.vibeloop.app', 'u3@demo.vibeloop.app', 'u4@demo.vibeloop.app', 'u5@demo.vibeloop.app'];
export function setup() {
  const tok = e => http.post(`${BASE}/auth/login`, JSON.stringify({ email: e, password: __ENV.PW }), { headers: { 'Content-Type': 'application/json' } }).json('token');
  return { users: USERS.map(tok).filter(Boolean), admin: tok('admin@vibeloop.app') };
}
const PATHS = [['feed', '/feed'], ['feed_v2', '/feed/v2'], ['hush', '/conv'], ['lists', '/me/chat-lists'], ['search', '/search/v3?q=a'], ['admin_users', '/admin/users'], ['admin_reports', '/admin/reports']];
export default function (d) {
  const [name, p] = PATHS[Math.floor(Math.random() * PATHS.length)];
  const t = name.startsWith('admin') ? d.admin : d.users[__VU % d.users.length];
  const r = http.get(BASE + p, { headers: { Authorization: `Bearer ${t}`, 'Accept-Encoding': 'gzip' }, tags: { name } });
  check(r, { ok: x => x.status === 200, limited: x => x.status !== 429 });
}
