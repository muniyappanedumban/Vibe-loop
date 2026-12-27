/* Onboarding illustrations (EM-04-028): pick an image and alt text for each Get started step.
   GET/PUT /admin/onboarding/art. Alt text is required. Needs content.read (view) / content.write (change). */
import { useState } from 'react';
import { KIT } from '../App';
import { keyInWords } from '../plainWords';
import { api, useApi, uploadFile, API_URL } from '../api';

type Art = Record<string, { url: string; alt: string }>;

export function OnboardingArtPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ steps: string[]; art: Art }>('/admin/onboarding/art');
  const [draft, setDraft] = useState<Record<string, { url: string; alt: string; file?: File | null }>>({});
  const [busy, setBusy] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const src = (u: string) => (u.startsWith('/') ? API_URL + u : u);

  const save = async (step: string) => {
    const d = draft[step] ?? { ...(r.data?.art[step] ?? { url: '', alt: '' }) };
    if (d.alt.trim().length < 3) return setMsg(`${keyInWords(step)}: describe the image (alt text, 3–200 characters)`);
    setBusy(step); setMsg(null);
    try {
      let url = d.url.trim();
      if (d.file) url = (await uploadFile(d.file)).url;
      await api('/admin/onboarding/art', { method: 'PUT', body: { [step]: { url, alt: d.alt.trim() } } });
      setDraft(x => { const n = { ...x }; delete n[step]; return n; }); setMsg('Saved successfully.'); r.reload();
    } catch (e: any) { setMsg(e?.message ?? 'Could not save'); } finally { setBusy(''); }
  };
  const clear = async (step: string) => {
    setBusy(step);
    try { await api('/admin/onboarding/art', { method: 'PUT', body: { [step]: null } }); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Could not remove'); } finally { setBusy(''); }
  };

  return <Card title="Onboarding illustrations" extra={<span className="muted small">Shown above each Get started step. Use images you have rights to.</span>}>
    {msg && <p className="note">{msg}</p>}
    <Gate rs={[r]}>{() => <table><thead><tr><th>Step</th><th>Image</th><th>Alt text</th><th /></tr></thead><tbody>
      {r.data!.steps.map(step => {
        const cur = r.data!.art[step]; const d = draft[step] ?? { url: cur?.url ?? '', alt: cur?.alt ?? '' };
        const set = (p: Partial<typeof d>) => setDraft(x => ({ ...x, [step]: { ...d, ...p } }));
        return <tr key={step}>
          <td><b>{keyInWords(step)}</b></td>
          <td>{cur && <img src={src(cur.url)} alt={cur.alt} style={{ height: 48, borderRadius: 6, display: 'block', marginBottom: 4 }} />}
            <input type="file" accept="image/*" aria-label={`Image for ${keyInWords(step)}`} onChange={e => set({ file: e.target.files?.[0] ?? null })} />
            <input aria-label="or https:// URL" placeholder="or https:// URL" value={d.url} maxLength={300} onChange={e => set({ url: e.target.value })} /></td>
          <td><input placeholder="Describe the image" value={d.alt} maxLength={200} onChange={e => set({ alt: e.target.value })} aria-label={`Description of the image for ${keyInWords(step)}`} /></td>
          <td style={{ whiteSpace: 'nowrap' }}>
            <button className="btn sm ink" disabled={busy === step} onClick={() => save(step)}>{busy === step ? 'Saving…' : 'Save'}</button>{' '}
            {cur && <button className="btn sm ghost" disabled={busy === step} onClick={() => clear(step)}>Remove</button>}
          </td></tr>;
      })}</tbody></table>}</Gate>
  </Card>;
}
