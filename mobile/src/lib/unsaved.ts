// CAT10K M055.A09 unsaved-changes guard: leaving a form with edits asks first (Keep editing / Discard).
import { useEffect, useRef } from 'react';
import { confirm } from './dialog';
import { catalogOn, itemId } from './catalog10k';
import { useConfig } from './config';
import { formChanged } from './unsavedRule';

export function useUnsavedGuard(navigation: any, dirty: boolean) {
  const d = useRef(dirty); d.current = dirty;
  useEffect(() => navigation.addListener('beforeRemove', (e: any) => {
    if (!d.current || !catalogOn(itemId(55, 9, 1), 'glow')) return;
    e.preventDefault();
    const leave = () => navigation.dispatch(e.data.action);
    confirm({ title: 'Discard changes?', message: 'You have changes that aren\'t saved yet.', cancel: 'Keep editing', ok: 'Discard', destructive: true }).then(yes => { if (yes) leave(); });
  }), [navigation]);
  /** Call right before navigating away after a successful save. */
  return () => { d.current = false; };
}

// 26 Dec (owner OK six gaps): the same guard for any long form without its own dirty tracking. Typing in a Field marks
// the screen edited; any main button press (Save, Send, Add) counts as done. Leaving with typed but unsent text asks first.
// Needs its own switch unsavedMore (OFF) as well as the catalog switch above (M055.A09).
const edited = new Set<string>();
export const markEdited = (key?: string) => { if (key) edited.add(key); };
export const clearEdited = (key?: string) => { if (key) edited.delete(key); };
export const isEdited = (key?: string) => !!key && edited.has(key);
export function useEditGuard(navigation: any, key?: string) {
  useEffect(() => {
    if (!key) return;
    edited.delete(key);
    const off = navigation.addListener('beforeRemove', (e: any) => {
      if (!edited.has(key) || (useConfig.getState().cfg.features as any)?.unsavedMore !== true || !catalogOn(itemId(55, 9, 1), 'glow')) return;
      e.preventDefault();
      confirm({ title: 'Discard changes?', message: 'You have changes that aren\'t saved yet.', cancel: 'Keep editing', ok: 'Discard', destructive: true })
        .then(yes => { if (yes) { edited.delete(key); navigation.dispatch(e.data.action); } });
    });
    return () => { off?.(); edited.delete(key); };
  }, [navigation, key]);
}

/** The same guard for such a form: leaving the page with changes in it asks first. */
export function useOpenFormGuard(navigation: any, form: unknown) {
  const was = useRef<string | null>(null);
  return useUnsavedGuard(navigation, formChanged(was, form));
}
