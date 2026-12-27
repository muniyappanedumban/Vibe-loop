// A page that needs the whole screen (the camera): RAJI's round button stands aside while it is in front.
import { useCallback } from 'react';
import { useFocusEffect } from '@react-navigation/native';
import { create } from 'zustand';
export const useCovers = create<{ n: number }>(() => ({ n: 0 }));
export function useCover() { useFocusEffect(useCallback(() => { useCovers.setState(s => ({ n: s.n + 1 })); return () => useCovers.setState(s => ({ n: Math.max(0, s.n - 1) })); }, [])); }
