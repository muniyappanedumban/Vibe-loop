// Ad picture effects (switch adEffects, OFF): the advertiser chooses one entrance and one highlight for a creative, from the effects admin
// allows. Nothing shows while the switch is off (the server answers "Not available"). The preview plays them on the ad's own picture; the
// delivered ad on Glow plays the same (mobile AdEffect). Never more than a look: the ad's review, budget and payment are untouched.
import { useEffect, useState, type CSSProperties } from 'react';
import { api } from './api';
import { vars, type Def } from './effects';

type Choices = { entrance: Def[]; highlight: Def[] };
type Pick = { entrance: string | null; highlight: string | null };
const OV: Record<string, number> = { dots: 5, confetti: 8 };

export function AdEffectsPick({ id, picture }: { id: string; picture?: string }) {
  const [ch, setCh] = useState<Choices | null>(null); const [pick, setPick] = useState<Pick>({ entrance: null, highlight: null });
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [play, setPlay] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([api<Choices>('/business/ad-effects'), api<Pick>(`/business/creatives/${id}/effects`)])
      .then(([c, p]) => { if (live) { setCh(c); setPick(p); } }).catch(() => { if (live) setCh(null); });      // off, or not this account's: nothing to show
    return () => { live = false; };
  }, [id]);
  if (!ch || (!ch.entrance.length && !ch.highlight.length)) return null;
  const ent = ch.entrance.find(d => d.id === pick.entrance), hi = ch.highlight.find(d => d.id === pick.highlight);
  const save = async (next: Pick) => {
    setPick(next); setBusy(true); setMsg(''); setPlay(n => n + 1);
    try { await api(`/business/creatives/${id}/effects`, { method: 'PUT', body: next }); setMsg('Saved'); } catch (e) { setMsg(e instanceof Error ? e.message : 'Not saved'); } finally { setBusy(false); }
  };
  const one = (part: keyof Pick, list: Def[], label: string) => (
    <label className="small">{label}{' '}
      <select value={pick[part] ?? ''} disabled={busy} onChange={e => save({ ...pick, [part]: e.target.value || null })}>
        <option value="">None</option>{list.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
      </select></label>);
  const hiStyle = hi ? { ...vars(hi, null), animationDelay: ent ? `${vars(ent, null)['--d']}` : '0s' } as CSSProperties : undefined;
  return (
    <div className="ad-effects" data-mscreen="AdEffects">
      <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{one('entrance', ch.entrance, 'Entrance')}{one('highlight', ch.highlight, 'Highlight')}
        <button type="button" className="btn btn--link" onClick={() => setPlay(n => n + 1)}>Play again</button></div>
      <div key={play} aria-label="Effect preview" role="img" style={{ marginTop: 8, width: 180, height: 110, borderRadius: 12, overflow: 'hidden', position: 'relative', perspective: 600 }}>
        <div className={ent ? `lvfx${ent.d3 ? ' lvfx-3d' : ''}` : undefined} style={{ width: '100%', height: '100%', ...(ent ? vars(ent, null) as CSSProperties : null) }}>
          <div className={hi && hi.web ? `lvfx${hi.d3 ? ' lvfx-3d' : ''}` : undefined} style={{ width: '100%', height: '100%', position: 'relative', background: picture ? `center/cover url("${picture}")` : 'linear-gradient(135deg,#8f7bff,#ff9a6b)', ...(hi?.web ? hiStyle : null) }}>
            {hi?.ov ? <span className={`lvfx-ov lvfx-${hi.ov}`} style={hiStyle}>{Array.from({ length: OV[hi.ov] ?? 1 }, (_, i) => <i key={i} style={{ left: OV[hi.ov!] ? `${10 + i * (80 / OV[hi.ov!])}%` : undefined, animationDelay: `${i * 0.2}s` }} />)}</span> : null}
          </div>
        </div>
      </div>
      {msg ? <p className="small muted" role="status">{msg}</p> : null}
    </div>
  );
}
