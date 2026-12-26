// S20.7: a door that still names the older page opens the page that stays, while that one is on. The older page keeps its address.
import { sectionOn } from './sectionSwitches';
const STAYS: Record<string, string> = { Growth: 'CreatorInsights' };      // the year page is a row in Creator insights
/** Posts I opened: Recall and Saved > Watched read the same list on the server. Watched while it is on, else Recall. */
export const watchedOn = (features: any): boolean => features?.watchHistory === true && features?.library !== false;
export const recallDoor = (features: any): [string, { tab: string }?] => (watchedOn(features) && sectionOn('Saved', features) ? ['Saved', { tab: 'watched' }] : ['Recall']);
export const doorOf = (route: string, cfg: { features?: any; screens?: any } | undefined): string => {
  const to = STAYS[route]; return to && cfg?.screens?.[to] !== false && sectionOn(to, cfg?.features) ? to : route;
};
