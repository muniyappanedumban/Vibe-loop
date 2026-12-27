import type React from 'react';
/** One line of the engines list and its page. */
export type EnginePage = { key: string; title: string; sub: string; icon: any; page: React.ComponentType<any>; /** it scrolls or drags by itself */ own?: boolean; /** a person may take it out of their own list (lib/mineHide) when the admin allows */ mine?: string; /** the other switches it stands on */ needs?: string[] };
