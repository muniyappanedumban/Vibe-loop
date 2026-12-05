/* L1794: light clock and icons while a dark screen is the one in front. Only while focused: a screen pushed on top keeps this one
   mounted, and then the app's own bar (App.tsx) must show for the screen on top. */
import React from 'react';
import { StatusBar } from 'expo-status-bar';
import { useIsFocused } from '@react-navigation/native';
export function LightStatusBar() { const focused = useIsFocused(); return focused ? <StatusBar style="light" /> : null; }
