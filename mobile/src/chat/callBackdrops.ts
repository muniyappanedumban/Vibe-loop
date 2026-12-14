// Pictures behind you in a video call (features.callBackground, OFF). No picture files and nothing downloaded: each one is two colours
// drawn in this browser, so there is no licence to check and nothing is sent anywhere. Pure part first, for node tests.
export type Backdrop = { id: string; name: string; from: string; to: string };
export const BACKDROPS: Backdrop[] = [
  { id: 'dusk', name: 'Dusk', from: '#1B2A4A', to: '#C4577A' },
  { id: 'sea', name: 'Sea', from: '#0E7C86', to: '#BFE9E4' },
  { id: 'sand', name: 'Sand', from: '#E9D8B4', to: '#B98B5A' },
  { id: 'night', name: 'Night', from: '#0B1020', to: '#2B3A67' },
  { id: 'leaf', name: 'Leaf', from: '#1F5D43', to: '#CFE8B9' },
  { id: 'studio', name: 'Studio', from: '#F3F4F6', to: '#C9CED6' },
];
export type Mode = 'none' | 'blur' | string;   // a string other than none/blur is a backdrop id
/** The next choice when the person taps "Picture behind me": none → first → … → last → none. Blur is its own button. */
export function nextBackdrop(cur: Mode): Mode {
  const i = BACKDROPS.findIndex(b => b.id === cur); if (i < 0) return BACKDROPS[0].id;
  return i + 1 < BACKDROPS.length ? BACKDROPS[i + 1].id : 'none';
}
export const backdropName = (m: Mode): string | null => BACKDROPS.find(b => b.id === m)?.name ?? null;
/** Draws the backdrop here and returns it as a picture address; null where there is no canvas (the phone app, node). */
export function backdropUrl(id: string, w = 1280, h = 720): string | null {
  const b = BACKDROPS.find(x => x.id === id); const d: any = (globalThis as any).document; if (!b || !d?.createElement) return null;
  const c = d.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext?.('2d'); if (!g) return null;
  const grad = g.createLinearGradient(0, 0, w, h); grad.addColorStop(0, b.from); grad.addColorStop(1, b.to); g.fillStyle = grad; g.fillRect(0, 0, w, h);
  return c.toDataURL('image/jpeg', 0.9);
}
