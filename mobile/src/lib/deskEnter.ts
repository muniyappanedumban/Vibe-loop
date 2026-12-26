// A chat on a computer: Enter sends, Shift + Enter begins a new line. On a phone, also in its browser, Enter stays a new line (the person's own setting "Enter to send" is separate).
import { Platform } from 'react-native';
import { enterSends } from './webInput';
const desk = Platform.OS === 'web' && !!(globalThis as any).matchMedia?.('(hover: hover) and (pointer: fine)').matches;
export const deskEnter = (send: () => void) => (desk ? (e: any) => { const n = e?.nativeEvent ?? e; if (enterSends(n)) { e.preventDefault?.(); send(); } } : undefined);
