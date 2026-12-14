// The GL bake for the beauty looks (decision 11): the photo is drawn once through the look's shader on this phone (lib/glBake)
// and saved as a new JPEG, which replaces the item in the tray (the original file is not changed).
import { BeautyLook, FRAG } from './beautyCore';
import { bakeFrag } from './glBake';

export const bakeBeauty = (uri: string, width: number, height: number, look: BeautyLook): Promise<{ uri: string; w: number; h: number }> => bakeFrag(uri, width, height, FRAG[look]);
