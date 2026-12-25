/* R114 port (from e8454ee5f; owner 28 Nov: "size-based crop for photo, video and image text", "best captions and descriptions").
   The size chooser draws the chosen ad shape over the picked photo, so the advertiser sees what fits. POST /business/campaigns/{id}/creatives has no
   size field: nothing extra is sent. "Cut the photo to this shape" makes a new photo in the browser and uploads that one (owner's ads text §26, 26 Dec).
   Caption help is only the checks the server itself runs (routes_ad_creatives.py check(): more than maxCapsRatio 0.6 capital letters
   in 12+ letters is flagged "shouting"; CreativeIn limits 80 / 500). The blocked/review term lists are admin-only on the server
   (/admin/ads/brand-safety), so they are not copied here. No AI, no suggested wording. Pure parts in creativeModel.ts, tested in test/creativeTools.test.ts. */
import { useRef, useState } from 'react';
import { SIZES, cutTo, ratioOf, frameBox, shouting, type SizeKey } from './creativeModel.ts';
export type { SizeKey };
/** The picked photo as a data: URL for the guide (the page's CSP allows data: images, not blob:). Never uploaded. */
export const readAsDataUrl = (f: File) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => no(r.error); r.readAsDataURL(f); });

export function SizeGuide({ value, set, src, cut, busy }: { value: SizeKey; set: (v: SizeKey) => void; src?: string; /** gets the photo cut to the chosen shape */ cut?: (f: File) => void; busy?: boolean }) {
  const [w, setW] = useState(0), [h, setH] = useState(0), pic = useRef<HTMLImageElement>(null); const b = w && h ? frameBox(w, h, ratioOf(value)) : null;
  const own = !!src?.startsWith('data:') && !src.startsWith('data:image/gif'), fits = !!b && b.width > 99 && b.height > 99;      // a photo picked just now: a browser never cuts one from another address, and a moving one would stand still
  const go = () => { const c = document.createElement('canvas'), g = c.getContext('2d'); if (!b || !pic.current || !g || !cut) return; const p = cutTo(w, h, b); c.width = p.width; c.height = p.height;
    g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(pic.current, p.x, p.y, p.w, p.h, 0, 0, c.width, c.height); c.toBlob(x => { if (x) cut(new File([x], `photo-${value.replace(/[:.]/g, '-')}.jpg`, { type: 'image/jpeg' })); }, 'image/jpeg', 0.92); };
  return (
    <fieldset className="field sizes-field"><legend className="field__label">Framing guide <span className="muted small">(shows how your photo sits in each ad shape)</span></legend>
      <div className="sizes" role="radiogroup" aria-label="Ad shape">{SIZES.map(([k, r, label]) => <button key={k} type="button" role="radio" aria-checked={value === k} className={'size' + (value === k ? ' size--on' : '')} onClick={() => set(k)}>
        <span className="size__box" style={{ aspectRatio: String(r) }} aria-hidden="true" /><b>{k}</b><small>{label}</small></button>)}</div>
      {src ? <><div className="frame"><img ref={pic} src={src} alt="" onLoad={e => { setW(e.currentTarget.naturalWidth); setH(e.currentTarget.naturalHeight); }} />
        {b && <span className="frame__box" aria-hidden="true" style={{ left: `${b.left}%`, top: `${b.top}%`, width: `${b.width}%`, height: `${b.height}%` }} />}
        <span className="sr">Parts outside the {value} frame may be cut off where the ad is shown in that shape.</span></div>
        {cut && own && b ? fits ? <p className="muted small">Your photo has this shape.</p> : <p><button type="button" className="btn" disabled={busy} onClick={go}>{busy ? 'Cutting…' : 'Cut the photo to this shape'}</button></p> : null}</>
        : <p className="muted small">Pick a photo to see the {value} frame over it. Videos and image text are framed the same way when shown.</p>}
    </fieldset>
  );
}

export function CaptionChecks({ title, body }: { title: string; body: string }) {
  const loud = shouting([title, body].join(' ').trim());
  return loud ? <p className="small warn-text" role="status">Mostly capital letters: review sends shouting text back. Write it in normal sentence case.</p> : null;
}
