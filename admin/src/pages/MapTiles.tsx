/* The map background (roads, borders) for the Admin Panel's maps. Owner 13 Dec: yes, admin-controlled. Nothing is built in:
   the admin types the map provider's tile address and its credit line, and can switch the background off again. Stored in
   settings / mapTiles (config permission). Only the map pictures are fetched from the provider; no account or person data is sent. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SwitchHere } from '../TurnOn';
import { mapNameOf, tilesFor, tilesOn, tileUrl, tileUrlError, type TileCfg, type View } from '../mapShapes';

export const useMapTiles = () => useApi<Record<string, TileCfg>>('/admin/kv/settings').data?.mapTiles ?? null;

/** The background pictures for one view; draws nothing while the background is off or not set. */
export function TileLayer({ cfg, v }: { cfg: TileCfg | null; v: View }) {
  if (!tilesOn(cfg)) return null;
  return <g aria-hidden="true">{tilesFor(v).map(t => <image key={`${t.z}/${t.x}/${t.y}`} href={tileUrl(cfg!.url!, t)} x={t.left} y={t.top} width={t.size + 0.5} height={t.size + 0.5} preserveAspectRatio="none" />)}</g>;
}
/** The map's name with its data credit beside it. On a full-size page the licence wants the credit in plain sight, so it is not folded away here (only the phone map folds it behind a small i). */
export const TileCredit = ({ cfg }: { cfg: TileCfg | null }) => <div className="small muted" style={{ display: 'flex', gap: 6, alignItems: 'baseline' }}><b>{mapNameOf(cfg)}</b>
  {tilesOn(cfg) && cfg!.credit ? <span>{cfg!.credit}</span> : null}</div>;

export function MapTilesCard() {
  const { Card, Toggle } = KIT;
  const r = useApi<Record<string, TileCfg>>('/admin/kv/settings'); const saved = r.data?.mapTiles ?? {};
  const [url, setUrl] = useState(''); const [credit, setCredit] = useState(''); const [name, setName] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { setUrl(saved.url ?? ''); setCredit(saved.credit ?? ''); setName(saved.name ?? ''); }, [saved.url, saved.credit, saved.name]);
  const put = async (v: TileCfg, done: string) => { setBusy(true); setMsg(null); try { await api('/admin/kv/settings/mapTiles', { method: 'PUT', body: v }); r.reload(); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const why = tileUrlError(url); const dirty = url.trim() !== (saved.url ?? '') || credit.trim() !== (saved.credit ?? '');
  return <Card title="Map background">
    <p style={{ margin: '4px 0 6px' }}><SwitchHere k={'mapClusters'} /> <small style={{ opacity: 0.7 }}>VibeMap pins in groups: many pins close together become one round pin with the count; a tap looks closer.</small></p>
    <p style={{ margin: '4px 0 6px' }}><SwitchHere k={'mapSavedFilters'} /> <small style={{ opacity: 0.7 }}>VibeMap saved filters: a filter choice kept on the phone under its own words, one tap to use again.</small></p>
    <p style={{ margin: '4px 0 10px' }}><SwitchHere k={'mapGround'} /> <small style={{ opacity: 0.7 }}>VibeMap ground in the app: with no background set, the phone draws its own ground (land and a grid that follows the zoom) under the places instead of an empty box. Per person through the switch.</small></p>
    <p className="muted small">Shows roads and borders behind the Admin Panel's maps. Use the tile address your map provider gives you, and the credit line their terms ask for. While this is off, the maps show a plain grid with city names.</p>
    <div className="frow"><div className="grow"><b>Show the map background</b><small>Needs a saved address first.</small></div>
      <Toggle label="Show the map background" on={saved.on === true} disabled={busy || !r.data || (saved.on !== true && tileUrlError(saved.url ?? '') !== null)} onClick={() => put({ ...saved, on: saved.on !== true }, saved.on === true ? 'Map background off' : 'Map background on')} /></div>
    <div className="festform mt">
      <label htmlFor="mt-url">Tile address</label><input id="mt-url" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://…/{z}/{x}/{y}.png" maxLength={300} />
      <label htmlFor="mt-name">Map name</label><input id="mt-name" value={name} onChange={e => setName(e.target.value)} placeholder="VibeMap" maxLength={24} />
      <label htmlFor="mt-credit">Credit line</label><input id="mt-credit" value={credit} onChange={e => setCredit(e.target.value)} placeholder="© the map provider's name" maxLength={120} />
    </div>
    <p className="muted small">The map name shows on every map in the app, here and on the Ads website. The credit line shows beside it here and on the Ads website, and behind a small "i" on the phone map. It can't be hidden: the map data's licence asks for it.</p>
    <div className="row"><button type="button" className="btn sm" disabled={busy || !r.data || name.trim() === (saved.name ?? '')} onClick={() => put({ ...saved, name: name.trim() }, 'Saved successfully.')}>Save name</button></div>
    <div className="row mt"><button type="button" className="btn sm prism" disabled={busy || !dirty || !!why} onClick={() => put({ ...saved, url: url.trim(), credit: credit.trim() }, 'Saved successfully.')}>Save address</button>
      {url.trim() && why ? <span className="small" role="alert">{why}</span> : null}{msg ? <span className="small" role="status">{msg}</span> : null}</div>
  </Card>;
}
