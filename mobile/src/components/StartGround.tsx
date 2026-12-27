// The one start picture: our blue with the ring in the middle. The phone draws the same one before the app's code runs (plugins/withCalmStart.js), index.ts draws it
// while the look is read, and App.tsx keeps it over the first page until that page is drawn. Same colour, same size, same place: nothing blinks.
// Only the drawing lives here: index.ts loads this before the look is put on, so nothing that reads the look (theme/tokens, settings) may be imported.
import React from 'react';
import { View } from 'react-native';
import { BrandRing } from './BrandMark';
export const START = { blue: '#2F6BFF', ring: 86 };
export function StartGround({ children }: { children?: React.ReactNode }) {
  return <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: START.blue }}>
    <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }}><BrandRing size={START.ring} /></View>
    {children}
  </View>;
}
