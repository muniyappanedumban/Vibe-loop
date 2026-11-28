/* Owner 28 Nov: "best captions and descriptions", "editing tools … size-based crop for photo, video and image text".
   Caption ideas are simple templates filled with what the advertiser already typed — no AI service, no cost, nothing
   invented about the business. Photos are centre-cropped in the browser to the chosen ad size before upload. Videos are uploaded as they are
   (trim/crop for video is done in the app's editor). */
import { useState } from 'react';

export const SIZES = [['1:1', 1, 'Square · feed'], ['4:5', 0.8, 'Portrait · feed'], ['9:16', 0.5625, 'Full screen · Flicks / Blinks'], ['1.91:1', 1.91, 'Landscape · link']] as const;
export type SizeKey = typeof SIZES[number][0];

/** Centre-crop an image File to the ratio (w/h) and return a new JPEG File (max 2160 px on the long side). */
export async function cropImage(file: File, ratio: number): Promise<File> {
  const bmp = await createImageBitmap(file);
  let w = bmp.width, h = Math.round(bmp.width / ratio); if (h > bmp.height) { h = bmp.height; w = Math.round(bmp.height * ratio); }
  const sx = Math.round((bmp.width - w) / 2), sy = Math.round((bmp.height - h) / 2);
  const scale = Math.min(1, 2160 / Math.max(w, h)); const cv = document.createElement('canvas'); cv.width = Math.round(w * scale); cv.height = Math.round(h * scale);
  cv.getContext('2d')!.drawImage(bmp, sx, sy, w, h, 0, 0, cv.width, cv.height);
  const blob: Blob = await new Promise((ok, no) => cv.toBlob(b => b ? ok(b) : no(new Error('Could not crop')), 'image/jpeg', 0.9));
  return new File([blob], file.name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' });
}

export function SizePicker({ value, set }: { value: SizeKey; set: (v: SizeKey) => void }) {
  return (
    <fieldset className="field"><legend className="field__label">Ad size <span className="muted small">(photos are cropped to it before upload; videos upload as they are)</span></legend>
      <div className="sizes">{SIZES.map(([k, r, label]) => <button key={k} type="button" className={'size' + (value === k ? ' size--on' : '')} aria-pressed={value === k} onClick={() => set(k)}>
        <span className="size__box" style={{ aspectRatio: String(r) }} /><b>{k}</b><small>{label}</small></button>)}</div>
    </fieldset>
  );
}

const CLAIMS = /\b(guaranteed?|100%|miracle|cure|get rich|no risk|risk[- ]free|lowest price ever)\b/i;
export function CaptionHelper({ business, title, body, cta, setTitle, setBody }: { business: string; title: string; body: string; cta: string; setTitle: (s: string) => void; setBody: (s: string) => void }) {
  const [open, setOpen] = useState(false); const [offer, setOffer] = useState(''); const [where, setWhere] = useState('');
  const o = offer.trim() || 'something new'; const w = where.trim();
  const ideas: [string, string][] = [
    [`${o}${w ? ` in ${w}` : ''}`, `${business} — ${o}. ${cta === 'Message us' ? 'Message us to know more.' : 'Tap to see details.'}`],
    [`New at ${business}`, `${o}${w ? `, now in ${w}` : ''}. Come say hi!`],
    [`${w ? `${w}: ` : ''}${o}`, `Made with care by ${business}. Limited slots — check it out today.`],
    [`Why people pick ${business}`, `${o}. Honest prices${w ? `, near ${w}` : ''}.`],
    [`${o} — this week`, `${business} has ${o.toLowerCase()} this week. ${cta}.`],
  ];
  const warn = CLAIMS.test(title + ' ' + body);
  return (
    <div className="caphelp">
      <div className="row small"><span className={title.length > 60 ? 'warn' : 'muted'}>Headline {title.length}/80 (best under 60)</span><span className={body.length > 220 ? 'warn' : 'muted'}>Text {body.length}/500 (best under 220)</span>
        <button type="button" className="btn btn--link" onClick={() => setOpen(!open)}>{open ? 'Hide caption ideas' : '✨ Caption ideas'}</button></div>
      {warn && <p className="small warn" role="status">Words like “guaranteed”, “100%” or “cure” are usually sent back by review. Describe what you actually offer.</p>}
      {open && <div className="card card--flat rise">
        <div className="grid2"><label className="field"><span className="field__label">What's the offer?</span><input value={offer} onChange={e => setOffer(e.target.value)} placeholder="₹99 thali till 3 pm" maxLength={60} /></label>
          <label className="field"><span className="field__label">Where? (optional)</span><input value={where} onChange={e => setWhere(e.target.value)} placeholder="Gandhipuram" maxLength={40} /></label></div>
        <ul className="ideas">{ideas.map(([t, b]) => <li key={t}><div><b>{t.slice(0, 80)}</b><p className="small muted">{b.slice(0, 500)}</p></div><button type="button" className="btn btn--sm" onClick={() => { setTitle(t.slice(0, 80)); setBody(b.slice(0, 500)); }}>Use</button></li>)}</ul>
      </div>}
    </div>
  );
}
