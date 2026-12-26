// The one source for the maker credit in the app. Admin has its own copy in admin/src/madeBy.ts with the same wording.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React from 'react';
import { View, Text, ViewStyle, Pressable } from 'react-native';
import { isDark } from '../theme/appearance';

export const MADE_BY = { product: 'Made in India', crafted: 'Crafted in Dharmapuri, Tamil Nadu' } as const;

// EM-04 variants.footer: 'links' adds Terms · Privacy under the credit; 'minimal' and 'none' show one line. The maker
// credit itself is a brand rule and is never hidden by a token.
const footer = (): string => { try { return require('../theme/applyTheme').TOKENS.social?.variants?.footer ?? ''; } catch { return ''; } };
const openLegal = (d: 'terms' | 'privacy') => { try { require('../lib/consents').openDoc(d); } catch {} };

/** Quiet two-line credit. `dark` for use on dark backgrounds (splash / onboarding). */
export function MadeBy({ dark, style, align = 'center' }: { dark?: boolean; style?: ViewStyle; align?: 'center' | 'left' }) {
  const c = dark || isDark() ? 'rgba(255,255,255,0.7)' : 'rgba(14,24,56,0.68)';
  return (
    <View style={[{ alignItems: align === 'center' ? 'center' : 'flex-start', gap: 2, paddingVertical: vsp(12) }, style]} accessible accessibilityLabel={`${MADE_BY.product}. ${MADE_BY.crafted}.`}>
      <Text style={{ color: c, fontSize: vfs(12), fontWeight: '600' }}>{MADE_BY.product}</Text>
      {footer() === 'minimal' || footer() === 'none' ? null : <Text style={{ color: c, fontSize: vfs(11), fontWeight: '500' }}>{MADE_BY.crafted}</Text>}
      {footer() === 'links' ? <View style={{ flexDirection: 'row', gap: 12, marginTop: 4 }}>
        <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} onPress={() => openLegal('terms')} accessibilityRole="link"><Text style={{ color: c, fontSize: vfs(11), fontWeight: '700' }}>{$t("app.components.MadeBy.terms", "Terms")}</Text></Pressable>
        <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} onPress={() => openLegal('privacy')} accessibilityRole="link"><Text style={{ color: c, fontSize: vfs(11), fontWeight: '700' }}>{$t("app.components.MadeBy.privacy", "Privacy")}</Text></Pressable>
      </View> : null}
    </View>
  );
}
