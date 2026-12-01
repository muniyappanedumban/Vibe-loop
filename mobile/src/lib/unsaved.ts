// CAT10K M055.A09 unsaved-changes guard: leaving a form with edits asks first (Keep editing / Discard).
import { useEffect, useRef } from 'react';
import { Alert, Platform } from 'react-native';
import { catalogOn, itemId } from './catalog10k';

export function useUnsavedGuard(navigation: any, dirty: boolean) {
  const d = useRef(dirty); d.current = dirty;
  useEffect(() => navigation.addListener('beforeRemove', (e: any) => {
    if (!d.current || !catalogOn(itemId(55, 9, 1), 'glow')) return;
    e.preventDefault();
    const leave = () => navigation.dispatch(e.data.action);
    if (Platform.OS === 'web') { if ((globalThis as any).confirm?.('You have unsaved changes. Discard them?')) leave(); return; }
    Alert.alert('Discard changes?', 'You have changes that aren\'t saved yet.', [{ text: 'Keep editing', style: 'cancel' }, { text: 'Discard', style: 'destructive', onPress: leave }]);
  }), [navigation]);
  /** Call right before navigating away after a successful save. */
  return () => { d.current = false; };
}
