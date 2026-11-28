/* Motion for the admin web (owner-approved catalogue, area "Admin panel (web)"). Same rules as the app's useMotion:
   off when the admin master (theme.social.motion.enabled) / area / place is off, or the browser asks for reduced motion.
   Each place is a CSS animation gated by a data attribute on <body>, so a switched-off place simply doesn't animate.
   Places: admin.error_field (field shakes), admin.approval_queue (rows slide in), admin.save (button fills then tick),
   admin.preview_frame (phone frame zooms), admin.dashboard_numbers (count up via CSS fade), admin.publish (stamp),
   admin.rollback (arrow loops back), admin.upload_artwork (ring fills). */
import { API_URL } from './api';
export const ADMIN_MOTION = ['admin.dashboard_numbers', 'admin.save', 'admin.publish', 'admin.preview_frame', 'admin.approval_queue',
  'admin.rollback', 'admin.error_field', 'admin.upload_artwork'] as const;
const AREA = 'Admin panel (web)';

export function allowed(cfg: any, key: string, reduced: boolean): boolean {
  if (reduced || !(ADMIN_MOTION as readonly string[]).includes(key)) return false;
  if (cfg?.theme?.social?.motion?.enabled === false) return false;
  const m = cfg?.motion ?? {};
  if (m.areas?.[AREA] === false || m.areas?.['admin-panel-web'] === false) return false;
  const p = m.places?.[key]; return typeof p === 'boolean' ? p : true;   // catalogue default: on
}

export function applyMotion(cfg: any) {
  const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  for (const k of ADMIN_MOTION) document.body.dataset['m' + k.replace('admin.', '_')] = allowed(cfg, k, reduced) ? 'on' : 'off';
}

export async function initMotion() {
  try { const r = await fetch(API_URL + '/app-config'); applyMotion(r.ok ? await r.json() : {}); }
  catch { applyMotion({}); }   // API down: catalogue defaults, still honouring reduced motion
}

/** After a successful admin action: brief "done" state on the clicked button. The CSS decides per place whether it animates
 *  (admin.save → tick, admin.publish → stamp, admin.rollback → arrow loops back); motion off = no class effect. */
export function markDone(btn: HTMLElement, msg?: string) {
  const m = (msg || '').toLowerCase();
  const cls = /roll(ed)? ?back|restored/.test(m) ? 'rolled-back' : /publish/.test(m) ? 'published' : 'saved';
  btn.classList.add(cls); setTimeout(() => btn.classList.remove(cls), 1400);
}
