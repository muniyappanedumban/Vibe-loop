/* A file that needs the staff sign-in: loaded with the token, shown from memory and let go when the page closes. */
import { useEffect, useState } from 'react';
import { API_URL, getToken } from '../api';

const load = async (path: string) => { const r = await fetch(API_URL + path, { headers: { Authorization: 'Bearer ' + getToken() } }); if (!r.ok) throw new Error('This file is not there'); return r.blob(); };
export async function saveStaffFile(path: string, name: string) { const u = URL.createObjectURL(await load(path)); const a = document.createElement('a'); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 10_000); }
export function StaffPicture({ path, alt, h = 120 }: { path: string; alt: string; h?: number }) {
  const [u, setU] = useState<string | null>(null); const [gone, setGone] = useState(false);
  useEffect(() => { let mine = '', here = true; setU(null); setGone(false); load(path).then(b => { if (!here) return; mine = URL.createObjectURL(b); setU(mine); }).catch(() => here && setGone(true)); return () => { here = false; if (mine) URL.revokeObjectURL(mine); }; }, [path]);
  return u ? <img src={u} alt={alt} style={{ height: h, maxWidth: '100%', objectFit: 'contain', borderRadius: 10 }} /> : <span className="muted small" role="status">{gone ? 'The picture can’t be shown.' : 'Loading…'}</span>;
}
