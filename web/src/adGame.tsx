// Playable ad (switch playableAd, OFF): the advertiser puts a small game on the picture of one ad (server: backend/app/playable_ad.py). A new game is read by
// staff with the rest of the ad, so an approved ad goes back to them first. No reward, no extra price. Nothing shows while the switch is off.
import { useEffect, useState } from 'react';
import { api } from './api';

type Game = { game: 'cold' | 'wipe' | null; status: string; fits: boolean };
export function AdGamePick({ id, status, done }: { id: string; status: string; done: () => void }) {
  const [g, setG] = useState<Game | null>(null), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  useEffect(() => { let live = true; api<Game>(`/business/creatives/${id}/game`).then(r => { if (live) setG(r); }, () => { if (live) setG(null); }); return () => { live = false; }; }, [id, status]);
  if (!g || !(g.fits || g.game)) return null;
  const save = async (game: Game['game']) => { setBusy(true); setMsg(''); try { const r = await api<Game>(`/business/creatives/${id}/game`, { method: 'PUT', body: { game } }); setG(r); if (r.status !== status) done(); } catch (e) { setMsg(e instanceof Error ? e.message : 'Not saved'); } finally { setBusy(false); } };
  return <div><label className="small">Small game on the picture{' '}
    <select value={g.game ?? ''} disabled={busy || status === 'pending'} onChange={e => save((e.target.value || null) as Game['game'])}><option value="">None</option><option value="cold">Rub it until it is ice cold</option><option value="wipe">Wipe the frost away</option></select></label>
    <p className="small muted">People start it with a tap and can close it at once. It always says that it is an ad, and it gives no reward. Only people known to be 18 see it.{status === 'approved' ? ' With a new game this ad stops until our staff has looked at it again.' : ''}</p>
    {msg ? <p className="small" role="alert">{msg}</p> : null}</div>;
}
