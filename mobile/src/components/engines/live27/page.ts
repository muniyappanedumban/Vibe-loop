import type React from 'react';
/** One line of the engines list and its page. */
export type EnginePage = { key: string; title: string; sub: string; icon: any; page: React.ComponentType<any>; /** it scrolls or drags by itself */ own?: boolean; /** the other switches it stands on */ needs?: string[] };
