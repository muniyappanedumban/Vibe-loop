/* Tours and how-to videos (owner 19 Dec; backend/app/app_tours.py, switch appTour OFF). Each module: on/off, 1 to 5 steps in English, Tamil
   and Hindi (Tamil and Hindi fall back to English), and one short video for each language. The app shows "How it works" only once a video is here. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, loadError, uploadFile } from '../api';

type Step = { spot: string; title: string; text: string };
type Mod = { key: string; name: string; on: boolean; steps: Record<string, Step[]>; video: Record<string, string> };
const LANG: Record<string, string> = { en: 'English', ta: 'Tamil', hi: 'Hindi' };

export function Tours() {
  const { Card, Pill } = KIT; const [mods, setMods] = useState<Mod[] | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null); const [lang, setLang] = useState('en'); const [draft, setDraft] = useState<Mod | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setMods((await api<{ modules: Mod[] }>('/admin/tours')).modules); } catch (e) { setMsg(loadError(e as Error)); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (m: Mod) => { setBusy(true); setMsg(null);
    try { setMods((await api<{ modules: Mod[] }>('/admin/tours', { method: 'PUT', body: { module: m.key, value: { on: m.on, steps: m.steps, video: m.video } } })).modules); setMsg(`${m.name}: saved successfully.`); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const steps = draft ? draft.steps[lang] ?? (lang === 'en' ? [] : draft.steps.en.map(s => ({ ...s }))) : [];
  const setSteps = (s: Step[]) => draft && setDraft({ ...draft, steps: { ...draft.steps, [lang]: s } });
  return <div className="grid">
    <Card title="Tours and how-to videos"><p className="muted small">A tour shows once, on a person's first visit to a part of the app: short steps that point at its real buttons, with Skip, Next and Don't show again. People can see them again from Settings. Everything here works only while the switch "Tours and how-to videos" is on in the Switch desk. "How it works" stays hidden in the app until you upload a video for that part.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>
    {!mods && !msg ? <p className="muted" role="status">Loading…</p> : null}
    {mods?.map(m => <Card key={m.key} title={m.name} extra={<div className="row"><Pill tone={m.on ? 'violet' : 'gray'}>{m.on ? 'On' : 'Off'}</Pill>
      <button className="btn sm ghost" disabled={busy} onClick={() => save({ ...m, on: !m.on })}>{m.on ? 'Turn off' : 'Turn on'}</button>
      <button className="btn sm ghost" onClick={() => { setOpen(open === m.key ? null : m.key); setDraft(JSON.parse(JSON.stringify(m))); setLang('en'); }}>{open === m.key ? 'Close' : 'Edit'}</button></div>}>
      <p className="muted small">{m.steps.en?.length ?? 0} steps · videos: {Object.keys(m.video).length ? Object.keys(m.video).map(k => LANG[k]).join(', ') : 'none yet (How it works is hidden)'}</p>
      {open === m.key && draft ? <div className="grid mt" style={{ gap: 8 }}>
        <div className="row">{Object.entries(LANG).map(([k, l]) => <button key={k} className={`btn sm ${lang === k ? '' : 'ghost'}`} onClick={() => setLang(k)}>{l}</button>)}</div>
        {lang !== 'en' && !draft.steps[lang] ? <p className="muted small">No {LANG[lang]} words yet: people see the English ones. Change the copies below and save to add them.</p> : null}
        {steps.map((s, i) => <div key={i} className="row" style={{ flexWrap: 'wrap' }}>
          <input aria-label={`Step ${i + 1} title`} placeholder="Title" maxLength={60} value={s.title} onChange={e => setSteps(steps.map((x, j) => j === i ? { ...x, title: e.target.value } : x))} />
          <input className="grow" aria-label={`Step ${i + 1} words`} placeholder="What it says" maxLength={200} value={s.text} onChange={e => setSteps(steps.map((x, j) => j === i ? { ...x, text: e.target.value } : x))} />
          <span className="muted small">{s.spot || 'card'}</span>
          <button className="btn sm ghost" disabled={steps.length <= 1} onClick={() => setSteps(steps.filter((_, j) => j !== i))}>Remove</button></div>)}
        {steps.length < 5 ? <button className="btn sm ghost" style={{ justifySelf: 'start' }} onClick={() => setSteps([...steps, { spot: '', title: '', text: '' }])}>Add a step</button> : null}
        <label className="small">{LANG[lang]} video {draft.video[lang] ? <a href={draft.video[lang]} target="_blank" rel="noreferrer">(uploaded)</a> : null} <input type="file" accept="video/*" disabled={busy} onChange={e => { const x = e.target.files?.[0]; if (!x) return; setBusy(true);
          uploadFile(x).then(u => { if (u.kind !== 'video') throw new Error('Choose a video file'); setDraft({ ...draft, video: { ...draft.video, [lang]: u.url } }); setMsg('Video uploaded. Save to use it.'); }).catch(er => setMsg((er as Error).message)).finally(() => setBusy(false)); }} /></label>
        {draft.video[lang] ? <button className="btn sm ghost" style={{ justifySelf: 'start' }} onClick={() => { const v = { ...draft.video }; delete v[lang]; setDraft({ ...draft, video: v }); }}>Remove the {LANG[lang]} video</button> : null}
        <div className="row"><button className="btn sm prism" disabled={busy || steps.some(s => !s.title.trim() || !s.text.trim())} onClick={() => save(draft)}>Save</button></div>
      </div> : null}
    </Card>)}
  </div>;
}
