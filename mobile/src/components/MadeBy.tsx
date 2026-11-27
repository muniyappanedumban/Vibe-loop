// The one source for the maker credit in the app. Admin has its own copy in admin/src/madeBy.ts with the same wording.
import React from 'react';
import { View, Text, ViewStyle } from 'react-native';
import { isDark } from '../theme/appearance';

export const MADE_BY = { product: 'A product of Dendo', crafted: 'Crafted in Dharmapuri, Tamil Nadu' } as const;

/** Quiet two-line credit. `dark` for use on dark backgrounds (splash / onboarding). */
export function MadeBy({ dark, style, align = 'center' }: { dark?: boolean; style?: ViewStyle; align?: 'center' | 'left' }) {
  const c = dark || isDark() ? 'rgba(255,255,255,0.55)' : 'rgba(14,24,56,0.45)';
  return (
    <View style={[{ alignItems: align === 'center' ? 'center' : 'flex-start', gap: 2, paddingVertical: 12 }, style]} accessible accessibilityLabel={`${MADE_BY.product}. ${MADE_BY.crafted}.`}>
      <Text style={{ color: c, fontSize: 12, fontWeight: '600' }}>{MADE_BY.product}</Text>
      <Text style={{ color: c, fontSize: 11, fontWeight: '500' }}>{MADE_BY.crafted}</Text>
    </View>
  );
}
