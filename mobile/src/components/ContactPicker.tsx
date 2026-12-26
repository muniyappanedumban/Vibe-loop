// Choose people from the phone's contacts: one, several or all, by name or number (features.contactsPicker, OFF; all at once: contactsPickAll, OFF).
// The contacts are read after a tap and the phone's own question. Names never leave the phone; only the ticked numbers go to the one look-up.
import { inkOn } from '../lib/contrast';
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Linking, Platform, Pressable, Text, TextInput, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import { allTicked, book, chosen, Entry, look, showNumber, tick, tickAll, tickNumber, Ticks } from '../lib/contactBook';
import { Avatar, Btn, FixedFooter, Header, Screen } from './UI';
import { Icon } from './Icon';
import { SpeakToSearch } from './SpeakToSearch';

const K = 'app.components.ContactPicker.';
export const canPick = Platform.OS !== 'web';      // a browser has no contact list to read

function Box({ on, some }: { on: boolean; some?: boolean }) {
  return <View style={{ width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: on || some ? C.violet : C.line, backgroundColor: on ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>
    {on ? <Icon name="check" size={14} color={inkOn(C.violet)} /> : some ? <View style={{ width: 10, height: 2, backgroundColor: C.violet }} /> : null}</View>;
}

export function ContactPicker({ first = '', most, busy, onFind, onBack }: { /** a name RAJI was asked for */ first?: string; most: number; busy: boolean; onFind: (numbers: string[]) => void; onBack: () => void }) {
  const allOn = useSwitch('contactsPickAll');
  const [list, setList] = useState<Entry[] | null>(null); const [state, setState] = useState<'reading' | 'refused' | 'blocked' | 'failed' | 'ok'>('reading'); const [part, setPart] = useState(false);
  const [q, setQ] = useState(first); const [ticks, setTicks] = useState<Ticks>({});
  const read = async () => {
    setState('reading');
    try {
      const Contacts = await import('expo-contacts/legacy');
      const p = await Contacts.requestPermissionsAsync();
      if (p.status !== 'granted') return setState(p.canAskAgain ? 'refused' : 'blocked');
      setPart((p as any).accessPrivileges === 'limited');
      const { data } = await Contacts.getContactsAsync({ fields: [Contacts.Fields.PhoneNumbers] });
      setList(book(data as any)); setState('ok');
    } catch { setState('failed'); }
  };
  useEffect(() => { read(); }, []);
  const shown = useMemo(() => look(list ?? [], q), [list, q]); const nums = chosen(ticks); const people = Object.keys(ticks).length; const every = allTicked(ticks, shown); const over = nums.length > most;
  const item = ({ item: c }: { item: Entry }) => { const had = ticks[c.id] ?? []; const full = had.length === c.numbers.length; const many = c.numbers.length > 1;
    return <View style={{ borderBottomWidth: 1, borderBottomColor: C.line }}>
      <Pressable onPress={() => setTicks(t => tick(t, c))} accessibilityRole="checkbox" accessibilityState={{ checked: full ? true : had.length ? 'mixed' : false }} accessibilityLabel={`${c.name}, ${c.numbers.map(showNumber).join(', ')}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 64, paddingVertical: vsp(8) }}>
        <Avatar name={c.name} size={42} hue={(c.name.charCodeAt(0) * 37) % 360} />
        <View style={{ flex: 1 }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={T.h3}>{c.name}</Text><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={T.small}>{many ? $t(K + 'numbers_n', '{n} numbers').replace('{n}', String(c.numbers.length)) : showNumber(c.numbers[0])}</Text></View>
        <Box on={full} some={had.length > 0 && !full} />
      </Pressable>
      {many && had.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingLeft: vsp(54), paddingBottom: vsp(10) }}>{c.numbers.map(n => { const on = had.includes(n);
        return <Pressable key={n} onPress={() => setTicks(t => tickNumber(t, c, n))} accessibilityRole="checkbox" accessibilityState={{ checked: on }} accessibilityLabel={showNumber(n)} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(14), borderRadius: R.pill, borderWidth: 1.5, borderColor: on ? C.violet : C.line, backgroundColor: on ? C.violetSoft : 'transparent' }}>
          <Text style={[T.small, { color: on ? linkInk() : C.inkSoft, fontWeight: '700' }]}>{showNumber(n)}</Text></Pressable>; })}</View> : null}
    </View>; };
  const search = $t(K + 'search', 'Search a name or number');
  const wait = state === 'reading' ? <View style={{ alignItems: 'center', paddingVertical: S.xl }}><ActivityIndicator color={C.violet} /><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'reading', 'Reading your contacts on this phone…')}</Text></View>
    : state !== 'ok' ? <View style={{ paddingVertical: S.lg, gap: S.sm }}>
      <Text accessibilityRole="alert" style={T.body}>{state === 'failed' ? $t(K + 'failed', "Your contacts couldn't be read on this phone. You can still type numbers.") : $t(K + 'refused', 'LoopVib may not see your contacts. Allow it to choose people here, or go back and type numbers.')}</Text>
      {state === 'blocked' ? <Btn small title={$t(K + 'settings', 'Open phone settings')} onPress={() => Linking.openSettings()} /> : <Btn small title={$t(K + 'again', 'Try again')} onPress={read} />}</View> : null;
  return <View style={{ flex: 1 }}><Screen scroll={false} bottom={0}>
    <Header title={$t(K + 'title', 'Choose from contacts')} sub={$t(K + 'sub', 'Names stay on this phone. Only the numbers you tick are looked up.')} onBack={onBack} />
    {wait ?? <>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 50, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1.5, borderColor: C.line, paddingHorizontal: vsp(14) }}>
        <Icon name="search" size={18} color={C.inkSoft} /><TextInput value={q} onChangeText={setQ} placeholder={search} accessibilityLabel={search} placeholderTextColor={C.inkSoft} autoCorrect={false} maxLength={40} style={[T.body, { flex: 1, paddingVertical: vsp(10) }]} />
        {q ? <Pressable onPress={() => setQ('')} hitSlop={12} accessibilityRole="button" accessibilityLabel={$t(K + 'clear', 'Clear the search')}><Icon name="close" size={16} color={C.inkSoft} /></Pressable> : null}<SpeakToSearch onWords={setQ} /></View>
      {part ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'part', 'Your phone shares only the contacts you allowed. You can allow more in phone settings.')}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: 48 }}>
        <Text accessibilityLiveRegion="polite" style={T.small}>{(shown.length === 1 ? $t(K + 'count_one', '1 contact') : $t(K + 'count', '{n} contacts')).replace('{n}', String(shown.length))}</Text>
        {allOn && shown.length ? <Pressable onPress={() => setTicks(t => tickAll(t, shown, !every))} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{every ? $t(K + 'none', 'Clear all') : q ? $t(K + 'all_shown', 'Select these') : $t(K + 'all', 'Select all')}</Text></Pressable>
          : people ? <Pressable onPress={() => setTicks({})} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t(K + 'none', 'Clear all')}</Text></Pressable> : null}</View>
      <FlatList style={{ flex: 1 }} data={shown} extraData={ticks} keyExtractor={c => c.id} renderItem={item} keyboardShouldPersistTaps="handled" initialNumToRender={14} windowSize={9}
        ListEmptyComponent={<Text style={[T.small, { textAlign: 'center', marginVertical: S.lg }]}>{q ? $t(K + 'no_match', 'No contact matches that.') : $t(K + 'empty', 'No contacts with a phone number on this phone.')}</Text>} />
    </>}
  </Screen>
  {state === 'ok' ? <FixedFooter><View style={{ flex: 1 }}>{over ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: 6 }]}>{$t(K + 'too_many', 'One search takes up to {n} numbers. Untick some.').replace('{n}', String(most))}</Text> : null}
    <Btn icon="search" title={people ? $t(K + 'find_n', 'Find {n} on LoopVib').replace('{n}', String(people)) : $t(K + 'pick_some', 'Tick the people to find')} disabled={busy || !nums.length || over} onPress={() => onFind(nums)} /></View></FixedFooter> : null}
  </View>;
}
