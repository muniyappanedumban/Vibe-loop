// My Style without internet: the staff's last words and the person's choices, on this phone only, one for each account. The photo, height and weight are never kept.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
import type { MakerStatus } from './maker';
import type { Face, HairType, Texts, Tone, Who } from './styleCore';

const KEY = (id: string | null | undefined) => `vibeloop.myStyle.${id ?? 'none'}`; const now = () => KEY(useSession.getState().activeId);
onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
export type StyleInfo = Texts & { status: MakerStatus; state?: string | null; weekly?: { on: boolean; day: number; hour: number } }; export type StylePick = { tone: Tone; face: Face; hair: HairType; who: Who; state: string; place: string };
export type SavedStyle = { info?: StyleInfo; pick?: Partial<StylePick> };
export const loadStyle = (): Promise<SavedStyle> => AsyncStorage.getItem(now()).then(s => { const v = s ? JSON.parse(s) : null; return v && typeof v === 'object' ? { info: v.info?.seasons && v.info?.places && v.info?.months && v.info?.status ? v.info : undefined, pick: v.pick } : {}; }).catch(() => ({}));
export const saveStyle = (v: SavedStyle): Promise<void> => AsyncStorage.setItem(now(), JSON.stringify(v)).catch(() => {});
export const dropStyle = (): Promise<void> => AsyncStorage.removeItem(now()).catch(() => {});
