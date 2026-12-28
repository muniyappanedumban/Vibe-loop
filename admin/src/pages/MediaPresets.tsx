/* ADMIN-5 Media filter presets → GET /app-config media.presets (contract with the app, PR #133).
   GET/PUT /admin/media/presets (config perm; audited; bumps config version). The app renders kind=filter and applies params.light. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';

type Preset = { id: string; kind: string; lens: string; name: string; i18n: Record<string, string>; params: Record<string, number>; zones?: string[]; teen: boolean; sort: number; enabled: boolean };

export function MediaPresets() {
  const { Card, Pill } = KIT;
  const cur = useApi<{ items: Preset[]; max: number }>('/admin/media/presets');
  const [text, setText] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (cur.data) setText(JSON.stringify(cur.data.items, null, 2)); }, [cur.data]);
  const save = async () => {
    let items: unknown; try { items = JSON.parse(text); } catch { setMsg('Not valid JSON'); return; }
    try { await api('/admin/media/presets', { method: 'PUT', body: items }); setMsg('Saved successfully.'); cur.reload(); }
    catch (e) { setMsg((e as Error).message); }
  };
  return (
    <div className="grid">
      <Card title="Filter presets" extra={<span className="small muted">{cur.data ? `${cur.data.items.length}/${cur.data.max}` : ''}</span>}>
        {!cur.data ? <p className="muted">{cur.error ?? 'Loading…'}</p> : !cur.data.items.length ? <p className="muted">No presets yet — the app uses its built-in tints.</p> : (
          <table><thead><tr><th>Preset</th><th>Tint</th><th>Light</th><th>Zones</th><th>Teens</th><th>Status</th></tr></thead>
            <tbody>{cur.data.items.map(p => (
              <tr key={p.id}><td><b>{p.name}</b><div className="small muted"><code>{p.id}</code> · {codeWord(p.kind)}</div></td><td>{p.lens}</td><td>{p.params.light ?? 0}</td>
                <td className="small">{p.zones?.join(', ') || 'all'}</td><td>{p.teen ? 'yes' : 'hidden'}</td><td><Pill tone={p.enabled ? 'green' : 'red'}>{p.enabled ? 'on' : 'off'}</Pill></td></tr>))}</tbody></table>)}
      </Card>
      <Card title="Edit (code form)">
        <p className="muted small">Fields: id, kind (filter|effect), lens, name, i18n {'{lang: name}'}, params {'{light: -0.5..0.5}'}, zones, teen, sort, enabled. Max 60.</p>
        {msg ? <p className="small">{msg}</p> : null}
        <textarea rows={16} style={{ width: '100%', fontFamily: 'monospace' }} aria-label="Presets text" value={text} onChange={e => setText(e.target.value)} />
        <div className="row mt"><button className="btn sm prism" onClick={save}>Save presets</button></div>
      </Card>
    </div>
  );
}
