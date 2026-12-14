/* A map to pick an ad's area by clicking: the centre of a radius, or the corners of a map area. It only fills in the same
   radius / polygon fields the form already has; the server's checks (India only, the admin's km limits, smallest size) are unchanged. */
import { useEffect, useRef, useState } from 'react';
import { bgOk, mapNameOf, CITIES, H, INDIA, ring, tilesFor, tileUrl, toLatLng, toXY, viewFor, W, type MapBg, type View } from './mapMath';
import { inIndia } from './placeTargets';
import { pullKm } from './shopModel';

type Pt = [number, number];
export function AreaMap({ radius, corners, mode, onPick, bg, pull }: { /** pulling the circle's edge (adsCircle): the admin's limits and the new size */ pull?: { minKm: number; maxKm: number; onKm: (km: number) => void }; bg?: MapBg | null; radius: { lat: number; lng: number; km: number; minKm?: number } | null; corners: Pt[]; mode: 'radius' | 'polygon'; onPick: (lat: number, lng: number) => void }) {
  const [v, setV] = useState<View>(() => radius ? viewFor(radius.lat, radius.lng, radius.km) : corners.length ? { lat: corners[0][0], lng: corners[0][1], span: 2 } : INDIA);
  const [note, setNote] = useState(''); const svg = useRef<SVGSVGElement>(null); const drag = useRef<{ x: number; y: number; v: View; moved: boolean; ring?: { km: number; r: number; cx: number; cy: number } } | null>(null);
  const path = (pts: Pt[], close = true) => pts.map((p, i) => (i ? 'L' : 'M') + toXY(v, p[0], p[1]).map(n => n.toFixed(1)).join(' ')).join(' ') + (close ? ' Z' : '');
  const step = v.span > 20 ? 5 : v.span > 6 ? 2 : v.span > 2 ? 0.5 : v.span > 0.5 ? 0.1 : 0.02;
  const [la0, ln0] = toLatLng(v, 0, H), [la1, ln1] = toLatLng(v, W, 0); const lines: [boolean, number][] = [];
  for (let a = Math.ceil(la0 / step) * step; a <= la1; a += step) lines.push([true, +a.toFixed(4)]);
  for (let a = Math.ceil(ln0 / step) * step; a <= ln1; a += step) lines.push([false, +a.toFixed(4)]);
  // a place found by its name: the map goes there; a pull or a step only changes the circle, and it is fitted again once it no longer fits
  const spot = pull && radius ? `${radius.lat},${radius.lng}` : ''; useEffect(() => { if (spot && radius && !drag.current) setV(viewFor(radius.lat, radius.lng, radius.km)); }, [spot]);
  useEffect(() => { const c = spot ? edge() : null; if (c && !drag.current && (c.r > H / 2 || c.r < 24)) setV(viewFor(radius!.lat, radius!.lng, radius!.km)); }, [radius?.km]);
  const edge = () => { if (!radius) return null; const [cx, cy] = toXY(v, radius.lat, radius.lng), [ex, ey] = toXY(v, ...ring(radius.lat, radius.lng, radius.km, 4)[0]); return { km: radius.km, r: Math.hypot(ex - cx, ey - cy), cx, cy }; };
  const zoom = (f: number) => setV(p => ({ ...p, span: Math.min(40, Math.max(0.05, p.span * f)) }));
  return (
    <div className="areamap" data-mscreen="AreaMap">
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="application" aria-label={mode === 'radius' ? 'Map: click to set the centre of the area' : 'Map: click to add a corner of the area'}
        onPointerDown={e => { const b = svg.current!.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width, py = (e.clientY - b.top) * H / b.height; const c = edge(); const near = !!c && !!pull && Math.abs(Math.hypot(px - c.cx, py - c.cy) - c.r) < 16;
          drag.current = { x: e.clientX, y: e.clientY, v, moved: near, ...(near ? { ring: c! } : {}) }; (e.target as Element).setPointerCapture?.(e.pointerId); }}
        onPointerMove={e => { const d = drag.current; if (!d) return; const r = svg.current!.getBoundingClientRect(); if (d.ring) { pull?.onKm(pullKm(d.ring.km, d.ring.r, Math.hypot((e.clientX - r.left) * W / r.width - d.ring.cx, (e.clientY - r.top) * H / r.height - d.ring.cy), pull)); return; } const dx = (e.clientX - d.x) * W / r.width, dy = (e.clientY - d.y) * H / r.height;
          if (Math.abs(dx) + Math.abs(dy) > 4) { d.moved = true; const [la, ln] = toLatLng(d.v, W / 2 - dx, H / 2 - dy); setV({ ...d.v, lat: la, lng: ln }); } }}
        onPointerUp={e => { const d = drag.current; drag.current = null; if (!d || d.moved) return; const r = svg.current!.getBoundingClientRect();
          const [la, ln] = toLatLng(v, (e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height);
          if (!inIndia(la, ln)) return setNote('That point is outside India'); setNote(''); onPick(la, ln); }}>
        <rect width={W} height={H} className="areamap__bg" />
        {bgOk(bg) ? <g aria-hidden="true">{tilesFor(v).map(t => <image key={`${t.z}/${t.x}/${t.y}`} href={tileUrl(bg.url, t)} x={t.left} y={t.top} width={t.size + 0.5} height={t.size + 0.5} preserveAspectRatio="none" />)}</g> : null}
        {lines.map(([isLat, a]) => { const [x, y] = isLat ? toXY(v, a, v.lng) : toXY(v, v.lat, a); return isLat
          ? <g key={'a' + a}><line x1={0} x2={W} y1={y} y2={y} className="areamap__grid" /><text x={4} y={y - 3} className="areamap__tick">{pull ? '' : `${a}° N`}</text></g>
          : <g key={'o' + a}><line y1={0} y2={H} x1={x} x2={x} className="areamap__grid" /><text x={x + 3} y={H - 5} className="areamap__tick">{pull ? '' : `${a}° E`}</text></g>; })}
        {radius ? <path d={path(ring(radius.lat, radius.lng, radius.km)) + (radius.minKm ? ' ' + path(ring(radius.lat, radius.lng, radius.minKm)) : '')} fillRule="evenodd" className="areamap__area" /> : null}
        {radius ? (() => { const [x, y] = toXY(v, radius.lat, radius.lng); return <circle cx={x} cy={y} r={3.5} className="areamap__dot" />; })() : null}
        {pull && edge() ? <circle cx={edge()!.cx + edge()!.r} cy={edge()!.cy} r={9} className="areamap__pull" /> : null}
        {corners.length >= 3 ? <path d={path(corners)} className="areamap__area" /> : corners.length ? <path d={path(corners, false)} className="areamap__draft" /> : null}
        {corners.map((p, i) => { const [x, y] = toXY(v, p[0], p[1]); return <circle key={i} cx={x} cy={y} r={4} className="areamap__corner" />; })}
        {CITIES.map(([n, la, ln]) => { const [x, y] = toXY(v, la, ln); return x < 0 || x > W || y < 0 || y > H ? null : <g key={n}><circle cx={x} cy={y} r={2.5} className="areamap__city" /><text x={x + 5} y={y + 4} className="areamap__name">{n}</text></g>; })}
      </svg>
      <div className="row"><button type="button" className="btn btn--sm" aria-label="Zoom in" onClick={() => zoom(0.5)}>+</button><button type="button" className="btn btn--sm" aria-label="Zoom out" onClick={() => zoom(2)}>−</button>
        <button type="button" className="btn btn--link" onClick={() => setV(INDIA)}>All India</button>
        {radius ? <button type="button" className="btn btn--link" onClick={() => setV(viewFor(radius.lat, radius.lng, radius.km))}>Show my area</button> : null}
        <span className="muted small">{mode === 'radius' ? pull && radius ? 'Click to move the centre. Pull the round handle to change the circle.' : 'Click to set the centre.' : 'Click to add a corner.'} Drag to move.</span></div>
      <div className="muted small" style={{ display: 'flex', gap: 6, alignItems: 'baseline' }}><b>{mapNameOf(bg)}</b>{bgOk(bg) && bg.credit ? <span>{bg.credit}</span> : null}</div>
      {note ? <p className="muted small" role="status">{note}</p> : null}
    </div>
  );
}
