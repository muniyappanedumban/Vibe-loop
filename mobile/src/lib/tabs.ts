// Bottom-tab names. With features.navV2 the server swaps the tab sets and sends navAlias (old name -> the tab that replaced it).
// Every jump to a tab by name goes through here, or the button does nothing while V2 tabs are on.
import { useConfig } from './config';
import { aliasOf, canonicalTab, isTab } from './tabNames';
export { canonicalTab, isTab };
export const tabAlias = (k: string): string => aliasOf((useConfig.getState().cfg as any).navAlias, k);
