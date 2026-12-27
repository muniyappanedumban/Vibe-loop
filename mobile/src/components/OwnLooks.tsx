// "My own words" beside the ready looks on a photo (sfCustomTemplates, OFF).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Chip, Field } from './UI';
import { useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { keepLines, readLines } from '../lib/ownLooks';
import { LONGEST_LINE, cleanLine, lineLook, withLine, type SfTemplate } from '../lib/smartFilters';
import { S, T } from '../theme/tokens';

const K = 'app.ownLooks.';
export function OwnLooks({ active, onUse, dark }: { active: string | null; onUse: (t: SfTemplate) => void; dark?: boolean }) {
  const who = useSession(s => s.activeId) ?? ''; const [list, setList] = useState<string[]>([]), [text, setText] = useState(''), [open, setOpen] = useState(false);
  useEffect(() => { let live = true; setList([]); if (who) readLines(who).then(l => { if (live) setList(l); }); return () => { live = false; }; }, [who]);
  const put = (l: string[]) => { setList(l); keepLines(who, l); }; const add = () => { const v = cleanLine(text); if (!v) return; put(withLine(list, v)); setText(''); onUse(lineLook(v)); };
  const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 6 }, used = list.find(x => active === `own:${x}`);
  return <View style={{ marginTop: S.sm }}><View style={row}>{list.map(x => <Chip key={x} label={x} active={active === `own:${x}`} onPress={() => onUse(lineLook(x))} />)}<Chip icon={open ? 'close' : 'plus'} label={$t(K + 'mine', 'My own words')} active={open} onPress={() => setOpen(!open)} /></View>
    {open ? <View style={{ marginTop: S.sm }}><Field label={$t(K + 'line', 'Your line')} value={text} onChangeText={setText} maxLength={LONGEST_LINE} /><View style={row}>{([['time', $t(K + 'time', 'Time')], ['date', $t(K + 'date', 'Date')], ['city', $t(K + 'city', 'Town')]] as const).map(([k, n]) => <Chip key={k} icon="plus" label={n} onPress={() => setText(t => `${t}${t && !t.endsWith(' ') ? ' ' : ''}{${k}}`.slice(0, LONGEST_LINE))} />)}</View>
      <Text style={[T.small, { marginVertical: S.sm }, dark && { color: '#FFFFFF' }]}>{$t(K + 'note', 'Kept on this phone. The time, date and town are filled in when you use it.')}</Text>
      <View style={row}><Btn small title={$t(K + 'use', 'Keep and use')} disabled={!cleanLine(text)} onPress={add} />{used ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove this line')} onPress={() => { onUse(lineLook(used)); put(list.filter(x => x !== used)); }} /> : null}</View></View> : null}</View>;
}
