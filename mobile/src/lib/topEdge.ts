// A button or a line of words at the top of a full-screen page: where it always stood, but never under the phone's clock, notch or camera hole (some phones keep 59 px there).
// The phone tells its edges before the first page is drawn, so this also works inside a style sheet.
import { initialWindowMetrics } from 'react-native-safe-area-context';
export const topEdge = (was: number): number => Math.max(was, Math.round((initialWindowMetrics?.insets.top ?? 0) + 4));
