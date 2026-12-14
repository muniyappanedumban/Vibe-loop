// Admin panel motions (motion catalogue area "admin-panel-web", every place OFF by default). The admin's own config base decides:
// a key is on only when motion.places[key] === true, the area isn't switched off and the motion master isn't off. Reduced motion: no motion (CSS).
// The ten "admin-uploaded-graphics" keys are app artwork (mobile: Onboarding, ProfileHero ...), not admin-panel moments: not handled here.
export const ADMIN_KEYS = ['admin.dashboard_numbers', 'admin.save', 'admin.publish', 'admin.preview_frame', 'admin.approval_queue',
  'admin.rollback', 'admin.error_field', 'admin.upload_artwork'] as const;
export const AREA = 'admin-panel-web';
export const cls = (k: string) => 'mo-' + k.replace(/[^a-zA-Z0-9]+/g, '-');
type Motion = { master?: unknown; areas?: Record<string, unknown>; places?: Record<string, unknown> } | null | undefined;

export function enabledAdminKeys(m: Motion): string[] {
  if (!m || m.master === false || m.areas?.[AREA] === false) return [];
  return ADMIN_KEYS.filter(k => m.places?.[k] === true);
}

/** Publish and Roll back are buttons without their own class: the moment is the click, marked for 600 ms. */
export const clickKey = (text: string): string | null => {
  const t = text.trim().toLowerCase();
  return t.startsWith('publish') ? 'admin.publish' : t.startsWith('roll back') || t === 'restore' ? 'admin.rollback' : null;
};

let applied: string[] = [];
export function applyAdminMotion(m: Motion, root: HTMLElement = document.documentElement) {
  const on = enabledAdminKeys(m);
  for (const k of applied) root.classList.remove(cls(k));
  for (const k of on) root.classList.add(cls(k));
  applied = on;
}

let wired = false;
export function wireClickMoments(doc: Document = document) {
  if (wired) return; wired = true;
  doc.addEventListener('click', e => {
    const b = (e.target as Element | null)?.closest?.('button'); if (!b) return;
    const k = clickKey(b.textContent ?? ''); if (!k || !doc.documentElement.classList.contains(cls(k))) return;
    b.classList.remove('mo-moment'); void (b as HTMLElement).offsetWidth; b.classList.add('mo-moment');
    setTimeout(() => b.classList.remove('mo-moment'), 600);
  }, true);
}
