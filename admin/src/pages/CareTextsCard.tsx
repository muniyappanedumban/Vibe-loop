/* Care texts (26 Dec): what RAJI says to somebody in danger, each language beside the English. A named native reader says yes to exactly these words, or it is taken back.
   Until then people see the number, the translation and the English line together. Server: i18n_admin.py (/admin/care-texts), raji_care.told. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { sure } from '../Ask';
import { api } from '../api';
import { named, says, waits, type CareDoc, type CareText } from '../careTexts';

const NAMES: Record<string, string> = { hi: 'Hindi', 'hi-Latn': 'Hindi in English letters', mr: 'Marathi', gu: 'Gujarati', pa: 'Punjabi', bn: 'Bengali', as: 'Assamese', or: 'Odia', ta: 'Tamil', te: 'Telugu', kn: 'Kannada', ml: 'Malayalam', ur: 'Urdu' };

export default function CareTextsCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<CareDoc | null>(null), [lang, setLang] = useState('hi'), [reader, setReader] = useState(''), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<CareDoc>, done = '') => { setBusy(true); setMsg(''); try { setD(await f()); setMsg(done); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } finally { setBusy(false); } };
  useEffect(() => { void run(() => api<CareDoc>('/admin/care-texts')); }, []);
  const put = async (r: CareText, ok: boolean) => {
    if (ok && !await sure(`Did ${reader.trim()}, who speaks ${NAMES[r.lang] ?? r.lang} from childhood, read exactly this text and say it is right?`)) return;
    await run(() => api<CareDoc>('/admin/care-texts', { method: 'PUT', body: { key: r.key, lang: r.lang, ok, mark: r.mark, ...(ok ? { reader: reader.trim(), native: true } : {}) } }), ok ? 'Saved' : 'Taken back');
  };
  return <Card title="Care texts" extra={d ? <Pill tone={d.waiting ? 'amber' : 'mint'}>{d.waiting ? `${d.waiting} wait for a native reader` : 'all read'}</Pill> : null}>
    <p className="muted small">What RAJI says to somebody in danger. Until a native reader has said yes, people see the number first, then these words, then the English line. A changed text asks again.</p>
    {d ? <><div className="row"><select aria-label="Language of the care texts" value={lang} onChange={e => { setLang(e.target.value); setReader(''); }}>{[...new Set(d.rows.map(r => r.lang))].map(l => <option key={l} value={l}>{NAMES[l] ?? l} ({waits(d.rows, l)})</option>)}</select>
      <input className="grow" aria-label="Name of the native reader" placeholder="Full name of the native reader" maxLength={80} value={reader} disabled={busy} onChange={e => setReader(e.target.value)} /></div>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>English</th><th>{NAMES[lang] ?? lang}</th><th>Read</th></tr></thead><tbody>
        {d.rows.filter(r => r.lang === lang).map(r => <tr key={r.key}><td style={{ whiteSpace: 'pre-line' }}><b>{d.names[r.key] ?? r.key}</b><br />{r.english}</td><td lang={lang} dir="auto" style={{ whiteSpace: 'pre-line' }}>{r.text}</td>
          <td><p className="small">{says(r)}</p>{r.reader ? <button type="button" className="btn sm ghost" disabled={busy} onClick={() => void put(r, false)}>Take it back</button>
            : <button type="button" className="btn sm" disabled={busy || !named(reader)} onClick={() => void put(r, true)}>The reader says yes</button>}</td></tr>)}</tbody></table></div></> : null}
    {msg ? <p role="status">{msg}</p> : null}</Card>;
}
