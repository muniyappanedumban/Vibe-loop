/* R114 port (from e8454ee5f; owner 28 Nov: "size-based crop for photo, video and image text", "best captions and descriptions").
   Adapted to today's server: POST /business/campaigns/{id}/creatives (CreativeIn) has no size/aspect field, so the size chooser is a
   FRAMING GUIDE only: it draws the chosen ad shape over the picked photo so the advertiser can see what fits. Nothing extra is sent
   and the file is uploaded as picked (e8454ee5f cropped photos in the browser; left out: the server would not know the size).
   Caption help is only the checks the server itself runs (routes_ad_creatives.py check(): more than maxCapsRatio 0.6 capital letters
   in 12+ letters is flagged "shouting"; CreativeIn limits 80 / 500). The blocked/review term lists are admin-only on the server
   (/admin/ads/brand-safety), so they are not copied here. No AI, no suggested wording. Pure parts in creativeModel.ts, tested in test/creativeTools.test.ts. */
import { useState } from 'react';
import { SIZES, ratioOf, frameBox, shouting, type SizeKey } from './creativeModel.ts';
export type { SizeKey };
/** The picked photo as a data: URL for the guide (the page's CSP allows data: images, not blob:). Never uploaded. */
export const readAsDataUrl = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => no(r.error); r.readAsDataURL(f); });

export function SizeGuide({ value, set, src }: { value: SizeKey; set: (v: SizeKey) => void; src?: string }) {
  const [w, setW] = useState(0), [h, setH] = useState(0); const b = w && h ? frameBox(w, h, ratioOf(value)) : null;
  return (
    <fieldset className="field sizes-field"><legend className="field__label">Framing guide <span className="muted small">(shows how your photo sits in each ad shape; your file is uploaded as it is)</span></legend>
      <div className="sizes" role="radiogroup" aria-label="Ad shape">{SIZES.map(([k, r, label]) => <button key={k} type="button" role="radio" aria-checked={value === k} className={'size' + (value === k ? ' size--on' : '')} onClick={() => set(k)}>
        <span className="size__box" style={{ aspectRatio: String(r) }} aria-hidden="true" /><b>{k}</b><small>{label}</small></button>)}</div>
      {src ? <div className="frame"><img src={src} alt="" onLoad={e => { setW(e.currentTarget.naturalWidth); setH(e.currentTarget.naturalHeight); }} />
        {b && <span className="frame__box" aria-hidden="true" style={{ left: `${b.left}%`, top: `${b.top}%`, width: `${b.width}%`, height: `${b.height}%` }} />}
        <span className="sr">Parts outside the {value} frame may be cut off where the ad is shown in that shape.</span></div>
        : <p className="muted small">Pick a photo to see the {value} frame over it. Videos and image text are framed the same way when shown.</p>}
    </fieldset>
  );
}

export function CaptionChecks({ title, body }: { title: string; body: string }) {
  const loud = shouting([title, body].join(' ').trim());
  return loud ? <p className="small warn-text" role="status">Mostly capital letters: review sends shouting text back. Write it in normal sentence case.</p> : null;
}
