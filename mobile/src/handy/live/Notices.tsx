// Notices: a kind that is hardly ever opened may come without a sound (set-learns-what-you-ignore), and a person's own number of buzzes a day (set-buzz-budget). Both OFF.
// The phone counts which kinds are opened; only the choice "this kind stays quiet" goes to the server, because the server sends the notices.
import React, { useMemo, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Chip } from '../../components/UI';
import { t as $t } from '../../lib/config';
import { flash } from '../../lib/flash';
import { C, S, T } from '../../theme/tokens';
import { ignored } from '../lib/core';
import { chooseHandy, closedHandy, useHandy, useHandyStore } from '../store';
import { SpeedOwn } from './DataLeft';
import { Strip } from './Strip';

const K = 'app.handy.live.', ID = 'set-learns-what-you-ignore';
/** The kinds that may be made quiet. Messages, calls, money, safety and account notices always ring (the server says the same). */
const NAME: Record<string, string> = { reaction: 'Reactions', comment: 'Comments on your posts', follow: 'New followers', follow_request: 'Follow requests', follow_accepted: 'Accepted follow requests', blink: 'Story replies', post: 'Posts from people you follow', friend: 'Friend requests', live: 'Lives you wait for', collection: 'Shared collections', town: 'Local group activity', status: 'Moods', biz_update: 'Updates from businesses' };
export const kindName = (k: string) => $t(`${K}kind_${k}`, NAME[k] ?? k);
const failed = (e: any) => flash(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err');
const quieter = (quiet: string[], back: string[]) => chooseHandy(ID, { quiet }).then(() => flash($t(K + 'quiet_done', 'Saved'), 'ok', () => { chooseHandy(ID, { quiet: back }).catch(failed); }), failed);

/** Over the list of notices: one kind that nearly never is opened. */
export function NoticeHelp({ list, navigation }: { list: { kind: string; at: number }[]; navigation: any }) {
  const on = useHandy(ID), opens = useHandyStore(s => s.opens), quiet = useHandyStore(s => s.got?.quiet); const [no, setNo] = useState<string[]>([]);
  const k = useMemo(() => (on ? ignored(list.filter(n => NAME[n.kind] && !quiet?.includes(n.kind) && !no.includes(n.kind)), opens, Date.now()) : null), [on, list, opens, quiet, no]); if (!k) return null;
  return <Strip key={k} id={ID} navigation={navigation} big={$t(K + 'ignored', 'You hardly ever open: {kind}').replace('{kind}', kindName(k))} sub={$t(K + 'ignored_words', 'It can come without a sound. You still find it here.')}
    acts={[{ label: $t(K + 'make_quiet', 'Make it quiet'), main: true, on: () => quieter([...(quiet ?? []), k], quiet ?? []) }, { label: $t(K + 'let_ring', 'Let it ring'), on: () => { setNo(x => [...x, k]); void closedHandy(ID); } }]} />;
}
/** Under the answer in the list "Works by itself": the kinds that are quiet now, and one's own number. */
export function Own({ id }: { id: string }) {
  const it = useHandyStore(s => s.got?.items[id]), lim = useHandyStore(s => s.got?.lim[id]), quiet = useHandyStore(s => s.got?.quiet) ?? []; const [busy, setBusy] = useState(false); if (!it) return null;
  if (id.startsWith('fast-')) return <SpeedOwn id={id} />;
  if (id === ID && quiet.length) return <View style={{ gap: S.xs }}><Text style={T.small}>{$t(K + 'quiet_now', 'Quiet now. Tap one and it rings again')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{quiet.map(k => <Chip key={k} icon="close" label={kindName(k)} onPress={() => { void quieter(quiet.filter(x => x !== k), quiet); }} />)}</View></View>;
  if (!lim || !it.num) return null; const n = it.num, to = (v: number) => { if (busy || v < lim[0] || v > lim[1]) return; setBusy(true); chooseHandy(id, { num: v }).catch(failed).finally(() => setBusy(false)); };
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Text style={[T.small, { flex: 1 }]}>{$t(K + 'a_day', 'Buzzes a day')}</Text><Step name="−" label={$t('app.handy.less', 'Less')} off={busy || n <= lim[0]} onPress={() => to(n - 1)} /><Text accessibilityLiveRegion="polite" style={T.h3}>{n}</Text><Step name="+" label={$t('app.handy.more', 'More')} off={busy || n >= lim[1]} onPress={() => to(n + 1)} /></View>;
}
const Step = ({ name, label, off, onPress }: { name: string; label: string; off: boolean; onPress: () => void }) => <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: off }} disabled={off} onPress={onPress} style={({ pressed }) => ({ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violetSoft, opacity: off ? 0.4 : pressed ? 0.6 : 1 })}><Text style={[T.h3, { color: C.violet }]}>{name}</Text></Pressable>;
