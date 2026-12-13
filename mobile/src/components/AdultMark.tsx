// Edit post: the author marks their own post 18+ (features.adultBlock, OFF). Only people known to be adults see it then.
// Server: GET/PUT /posts/{id}/adult. A mark made by our team can't be taken off here.
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, ToggleRow } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { saver } from '../lib/saver';

type M = { adult: boolean; cat: string | null; byTeam: boolean };
export function AdultMark({ postId, fail }: { postId: string; fail: (e: any) => void }) {
  const on = useSwitch('adultBlock'); const [m, setM] = useState<M | null>(null); const no = useRef(fail); no.current = fail;
  const url = `/posts/${encodeURIComponent(postId)}/adult`; const get = () => call<M>('GET', url);
  const keep = useRef(saver<M>({ set: setM, load: get, fail: e => no.current(e) })).current;
  useEffect(() => { if (!on) return setM(null); let live = true; get().then(x => { if (live) setM(x); }).catch(() => {}); return () => { live = false; }; }, [on, postId]);
  if (!m) return null;
  return <Card style={{ marginTop: S.md }}>
    {m.byTeam ? <Text style={T.body}>{$t('app.components.AdultMark.team', 'Our team marked this post 18+.')}</Text>
      : <ToggleRow label={$t('app.components.AdultMark.label', 'Only for people 18 and over')} value={m.adult} onChange={v => keep(() => call('PUT', url, { on: v, cat: m.cat ?? 'adult' }).then(get))} />}
    <Text style={T.small}>{m.byTeam ? $t('app.components.AdultMark.ask', 'If you think that is wrong, write to support.') : $t('app.components.AdultMark.note', 'Nobody under 18 and nobody signed out will see it.')}</Text>
  </Card>;
}
