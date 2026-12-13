import { Icon } from './Icon';
import { useSiteLook, type SiteLook } from '../lib/siteLook';

/** Where to get the app. A store is linked only once staff saved its address (admin Websites → App store links); until then the
 *  site says so plainly and never links to a page that does not exist. */
export function storeState(look: SiteLook | null): { play: string; appStore: string; any: boolean } {
  const play = look?.stores?.play ?? '', appStore = look?.stores?.appStore ?? '';
  return { play, appStore, any: !!(play || appStore) };
}

export function StoreBadges({ night }: { night?: boolean }) {
  const s = storeState(useSiteLook());
  const badge = (href: string, small: string, big: string) => href
    ? <a key={big} className="store-btn" href={href} rel="noopener" target="_blank"><span className="store-btn__small">{small}</span> <span className="store-btn__big">{big}</span></a>
    : <span key={big} className="store-btn store-btn--soon" aria-disabled="true"><span className="store-btn__small">Coming soon to</span> <span className="store-btn__big">{big}</span></span>;
  return (
    <div className={`stores ${night ? 'stores--night' : ''}`}>
      <div className="stores__row">{badge(s.play, 'Get it on', 'Google Play')}{badge(s.appStore, 'Download on the', 'App Store')}</div>
      <p className="stores__note"><Icon name="info" size={15} /> {s.any ? 'VibeLoop is free to download. One account opens Glow and Hush.' : 'The store pages are not open yet. Create your account on the web and you will be ready the day the apps arrive.'}</p>
    </div>
  );
}
