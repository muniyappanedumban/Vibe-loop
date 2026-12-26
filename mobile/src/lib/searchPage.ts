// S20.7: one search. Every search button opens the page that searches everything while it is on; before that, the older page.
import { useConfig } from './config';
export const searchRoute = (features: unknown): 'SearchAll' | 'Search' => ((features as any)?.unifiedSearch === true ? 'SearchAll' : 'Search');
export const useSearchRoute = () => useConfig(s => searchRoute(s.cfg.features));
