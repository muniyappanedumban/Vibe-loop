import { PixelRatio } from 'react-native';
import { useSession } from './api';
import { useConfig } from './config';
import { pictureSize } from './lowSignal';
import { sizedUrl } from './sized';
/** The link to show a picture `side` points wide (its shorter side). */
export const picture = (uri: string, side: number) => { const cfg = useConfig.getState().cfg; if (cfg.features.mediaSizes !== true) return uri; const [w, ratio] = pictureSize(uri, side, PixelRatio.get(), cfg); return sizedUrl(uri, useSession.getState().apiUrl, w, ratio); };      // smaller while the signal is weak (lib/lowSignal, OFF)
