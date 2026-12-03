// Indian mobile number input with a fixed "+91" chip (#137). Accepts spaces/dashes; validPhone() checks 10 digits from 6–9.
import { t as $t } from '../lib/config';
import React from 'react';
import { View, Text, TextInput } from 'react-native';
import { C, R, T } from '../theme/tokens';

export const digitsOf = (s: string) => { const d = s.replace(/\D/g, ''); return d.length === 12 && d.startsWith('91') ? d.slice(2) : d.length === 11 && d.startsWith('0') ? d.slice(1) : d; };
export const validPhone = (s: string) => /^[6-9]\d{9}$/.test(digitsOf(s));
export { storedPhone } from '../lib/locale';
export const pretty = (s: string) => { const d = digitsOf(s).slice(0, 10); return d.length > 5 ? `${d.slice(0, 5)} ${d.slice(5)}` : d; };

export function PhoneField({ value, onChange, label = 'Mobile number', autoFocus }: { value: string; onChange: (v: string) => void; label?: string; autoFocus?: boolean }) {
  const bad = value.length > 0 && digitsOf(value).length >= 10 && !validPhone(value);
  return (
    <View style={{ marginBottom: 12 }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{label.toUpperCase()}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <View accessible accessibilityLabel={$t("app.components.PhoneField.country_code_plus_91_india", "Country code plus 91, India")} style={{ minHeight: 50, paddingHorizontal: 14, borderRadius: R.pill, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, justifyContent: 'center' }}>
          <Text style={{ fontWeight: '700', color: C.ink }}>+91</Text>
        </View>
        <TextInput value={pretty(value)} onChangeText={t => onChange(digitsOf(t).slice(0, 10))} keyboardType="phone-pad" autoComplete="tel" textContentType="telephoneNumber" autoFocus={autoFocus}
          placeholder="98765 43210" placeholderTextColor={C.inkSoft} maxLength={11} accessibilityLabel={label}
          style={{ flex: 1, minWidth: 0, minHeight: 50, borderRadius: 16, paddingHorizontal: 14, backgroundColor: C.surface, borderWidth: 1, borderColor: bad ? C.danger : C.line, color: C.ink, fontSize: 16, letterSpacing: 1 }} />
      </View>
      {bad ? <Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 4 }]}>{$t("app.components.PhoneField.indian_mobile_numbers_are_10_digits_star", "Indian mobile numbers are 10 digits starting with 6, 7, 8 or 9")}</Text> : null}
    </View>
  );
}
