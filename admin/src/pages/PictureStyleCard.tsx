// One standing picture style (photorealStyle, OFF; owner 29 Dec 2026): the words every model-drawn picture gets after the person's own, so the look is the
// same everywhere (RAJI pictures, series cards, 3D people, posters). Editable; an empty box puts the owner's default back. GET/PUT /admin/picture-style.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Cfg = { on: boolean; text: string; default: string; isDefault: boolean; note: string };

export default function PictureStyleCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Cfg | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [draft, setDraft] = useState<string | null>(null);
  const load = useCallback(async () => { const v = await api<Cfg>('/admin/picture-style'); setD(v); setDraft(null); }, []);
  useEffect(() => { load().catch(e => setMsg((e as Error).message)); }, [load]);
  const run = async (f: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await f()); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = (text: string) => run(async () => { await api('/admin/picture-style', { method: 'PUT', body: { text } }); return 'Saved successfully.'; });
  const toggle = (on: boolean) => run(async () => { const base = (await api<{ layers: Record<string, Record<string, unknown>> }>('/admin/config/layers')).layers.base ?? {};      // the base layer is read with the other layers (GET /admin/config/layers), written on its own
    await api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...(base.features as Record<string, unknown> ?? {}), photorealStyle: on } } }); return on ? 'Turned on' : 'Turned off'; });
  return <Card title="One picture style for every drawing" extra={d ? <Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'On' : 'Off'}</Pill> : null}>
    {d ? <><p className="muted">{d.note}</p>
      <textarea aria-label="Style words" rows={5} style={{ width: '100%' }} disabled={busy} value={draft ?? d.text} onChange={e => setDraft(e.target.value)} maxLength={1200} />
      <div className="row" style={{ gap: 8, marginTop: 8 }}>
        <button type="button" disabled={busy || draft === null || draft.trim() === d.text} onClick={() => save(draft ?? '')}>Save</button>
        <button type="button" disabled={busy || d.isDefault} onClick={() => save('')}>Back to the default words</button>
        <button type="button" disabled={busy} onClick={() => toggle(!d.on)}>{d.on ? 'Turn off' : 'Turn on'}</button>
      </div>
      {!d.isDefault ? <p className="muted" style={{ marginTop: 8 }}>Default: {d.default}</p> : null}
    </> : <p className="muted">Loading…</p>}
    {msg ? <p role="status">{msg}</p> : null}
  </Card>;
}
