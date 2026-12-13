// Bottom-tab names. With features.navV2 the server swaps the tab sets and sends navAlias (old name -> the tab that replaced it).
// Every jump to a tab by name goes through here, or the button does nothing while V2 tabs are on.
import { useConfig } from './config';
import { aliasOf, canonicalTab, isTab } from './tabNames';
import { GLOW_TABS } from '../navigation/glowTabs';
const GLOW_ROUTES = new Set(GLOW_TABS.filter(t => t.space === 'social').map(t => t.route));
export { canonicalTab, isTab };
// appLayoutV2 owns the Glow tab set (Home/Motion/Create/Profile), so navV2's renames (Home→Today, Motion→Explore, Profile→Me) don't apply to it.
export const tabAlias = (k: string): string => { const cfg = useConfig.getState().cfg as any; return cfg?.features?.appLayoutV2 === true && GLOW_ROUTES.has(k) ? k : aliasOf(cfg.navAlias, k); };
