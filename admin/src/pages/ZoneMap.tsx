/* Draw a zone's area on the map: circle (centre + km), hexagon, polygon, or typed coordinates. The areas are saved with the zone
   (Zones page, one save), so a zone's switches, limits, festivals and ad zones apply inside them. Drawn areas work only while the
   "Drawn map areas" switch (features.mapZones) is ON; the server places a person by the PIN code on their profile, never by live position. */
import { useEffect, useRef, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { CITIES, contains, H, INDIA, inIndia, MAX_SHAPES, pointsOf, shapeError, shapeText, toLatLng, toXY, W, type Shape, type View } from '../mapShapes';
import type { Zone } from '../zones';
import { TileCredit, TileLayer, useMapTiles } from './MapTiles';

type Tool = 'circle' | 'hexagon' | 'polygon' | 'test';
const TOOLS: [Tool, string, string][] = [['circle', 'Circle', 'Click the centre. The size is the km box.'], ['hexagon', 'Hexagon', 'Click the centre. Corners are the km box away.'],
  ['polygon', 'Polygon', 'Click each corner, then Finish.'], ['test', 'Check a point', 'Click anywhere to see which zone that place falls in.']];

export function ZoneMap({ zs, setShapes, plain }: { zs: [string, Zone][]; setShapes: (k: string, s: Shape[]) => void; plain?: { title: string; note: string } }) {
  const { Card, Pill } = KIT;
  const [zk, setZk] = useState(zs[0]?.[0] ?? ''); const [tool, setTool] = useState<Tool>('circle'); const [km, setKm] = useState(5); const [v, setV] = useState<View>(INDIA);
  const [draft, setDraft] = useState<[number, number][]>([]); const [msg, setMsg] = useState<string | null>(null); const [hit, setHit] = useState<{ at: [number, number]; text: string } | null>(null);
  const [coord, setCoord] = useState(''); const [on, setOn] = useState<boolean | null>(null); const [reach, setReach] = useState<{ pins: number; located: number } | null>(null);
  const tiles = useMapTiles();
  const svg = useRef<SVGSVGElement>(null); const drag = useRef<{ x: number; y: number; v: View; moved: boolean } | null>(null);
  useEffect(() => { if (!plain) return; api<{ on: boolean }>('/admin/zones/at?lat=21&lng=78').then(r => setOn(r.on)).catch(() => {}); }, [plain]);
  const zone = zs.find(x => x[0] === zk)?.[1]; const mine = zone?.shapes ?? [];
  useEffect(() => { if (!zs.some(x => x[0] === zk)) setZk(zs[0]?.[0] ?? ''); }, [zs, zk]);
  useEffect(() => { setReach(null); if (!zk || plain) return; let live = true;
    api<{ pins: number; located: number; on: boolean }>('/admin/zones/reach?zone=' + encodeURIComponent(zk)).then(r => { if (live) { setReach(r); setOn(r.on); } }).catch(() => { if (live) setReach(null); });      // an unsaved zone has no answer yet
    return () => { live = false; }; }, [zk]);

  const add = (s: Shape) => { const why = shapeError(s); if (why) return setMsg(why); if (mine.length >= MAX_SHAPES) return setMsg(`A zone holds at most ${MAX_SHAPES} areas`); setShapes(zk, [...mine, s]); setMsg(plain ? 'Area added. Save changes to keep it.' : 'Area added. Save zones to keep it.'); };
  const place = (lat: number, lng: number) => {
    setMsg(null);
    if (!inIndia(lat, lng)) return setMsg('That point is outside India');
    if (tool === 'test') { const all = zs.flatMap(([k, z]) => (z.shapes ?? []).filter(s => contains(s, lat, lng)).map(() => k)); return setHit({ at: [lat, lng], text: all.length ? `Inside: ${[...new Set(all)].join(', ')}` : 'No drawn area here' }); }
    if (!zk) return setMsg('Pick a zone first');
    if (tool === 'polygon') return setDraft([...draft, [lat, lng]]);
    add({ type: tool, lat, lng, km });
  };
  const xy = (e: { clientX: number; clientY: number }) => { const r = svg.current!.getBoundingClientRect(); return [(e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height] as [number, number]; };
  const zoom = (f: number) => setV(p => ({ ...p, span: Math.min(40, Math.max(0.05, p.span * f)) }));
  const path = (pts: [number, number][]) => pts.map((p, i) => (i ? 'L' : 'M') + toXY(v, p[0], p[1]).map(n => n.toFixed(1)).join(' ')).join(' ') + ' Z';
  const step = v.span > 20 ? 5 : v.span > 6 ? 2 : v.span > 2 ? 0.5 : v.span > 0.5 ? 0.1 : 0.02;
  const [la0, ln0] = toLatLng(v, 0, H), [la1, ln1] = toLatLng(v, W, 0); const lines: [boolean, number][] = [];
  for (let a = Math.ceil(la0 / step) * step; a <= la1; a += step) lines.push([true, +a.toFixed(4)]);
  for (let a = Math.ceil(ln0 / step) * step; a <= ln1; a += step) lines.push([false, +a.toFixed(4)]);
  const kmWide = Math.round((la1 - la0) * 111.32);

  return <Card title={plain?.title ?? 'Draw areas on the map'} extra={on == null ? null : <Pill tone={on ? 'violet' : 'gray'}>{on ? 'Drawn areas: ON' : 'Drawn areas: OFF'}</Pill>}>
    <p className="muted small">{plain?.note ?? "An area you draw becomes part of the zone, so that zone's settings, festivals and ad zones apply inside it. A smaller area inside a bigger one wins. People are placed by the PIN code on their profile, never by live position."}
      {on === false ? <> Drawn areas change nothing until you turn on <a className="link" href="#/search?q=mapZones">Drawn map areas</a>.</> : null}</p>
    <div className="zmbar">
      {plain ? null : <label className="small">Zone <select value={zk} onChange={e => { setZk(e.target.value); setDraft([]); }}>{zs.map(([k, z]) => <option key={k} value={k}>{z.name || k}{z.parent ? ` (part of ${z.parent})` : ''}</option>)}</select></label>}
      <div className="tabs" role="group" aria-label="Drawing tool">{TOOLS.map(([k, name]) => <button key={k} type="button" className={tool === k ? 'on' : ''} aria-pressed={tool === k} onClick={() => { setTool(k); setDraft([]); setHit(null); }}>{name}</button>)}</div>
      {tool === 'circle' || tool === 'hexagon' ? <label className="small">Size (km) <input type="number" min={0.1} max={500} step={0.1} value={km} onChange={e => setKm(Number(e.target.value))} style={{ width: 90 }} /></label> : null}
      {tool === 'polygon' ? <span className="row"><button type="button" className="btn sm prism" disabled={draft.length < 3} onClick={() => { add({ type: 'polygon', points: draft }); setDraft([]); }}>Finish ({draft.length})</button>
        <button type="button" className="btn sm ghost" disabled={!draft.length} onClick={() => setDraft(draft.slice(0, -1))}>Undo corner</button></span> : null}
    </div>
    <p className="small muted">{TOOLS.find(t => t[0] === tool)![2]} Drag to move the map.</p>
    <div className="zmwrap">
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="zmap" role="application" aria-label="Map of India for drawing zone areas"
        onPointerDown={e => { drag.current = { ...{ x: e.clientX, y: e.clientY }, v, moved: false }; (e.target as Element).setPointerCapture?.(e.pointerId); }}
        onPointerMove={e => { const d = drag.current; if (!d) return; const r = svg.current!.getBoundingClientRect(); const dx = (e.clientX - d.x) * W / r.width, dy = (e.clientY - d.y) * H / r.height;
          if (Math.abs(dx) + Math.abs(dy) > 4) { d.moved = true; const [la, ln] = toLatLng(d.v, W / 2 - dx, H / 2 - dy); setV({ ...d.v, lat: la, lng: ln }); } }}
        onPointerUp={e => { const d = drag.current; drag.current = null; if (d && !d.moved) { const [x, y] = xy(e); const [la, ln] = toLatLng(v, x, y); place(la, ln); } }}>
        <rect width={W} height={H} className="zmbg" /><TileLayer cfg={tiles} v={v} />
        {lines.map(([isLat, a]) => { const [x, y] = isLat ? toXY(v, a, v.lng) : toXY(v, v.lat, a); return isLat
          ? <g key={'a' + a}><line x1={0} x2={W} y1={y} y2={y} className="zmgrid" /><text x={4} y={y - 3} className="zmtick">{a}° N</text></g>
          : <g key={'o' + a}><line y1={0} y2={H} x1={x} x2={x} className="zmgrid" /><text x={x + 3} y={H - 5} className="zmtick">{a}° E</text></g>; })}
        {zs.filter(x => x[0] !== zk).flatMap(([k, z]) => (z.shapes ?? []).map((s, i) => <path key={k + i} d={path(pointsOf(s))} className="zmother"><title>{z.name || k}</title></path>))}
        {mine.map((s, i) => <path key={i} d={path(pointsOf(s))} className="zmmine" />)}
        {draft.length ? <path d={path(draft).replace(' Z', '')} className="zmdraft" /> : null}
        {draft.map((p, i) => { const [x, y] = toXY(v, p[0], p[1]); return <circle key={i} cx={x} cy={y} r={4} className="zmcorner" />; })}
        {CITIES.map(([n, la, ln]) => { const [x, y] = toXY(v, la, ln); return x < 0 || x > W || y < 0 || y > H ? null : <g key={n}><circle cx={x} cy={y} r={2.5} className="zmcity" /><text x={x + 5} y={y + 4} className="zmname">{n}</text></g>; })}
        {hit ? (() => { const [x, y] = toXY(v, hit.at[0], hit.at[1]); return <g><circle cx={x} cy={y} r={6} className="zmhit" /><text x={x + 9} y={y - 8} className="zmhittext">{hit.text}</text></g>; })() : null}
      </svg>
      <div className="zmzoom"><button type="button" className="btn sm ghost" aria-label="Zoom in" onClick={() => zoom(0.5)}>+</button><button type="button" className="btn sm ghost" aria-label="Zoom out" onClick={() => zoom(2)}>−</button>
        <button type="button" className="btn sm ghost" disabled={v === INDIA} onClick={() => setV(INDIA)}>All India</button><span className="small muted">View is about {kmWide.toLocaleString('en-IN')} km tall</span></div>
    </div>
    <TileCredit cfg={tiles} />
    <form className="zmbar mt" onSubmit={e => { e.preventDefault(); const m = coord.split(/[,\s]+/).filter(Boolean).map(Number);
      if (m.length !== 2 || m.some(n => !Number.isFinite(n))) return setMsg('Type latitude, longitude. For example 12.1211, 78.1582'); setV(p => ({ ...p, lat: m[0], lng: m[1], span: Math.min(p.span, 2) })); place(m[0], m[1]); }}>
      <label className="small grow">By coordinates <input placeholder="12.1211, 78.1582" value={coord} onChange={e => setCoord(e.target.value)} aria-label="Latitude, longitude" /></label>
      <button className="btn sm ghost" disabled={!coord.trim()}>{tool === 'test' ? 'Check this point' : tool === 'polygon' ? 'Add corner here' : `Add ${tool} here`}</button></form>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <h4 className="zmh">{plain ? 'Areas' : `Areas of ${zone?.name || zk || 'this zone'}`}</h4>
    {mine.length ? mine.map((s, i) => <div key={i} className="frow"><div className="grow small">{shapeText(s)}</div>
      <button type="button" className="btn sm ghost" onClick={() => { const c = s.type === 'polygon' ? s.points[0] : [s.lat, s.lng]; setV({ lat: c[0], lng: c[1], span: s.type === 'polygon' ? 2 : Math.max(0.05, s.km / 25) }); }}>Show</button>
      <button type="button" className="btn sm danger" onClick={() => setShapes(zk, mine.filter((_, j) => j !== i))}>Remove</button></div>) : <p className="muted small">{plain ? 'No drawn area.' : 'No drawn area yet. This zone covers only its states, districts and PIN codes.'}</p>}
    {reach ? <p className="small muted">Saved areas of this zone hold {reach.pins.toLocaleString('en-IN')} PIN codes with a known location{reach.located ? '' : ' (no PIN code locations have been imported yet, so a drawn area cannot place anyone)'}.</p> : null}
  </Card>;
}
