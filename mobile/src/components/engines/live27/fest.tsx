// The festival scene (owner 26 Dec 2026, OFF; backend app/live27/fest.py): today's festival, or one that comes, drawn stroke by stroke with its greeting and the person's name.
// It becomes a picture or a clip only when they tap, and is posted only when they say so. Its days come from the server, confirmed; nothing is guessed here.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../../../lib/api';
import { t as $t, useConfig } from '../../../lib/config';
import { date } from '../../../lib/locale';
import { festivalOf, type Festival } from '../../../theme/festivalLook';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { Btn, Chip } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.fest.';
const day = (d: string) => date(new Date(d + 'T00:00:00+05:30'), { day: 'numeric', month: 'short' });
type Coming = Pick<Festival, 'id' | 'name' | 'greet' | 'own' | 'scene' | 'art' | 'pat' | 'colors'> & { date: string; hidden?: boolean; kind?: string };
/** Read alone when the page is opened on a day without a festival, so today's costs no call. */
export function FestivalScene({ navigation, route }: any) {
  const now = useConfig(s => festivalOf(s.cfg)); const ask = route?.params?.id as string | undefined; const [rows, setRows] = useState<Coming[] | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0), [id, setId] = useState<string | undefined>(ask);
  useEffect(() => { let on = true; setErr(''); call<{ items: Coming[] }>('GET', '/me/festivals').then(x => { if (on) setRows(x.items.filter(r => !r.hidden).slice(0, 8)); }).catch(e => { if (on) setErr(e?.message ?? ''); }); return () => { on = false; }; }, [n]);
  const f = (id && id !== now?.id ? rows?.find(r => r.id === id) : undefined) ?? now ?? rows?.[0];
  if (!f) return err ? <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{err}</Text><Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={() => setN(x => x + 1)} /></View>
    : rows ? <Text style={T.small}>{$t(K + 'none', 'No confirmed festival day is coming up. It opens here when one is near.')}</Text> : <ListLoading />;
  const calm = 'calm' in f ? !!(f as Festival).calm : (f as Coming).kind === 'remembrance', all = [...(now ? [{ id: now.id, name: now.name, date: '' }] : []), ...(rows ?? []).filter(r => r.id !== now?.id)];
  return <View style={{ gap: S.md }}>
    <LivePhoto key={f.id} engine="festivalScene" navigation={navigation} real={{ data: { festival: { name: f.name, greet: f.greet, own: f.own ?? '', scene: f.scene, art: f.art, pat: f.pat, colors: f.colors, calm } } }} />
    {all.length > 1 ? <View style={{ gap: 6 }}><Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'which', 'Another festival')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{all.map(r => <Chip key={r.id} label={r.date ? `${r.name} · ${day(r.date)}` : r.name} active={r.id === f.id} onPress={() => setId(r.id)} />)}</View></View> : null}
    <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'post', 'Nothing is posted until you say so.')}</Text>
  </View>;
}
export const festPages = (): EnginePage[] => [
  { key: 'festivalScene', title: $t(K + 'title', 'Festival scene'), sub: $t(K + 'sub', 'The festival of the day, drawn for you'), icon: 'spark', page: FestivalScene },
];
