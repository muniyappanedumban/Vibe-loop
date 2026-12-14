/* Enterprise branch map (switch entBranchMap, off): a company's branches on the Ads website's map. Pins by status, groups when zoomed
   out, each branch's service radius, and a filter by brand, zone and status. Read-only: it shows what GET /ent/branches returned. */
import { useMemo, useRef, useState } from 'react';
import { bgOk, mapNameOf, H, INDIA, ring, tilesFor, tileUrl, toLatLng, toXY, W, type MapBg, type View } from './mapMath';
import { choices, filtered, grouped, placed, radiusKm, STATUS, statusOf, viewOfAll, type Branch } from './entBranchMap.ts';

const Mark = ({ shape, color, r = 7 }: { shape: string; color: string; r?: number }) =>
  shape === 'square' ? <rect x={-r} y={-r} width={2 * r} height={2 * r} rx={2} fill={color} stroke="#fff" strokeWidth={2} />
  : shape === 'cross' ? <g><circle r={r + 1} fill="#fff" stroke={color} strokeWidth={2} /><path d={`M${-r / 2} ${-r / 2}L${r / 2} ${r / 2}M${r / 2} ${-r / 2}L${-r / 2} ${r / 2}`} stroke={color} strokeWidth={2} strokeLinecap="round" /></g>
  : shape === 'ring' ? <circle r={r} fill="#fff" stroke={color} strokeWidth={3} />
  : <circle r={r} fill={color} stroke="#fff" strokeWidth={2} />;

export function EntBranchMap({ items, bg }: { items: Branch[]; bg?: MapBg | null }) {
  const [f, setF] = useState<{ brand?: string; zone?: string; status?: string }>({}); const shown = useMemo(() => filtered(items, f), [items, f]);
  const [v, setV] = useState<View>(() => viewOfAll(items, INDIA)); const [sel, setSel] = useState<Branch[] | null>(null);
  const svg = useRef<SVGSVGElement>(null); const drag = useRef<{ x: number; y: number; v: View } | null>(null);
  const { brands, zones } = useMemo(() => choices(items), [items]); const pins = useMemo(() => grouped(shown, v), [shown, v]);
  const zoom = (k: number) => setV(p => ({ ...p, span: Math.min(40, Math.max(0.05, p.span * k)) }));
  const noPlace = shown.length - shown.filter(placed).length;
  const path = (pts: [number, number][]) => pts.map((p, i) => (i ? 'L' : 'M') + toXY(v, p[0], p[1]).map(n => n.toFixed(1)).join(' ')).join(' ') + ' Z';
  const pick = (k: 'brand' | 'zone' | 'status', label: string, opts: [string, string][]) => <label className="small">{label}{' '}
    <select value={f[k] ?? ''} onChange={e => { setF({ ...f, [k]: e.target.value || undefined }); setSel(null); }}><option value="">All</option>{opts.map(([val, name]) => <option key={val} value={val}>{name}</option>)}</select></label>;
  return (
    <div className="areamap" data-mscreen="EntBranchMap">
      <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>
        {pick('brand', 'Brand', brands.map(b => [b, b]))}{pick('zone', 'Zone', zones.map(z => [z, z]))}
        {pick('status', 'Status', Object.entries(STATUS).filter(([k]) => k !== 'other').map(([k, s]) => [k, s.label]))}
        <span className="small muted" role="status">{shown.length} {shown.length === 1 ? 'branch' : 'branches'}{noPlace ? `, ${noPlace} without a map position` : ''}</span>
      </div>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="group" aria-label="Map of branches. Drag to move." style={{ cursor: 'grab' }}
        onPointerDown={e => { drag.current = { x: e.clientX, y: e.clientY, v }; }}
        onPointerMove={e => { const d = drag.current; if (!d) return; const r = svg.current!.getBoundingClientRect(); const dx = (e.clientX - d.x) * W / r.width, dy = (e.clientY - d.y) * H / r.height;
          if (Math.abs(dx) + Math.abs(dy) > 4) { const [la, ln] = toLatLng(d.v, W / 2 - dx, H / 2 - dy); setV({ ...d.v, lat: la, lng: ln }); } }}
        onPointerUp={() => { drag.current = null; }} onPointerLeave={() => { drag.current = null; }}>
        <rect width={W} height={H} className="areamap__bg" />
        {bgOk(bg) ? <g aria-hidden="true">{tilesFor(v).map(t => <image key={`${t.z}/${t.x}/${t.y}`} href={tileUrl(bg.url, t)} x={t.left} y={t.top} width={t.size + 0.5} height={t.size + 0.5} preserveAspectRatio="none" />)}</g> : null}
        {pins.filter(p => p.items.length === 1).map(p => { const b = p.items[0]; const km = radiusKm(b); return km && placed(b) ? <path key={'r' + b.id} d={path(ring(b.lat, b.lng, km))} fill={statusOf(b).color + '22'} stroke={statusOf(b).color} strokeWidth={1.5} /> : null; })}
        {pins.map(p => { const one = p.items.length === 1 ? p.items[0] : null; const s = one ? statusOf(one) : null;
          const name = one ? `${one.name}, ${s!.label}` : `${p.items.length} branches here. Open the list.`;
          return <g key={p.items[0].id} transform={`translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})`} role="button" tabIndex={0} aria-label={name} style={{ cursor: 'pointer' }}
            onClick={() => setSel(p.items)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(p.items); } }}>
            {one ? <Mark shape={s!.shape} color={s!.color} /> : <><circle r={15} fill="#0E1C44" stroke="#fff" strokeWidth={2} /><text textAnchor="middle" dy={4} fontSize={12} fontWeight={700} fill="#fff">{p.items.length}</text></>}
          </g>; })}
      </svg>
      <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>
        <button type="button" className="btn" onClick={() => zoom(0.5)} aria-label="Zoom in">+</button><button type="button" className="btn" onClick={() => zoom(2)} aria-label="Zoom out">−</button>
        <button type="button" className="btn" onClick={() => { setV(viewOfAll(shown, INDIA)); setSel(null); }}>Show all</button>
        {Object.entries(STATUS).filter(([k]) => k !== 'other').map(([k, s]) => <span key={k} className="small" style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
          <svg width={18} height={18} viewBox="-10 -10 20 20" aria-hidden="true"><Mark shape={s.shape} color={s.color} r={6} /></svg>{s.label}</span>)}
        <span className="small muted" style={{ display: 'inline-flex', gap: 6, alignItems: 'baseline' }}><b>{mapNameOf(bg)}</b>{bgOk(bg) && bg.credit ? <details><summary aria-label="Map data credit" style={{ cursor: 'pointer' }}>i</summary>{bg.credit}</details> : null}</span>
      </div>
      {!shown.length ? <p className="small muted">No branch matches this filter.</p> : null}
      {sel ? <table><thead><tr><th>Branch</th><th>Brand</th><th>Zone</th><th>City</th><th>Status</th><th>Radius</th></tr></thead><tbody>
        {sel.map(b => <tr key={b.id}><td><b>{b.name}</b>{b.code ? <span className="muted"> {b.code}</span> : null}</td><td>{b.brand ?? ''}</td><td>{b.zone ?? ''}</td><td>{[b.city, b.state, b.pincode].filter(Boolean).join(', ')}</td>
          <td>{statusOf(b).label}</td><td>{radiusKm(b) ? `${radiusKm(b)} km` : ''}</td></tr>)}</tbody></table> : null}
    </div>
  );
}
