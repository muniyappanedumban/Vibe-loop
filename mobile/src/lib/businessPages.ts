// R153 business profile: the switch. Read strictly: off until the server says on.
import { useConfig } from './config';
export const usePages = () => useConfig(x => (x.cfg.features as any).businessPage === true);
