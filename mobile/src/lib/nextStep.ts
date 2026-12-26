// An empty page says what to do next (owner's text, 26 Dec: "clear next actions when no data exists"). One spread on a page:
// <LoadState empty={…} {...nextStep({ route: 'NewPost', title: $t(…) })} />. Nothing comes back while that page is switched off: a button to a closed page helps nobody.
import { useConfig } from './config';
import { goTo } from './guard';
import { sectionOn } from './sectionSwitches';

export type Step = { route: string; params?: object; title: string };
export const nextStep = ({ route, params, title }: Step): { action?: string; onAction?: () => void } =>
  (sectionOn(route, useConfig.getState().cfg.features as any) ? { action: title, onAction: () => goTo(route, params) } : {});
