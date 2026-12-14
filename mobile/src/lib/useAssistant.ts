// The assistant's label for this viewer, from the app config (pure part and its tests: lib/assistantLabel).
import { useConfig } from './config';
import { assistantOf, type Assistant } from './assistantLabel';
export const useAssistant = (): Assistant => assistantOf(useConfig(c => (c.cfg as any).assistant));
