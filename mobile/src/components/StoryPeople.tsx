// Stream preferences: stories from people you don't know (features.blinkOrder, OFF). One choice for the story row and for suggested stories.
// Server: /me/blink-prefs (404 while off: nothing is shown). Under 18 it stays off.
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Section, ToggleRow } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { saver } from '../lib/saver';

type P = { strangers: boolean; fixed: boolean };
export function StoryPeople({ fail }: { fail: (e: any) => void }) {
  const on = useSwitch('blinkOrder'); const [p, setP] = useState<P | null>(null); const no = useRef(fail); no.current = fail;
  const get = () => call<P>('GET', '/me/blink-prefs');
  const keep = useRef(saver<P>({ set: setP, load: get, fail: e => no.current(e) })).current;
  useEffect(() => { if (!on) return setP(null); let live = true; get().then(x => { if (live) setP(x); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!p) return null;
  return <Section title={$t('app.components.StoryPeople.title', 'Stories')}><Card>
    {p.fixed ? null : <ToggleRow label={$t('app.components.StoryPeople.strangers', "Stories from people I don't know")} value={p.strangers} onChange={v => keep(() => call<P>('PUT', '/me/blink-prefs', { strangers: v }))} />}
    <Text style={T.small}>{p.fixed ? $t('app.components.StoryPeople.young', 'Under 18, you only see stories from people you know.') : $t('app.components.StoryPeople.order', 'People you know always come first.')}</Text>
  </Card></Section>;
}
