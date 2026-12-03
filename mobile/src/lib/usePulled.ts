import { useContext, useEffect, useRef } from 'react';
import { NavigationRouteContext } from '@react-navigation/native';
import { addLoader } from './pulled';
export const useScreenKey = (): string | undefined => useContext(NavigationRouteContext)?.key;
/** Pulling the screen down runs `load` again. Not for a form's loader: that would overwrite what the person is typing. */
export function usePulled(load: () => unknown) {
  const key = useScreenKey(); const now = useRef(load); now.current = load;
  useEffect(() => (key ? addLoader(key, now) : undefined), [key]);
}
