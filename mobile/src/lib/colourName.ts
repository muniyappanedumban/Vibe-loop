import { t as $t } from './config';
import { colourKey, type ColourKey } from './colourKey';

const NAME: Record<ColourKey, () => string> = {
  white: () => $t("app.lib.colourName.white", "White"), black: () => $t("app.lib.colourName.black", "Black"), grey: () => $t("app.lib.colourName.grey", "Grey"), red: () => $t("app.lib.colourName.red", "Red"),
  orange: () => $t("app.lib.colourName.orange", "Orange"), yellow: () => $t("app.lib.colourName.yellow", "Yellow"), green: () => $t("app.lib.colourName.green", "Green"), teal: () => $t("app.lib.colourName.teal", "Teal"),
  blue: () => $t("app.lib.colourName.blue", "Blue"), purple: () => $t("app.lib.colourName.purple", "Purple"), pink: () => $t("app.lib.colourName.pink", "Pink"),
};
export const colourName = (hex: string): string => NAME[colourKey(hex)]();
