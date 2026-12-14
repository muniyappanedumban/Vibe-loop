import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Icon } from './Icon';
import { pathHidden, sectionOff, useSiteLook } from '../lib/siteLook';
import { LOOKS, SIDES, shotSrc, shotsFor, type LookKey, type SideKey } from '../content/appShots';

/** One phone with a real capture in the chosen look. The picture never goes through the Skyline swap: these are Skyline already. */
export function AppPhone({ file, look, alt, eager, className = '' }: { file: string; look: LookKey; alt: string; eager?: boolean; className?: string }) {
  const src = shotSrc(file, look);
  return (
    <div className={`phone phone--${look} ${className}`}>
      <picture>
        <source type="image/webp" srcSet={src.replace(/\.jpg$/, '.webp')} />
        <img src={src} alt={alt} width={390} height={844} loading={eager ? 'eager' : 'lazy'} decoding="async" />
      </picture>
    </div>
  );
}

/** Real screens of the app, by side (Glow, Hush, Ads Manager) and by look (Light, Dark, Glass). */
export function ThemedTour() {
  const [look, setLook] = useState<LookKey>('light'); const [side, setSide] = useState<SideKey>('all');
  const site = useSiteLook(); const on = (k: SideKey) => shotsFor(k).filter(s => !pathHidden(site, s.to) && !sectionOff(site, s.side === 'ads' ? 'adsApp' : s.side)); const items = on(side); const lookName = LOOKS.find(l => l[0] === look)![1];
  return (
    <div className="container ttour">
      <div className="ttour__bar">
        <div className="seg" role="group" aria-label="Part of the app">
          {SIDES.filter(([k]) => on(k).length).map(([k, name]) => <button key={k} type="button" className="seg__btn" aria-pressed={side === k} onClick={() => setSide(k)}>{name}<span className="seg__n">{on(k).length}</span></button>)}
        </div>
        <div className="seg seg--look" role="group" aria-label="Look of the app">
          {LOOKS.map(([k, name]) => <button key={k} type="button" className="seg__btn" aria-pressed={look === k} onClick={() => setLook(k)}><span className={`seg__dot seg__dot--${k}`} aria-hidden="true" />{name}</button>)}
        </div>
      </div>
      <ul className={`ttour__grid ttour__grid--${look}`}>
        {items.map(it => (
          <li key={it.file} className="ttour__item">
            <Link to={it.to} className="ttour__link">
              <span className="shot-stage">
                <span className="shot-glow" aria-hidden="true" />
                <AppPhone file={it.file} look={look} alt={`${it.title} in LoopVib, ${lookName} look: ${it.caption}`} />
                <span className="shot-tag" aria-hidden="true"><Icon name={it.icon} size={14} />{it.tag}</span>
              </span>
              <span className="tour__title">{it.title}</span>
              <span className="tour__cap">{it.caption}</span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="ttour__note" role="status">{items.length} screens · {lookName} look. Every picture is a real capture from the app.</p>
    </div>
  );
}
