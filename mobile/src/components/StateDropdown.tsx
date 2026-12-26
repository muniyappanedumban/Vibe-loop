// Owner 12 Dec (simulator screenshot): the state / union territory choice is a dropdown, not a wall of 36 chips.
// One field shows the choice; tapping it opens a searchable list (states, then union territories). Pure UI, no network.
import { turn } from '../lib/rtl';
import { vfs, vsp } from '../theme/tokens';
import React, { useMemo, useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { IN_STATES, filterStates } from '../lib/india';
import { t as $t } from '../lib/config';
import { C, S } from '../theme/tokens';
import { Icon } from './Icon';

export type DropColors = { ink: string; soft: string; line: string; surface: string; accent: string; bg: string };
const DEF: DropColors = { ink: C.ink, soft: C.inkSoft, line: C.line, surface: C.surface, accent: C.violet, bg: C.bg };


export function StateDropdown({ value, suggested, onChange, disabled, colors }: {
  value: string | null; suggested?: string | null; onChange: (code: string) => void; disabled?: boolean; colors?: Partial<DropColors>;
}) {
  const c = { ...DEF, ...colors };
  const [open, setOpen] = useState(false); const [q, setQ] = useState('');
  const cur = IN_STATES.find(x => x.code === (value || suggested));
  const list = useMemo(() => filterStates(q), [q]);
  const pick = (code: string) => { setOpen(false); setQ(''); onChange(code); };
  const row = (x: typeof IN_STATES[number]) => {
    const on = x.code === value;
    return <Pressable key={x.code} onPress={() => pick(x.code)} accessibilityRole="button" accessibilityState={{ selected: on }}
      style={{ flexDirection: 'row', alignItems: 'center', minHeight: 48, paddingHorizontal: S.lg, borderBottomWidth: 1, borderBottomColor: c.line }}>
      <Text style={{ flex: 1, fontSize: vfs(16), color: c.ink, fontWeight: on ? '700' : '500' }}>{x.name}</Text>
      {on ? <Icon name="check" size={18} color={c.accent} /> : null}
    </Pressable>;
  };
  const states = list.filter(x => !x.ut), uts = list.filter(x => x.ut);
  const head = (t: string) => <Text style={{ paddingHorizontal: S.lg, paddingTop: S.md, paddingBottom: vsp(6), fontSize: vfs(12), fontWeight: '700', letterSpacing: 0.6, color: c.soft }}>{t}</Text>;
  return <>
    <Pressable disabled={disabled} onPress={() => setOpen(true)} accessibilityRole="button"
      accessibilityLabel={$t('app.components.StateDropdown.label', 'State or union territory') + (cur ? `: ${cur.name}` : '')}
      style={{ flexDirection: 'row', alignItems: 'center', minHeight: 52, borderRadius: 16, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface, paddingHorizontal: vsp(16), marginVertical: 10, opacity: disabled ? 0.6 : 1 }}>
      <Text style={{ flex: 1, fontSize: vfs(16), color: cur ? c.ink : c.soft }} numberOfLines={1}>
        {cur ? cur.name : $t('app.components.StateDropdown.choose', 'Choose your state')}
        {!value && cur ? <Text style={{ color: c.soft }}>{'  ·  ' + $t('app.components.StateDropdown.from_pin', 'from your PIN, tap to save')}</Text> : null}
      </Text>
      <View style={{ transform: [{ rotate: turn('90deg') }] }}><Icon name="chevron" size={18} color={c.soft} /></View>
    </Pressable>
    <MoModal visible={open} animationType="slide" transparent onRequestClose={() => setOpen(false)}>
      <Pressable style={{ flex: 1, backgroundColor: 'rgba(10,14,30,0.35)' }} onPress={() => setOpen(false)} accessibilityLabel={$t('app.components.StateDropdown.close', 'Close')} />
      <View style={{ maxHeight: '78%', backgroundColor: c.bg, borderTopLeftRadius: 24, borderTopRightRadius: 24, paddingTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', paddingHorizontal: S.lg, gap: S.sm }}>
          <Text style={{ flex: 1, fontSize: vfs(18), fontWeight: '800', color: c.ink }}>{$t('app.components.StateDropdown.title', 'State / union territory')}</Text>
          <Pressable onPress={() => setOpen(false)} accessibilityRole="button" accessibilityLabel={$t('app.components.StateDropdown.close', 'Close')} hitSlop={10}><Icon name="close" size={22} color={c.soft} /></Pressable>
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, margin: S.lg, marginBottom: S.sm, minHeight: 46, borderRadius: 14, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface, paddingHorizontal: vsp(12) }}>
          <Icon name="search" size={18} color={c.soft} />
          <TextInput value={q} onChangeText={setQ} placeholder={$t('app.components.StateDropdown.search', 'Search, e.g. Tamil Nadu')} placeholderTextColor={c.soft} style={{ flex: 1, fontSize: vfs(16), color: c.ink }} maxLength={40} autoCorrect={false} />
        </View>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: vsp(40) }}>
          {states.length ? head($t('app.components.StateDropdown.states', 'STATES')) : null}{states.map(row)}
          {uts.length ? head($t('app.components.StateDropdown.uts', 'UNION TERRITORIES')) : null}{uts.map(row)}
          {!list.length ? <Text style={{ padding: S.lg, color: c.soft }}>{$t('app.components.StateDropdown.none', 'No match. Try another spelling.')}</Text> : null}
        </ScrollView>
      </View>
    </MoModal>
  </>;
}
