/** The room a page really has. In a wide browser without the rail the app is one column of WEB_COL (App.tsx), while the window is much wider:
 *  a page that takes the window's width for its own draws over the edge. On phones, tablets and beside the rail this is the window itself. */
import { Dimensions, Platform, useWindowDimensions } from 'react-native';
import { useConfig } from './config';
import { isDesk, pageRoom } from './webDesk';

const deskOn = (s: any) => s.cfg.features?.webDesk === true;
export function usePageWindow() {
  const on = useConfig(deskOn), w = useWindowDimensions(); const width = pageRoom(Platform.OS, w.width, isDesk(Platform.OS, w.width, on));
  return width === w.width ? w : { ...w, width };
}
/** The same, outside a drawing function. */
export function pageWidth() { const { width } = Dimensions.get('window'); return pageRoom(Platform.OS, width, isDesk(Platform.OS, width, deskOn(useConfig.getState()))); }
