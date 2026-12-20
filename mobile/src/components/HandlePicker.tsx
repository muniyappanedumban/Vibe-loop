// The @ID field (owner, 12 Dec), one for sign-up's last step and for "New @ID" in settings: says at once whether the @ID is free
// (GET /handles/check), offers three free ones when it is taken, shows the allowed characters, and a "Random ID" button (GET /handles/random).
import { vfs } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, TextInput, Pressable, StyleSheet } from 'react-native';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { Icon } from './Icon';
import { R, S } from '../theme/tokens';

export type HandleLook = { ink: string; inkSoft: string; line: string; surface2: string; accent: string; danger: string };
export type HandleState = { available: boolean; reason: string | null; suggestions?: string[] } | null;
export const bareHandle = (v: string) => v.trim().replace(/^@+/, '').toLowerCase().replace(/[^a-z0-9._]/g, '').slice(0, 20);
export const handleFormOk = (v: string) => /^[a-z0-9._]{3,20}$/.test(bareHandle(v));

export function HandlePicker({ value, onChange, onState, look, autoFocus }: { value: string; onChange: (v: string) => void; onState?: (s: HandleState) => void; look: HandleLook; autoFocus?: boolean }) {
  const [st, setSt] = useState<HandleState>(null); const [busy, setBusy] = useState(false); const [hover, setHover] = useState<string | null>(null); const [focus, setFocus] = useState(false);
  const put = (s: HandleState) => { setSt(s); onState?.(s); };
  useEffect(() => {
    put(null); const h = bareHandle(value); if (!handleFormOk(h)) return;
    let live = true; const t = setTimeout(() => call<any>('GET', `/handles/check?h=${encodeURIComponent(h)}`).then(r => { if (live) put(r); }).catch(() => {}), 350);
    return () => { live = false; clearTimeout(t); };
  }, [value]);
  const random = async () => { if (busy) return; setBusy(true); try { const r = await call<{ handle: string }>('GET', '/handles/random'); onChange(bareHandle(r.handle)); } catch { /* the field stays as it is */ } finally { setBusy(false); } };
  const h = bareHandle(value); const short = h.length > 0 && h.length < 3;
  const line = st?.available ? look.accent : st && !st.available ? look.danger : focus ? look.accent : look.line;
  return (
    <View style={{ gap: S.sm }}>
      <View style={[s.box, { backgroundColor: look.surface2, borderColor: line, borderWidth: focus || st ? 2 : 1 }]}>
        <Text style={[s.at, { color: look.inkSoft }]}>@</Text>
        <TextInput value={h} onChangeText={t => onChange(bareHandle(t))} autoCapitalize="none" autoCorrect={false} autoFocus={autoFocus} maxLength={20} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)}
          placeholder={$t('app.components.HandlePicker.placeholder', 'yourname')} placeholderTextColor={look.inkSoft} accessibilityLabel={$t('app.components.HandlePicker.label', 'Your @ID')} style={[s.input, { color: look.ink }, { outlineStyle: 'none' } as any]} />{/* web: the box already shows focus; no second ring inside it */}
        {st?.available ? <Icon name="check" size={18} color={look.accent} /> : null}
      </View>
      <Text style={[s.small, { color: st?.available ? look.accent : st ? look.danger : look.inkSoft }]} accessibilityLiveRegion="polite">
        {st?.available ? `@${h} ${$t('app.components.HandlePicker.free', 'is free')}` : st ? `${st.reason ?? $t('app.components.HandlePicker.taken', 'That @ID is taken')}${st.suggestions?.length ? `. ${$t('app.components.HandlePicker.free_ones', 'Free ones:')}` : ''}`
          : short ? $t('app.components.HandlePicker.short', 'At least 3 characters') : $t('app.components.HandlePicker.hint', 'This is how people find and tag you.')}
      </Text>
      {st && !st.available && st.suggestions?.length ? <View style={s.row}>{st.suggestions.map(x => (
        <Pressable key={x} onPress={() => onChange(bareHandle(x))} onHoverIn={() => setHover(x)} onHoverOut={() => setHover(null)} accessibilityRole="button" accessibilityLabel={`${$t('app.components.HandlePicker.use', 'Use')} ${x}`}
          style={[s.chip, { borderColor: look.accent, backgroundColor: hover === x ? look.accent : look.surface2 }]}><Text style={[s.chipT, { color: hover === x ? '#fff' : look.accent }]}>{x}</Text></Pressable>))}</View> : null}
      <Text style={[s.small, { color: look.inkSoft }]}>{$t('app.components.HandlePicker.allowed', 'Letters a–z, numbers, dot and underscore. 3 to 20 characters.')}</Text>
      <Pressable onPress={random} disabled={busy} onHoverIn={() => setHover('random')} onHoverOut={() => setHover(null)} accessibilityRole="button"
        style={[s.random, { borderColor: look.line, backgroundColor: look.surface2, opacity: busy ? 0.6 : 1, transform: [{ translateY: hover === 'random' ? -2 : 0 }] }]}>
        <Icon name="spark" size={16} color={look.accent} /><Text style={[s.chipT, { color: look.ink }]}>{$t('app.components.HandlePicker.random', 'Random ID')}</Text></Pressable>
    </View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  box: { flexDirection: 'row', alignItems: 'center', borderRadius: R.md, paddingHorizontal: S.md, minHeight: 52, gap: 2 },
  at: { fontSize: vfs(18), fontWeight: '700' },
  input: { flex: 1, fontSize: vfs(18), fontWeight: '600', paddingVertical: S.sm },
  small: { fontSize: vfs(13), lineHeight: 18 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm },
  chip: { borderWidth: 1, borderRadius: 999, paddingHorizontal: S.md, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  chipT: { fontSize: vfs(14), fontWeight: '700' },
  random: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: S.sm, borderWidth: 1, borderRadius: R.md, minHeight: 48 },
}));
