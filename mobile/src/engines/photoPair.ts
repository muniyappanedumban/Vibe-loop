// The colours of the last photo a person used (features.photoColours, OFF), offered in the other places the admin allows: their websites, ad pictures and words on stories. Kept on this phone.
import { useMemo } from 'react';
import { useSwitch } from '../lib/config';
import { useChoice } from './choice';
import { useKept } from './keep';
import { bubbleKey, bubbleOf, LOOKS, toneRow, type Look, type Main } from './palette';

export const PHOTO_PLACES = ['app', 'chats', 'bubbles', 'profile', 'sites', 'ads', 'stories'] as const; export type PhotoPlace = typeof PHOTO_PLACES[number];
const EVERY: string[] = [...PHOTO_PLACES];
export type KeptLook = { list: Main[]; look: Look; lead: number };
export const NO_LOOK: KeptLook = { list: [], look: 'soft', lead: -1 };
export const readKeptLook = (r: any): KeptLook => { const list = (Array.isArray(r?.list) ? r.list : []).filter((m: any) => /^#[0-9A-F]{6}$/i.test(m?.hex) && m.share > 0).slice(0, 8).map((m: any) => ({ hex: String(m.hex).toUpperCase(), share: Number(m.share) })); return { list, look: LOOKS.includes(r?.look) ? r.look : 'soft', lead: Number.isInteger(r?.lead) && r.lead < list.length ? r.lead : -1 }; };
export const usePlaces = () => { const on = useSwitch('photoColours'), may = useChoice('photoPlaces', EVERY); return useMemo(() => (on ? may : []) as PhotoPlace[], [on, may]); };
/** As it is kept: `photo:#112233-#445566`; null while there is no photo, the part is off or the place is not allowed. */
export function usePhotoPair(place: PhotoPlace): string | null { const may = usePlaces().includes(place), [k] = useKept('colours', NO_LOOK, readKeptLook); return useMemo(() => (may && k.list.length ? bubbleKey(bubbleOf(k.list, 4.5, k.lead)) : null), [may, k]); }
/** Up to four colours of the photo for words and signs on a story: as they are in the photo. */
export function usePhotoInks(): string[] { const may = usePlaces().includes('stories'), [k] = useKept('colours', NO_LOOK, readKeptLook); return useMemo(() => (may ? toneRow(k.list) : []), [may, k]); }
