import { Icon } from './Icon';
import { useSiteLook, type SiteLook } from '../lib/siteLook';

/** Where to get the app. A store is linked only once staff saved its address (admin Websites → App store links); until then the
 *  site says so plainly and never links to a page that does not exist. */
/** LoopVib's own Google Play page (owner 21 Dec): shown until staff save another address. */
export const LOOPVIB_PLAY = 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile';
export function storeState(look: SiteLook | null): { play: string; appStore: string; any: boolean } {
  const play = look?.stores?.play || LOOPVIB_PLAY, appStore = look?.stores?.appStore ?? '';
  return { play, appStore, any: !!(play || appStore) };
}

export function StoreBadges({ night }: { night?: boolean }) {
  const s = storeState(useSiteLook());
  const badge = (href: string, small: string, big: string) => href
    ? <a key={big} className="store-btn" href={href} rel="noopener" target="_blank"><span className="store-btn__small">{small}</span> <span className="store-btn__big">{big}</span></a>
    : <span key={big} className="store-btn store-btn--soon" aria-disabled="true"><span className="store-btn__small">Not yet on</span> <span className="store-btn__big">{big}</span></span>;
  return (
    <div className={`stores ${night ? 'stores--night' : ''}`}>
      <div className="stores__row">{badge(s.play, 'Get it on', 'Google Play')}{badge(s.appStore, 'Download on the', 'App Store')}</div>
      <p className="stores__note"><Icon name="info" size={15} /> {s.any ? 'LoopVib is free to download. One account opens Glow and Hush.' : 'The store pages are not open yet. You can create your account on the web now.'}</p>
    </div>
  );
}
