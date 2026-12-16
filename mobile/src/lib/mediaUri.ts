import { showUrl } from './showUrl';
/** For SHOWING a file (lib/showUrl): never for what is saved or sent. */
export const mediaUri = (u?: string | null) => showUrl(u);
