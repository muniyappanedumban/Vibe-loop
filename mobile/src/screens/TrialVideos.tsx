// Trial videos (server trial_videos.py; switch trialVideo, OFF): shown first to people who don't follow you. Real counts only; you decide what happens next.
import React, { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { Btn, Card, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { trialDay } from '../lib/trialVideos';
import { num as fmtNum } from '../lib/locale';

type Trial = { id: string; text: string; state: 'running' | 'over' | 'shared' | 'ended'; at: number; until: number; views: number; likes: number; followers: number; compared: 'better' | 'same' | 'lower' | null };
const K = 'app.screens.TrialVideos.';
export const useTrialsOn = () => useConfig(x => (x.cfg.features as any).trialVideo === true);

/** Under "Who sees it" in Make, for one video that everyone may see. */
export function TrialToggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return <Card style={{ marginTop: S.md }}><ToggleRow label={$t(K + 'try', 'Try on new people first')} value={value} onChange={onChange} />
    <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'try_why', "Your followers won't see it yet. You decide later if everyone should.")}</Text></Card>;
}
/** The way in, from Creator insights. */
export function TrialsRow() { const on = useTrialsOn(), nav = useNavigation<any>(); return on ? <Card><Row icon="eye" title={$t(K + 'title', 'My trials')} sub={$t(K + 'sub', 'Only you can see this')} onPress={() => nav.navigate('TrialVideos')} /></Card> : null; }

export function TrialVideos() {
  const on = useTrialsOn(), nav = useNavigation<any>(), { toast, show } = useToast(); const [list, setList] = useState<Trial[] | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [sure, setSure] = useState<string | null>(null);
  const load = useCallback(() => { if (!on) return; setErr(null); call<{ items: Trial[] }>('GET', '/me/trials').then(r => setList(r.items)).catch(e => setErr(e.message)); }, [on]);
  useFocusEffect(load);
  if (!on) return <Screen><Header title={$t(K + 'title', 'My trials')} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={['trialVideo']} /></Screen>;
  const act = async (t: Trial, what: 'share' | 'end') => {
    if (busy) return; if (sure !== t.id + what) return setSure(t.id + what); setSure(null); setBusy(true);
    try { await call('POST', `/posts/${t.id}/trial/${what}`); load(); show(what === 'share' ? $t(K + 'shared_now', 'Shared with everyone') : $t(K + 'ended_now', 'Ended. Only you can see it now.')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const state = (t: Trial) => { if (t.state === 'shared') return $t(K + 's_shared', 'Shared with everyone'); if (t.state === 'ended') return $t(K + 's_ended', 'Ended'); if (t.state === 'over') return $t(K + 's_over', 'Time is over. Share it, or end it.'); const d = trialDay(t.at, t.until, Date.now()); return $t(K + 's_day', 'Day {n} of {all}').replace('{n}', String(d.n)).replace('{all}', String(d.all)); };
  const num = (n: number, w: string) => <View style={{ flex: 1, alignItems: 'center' }}><Text style={T.h3}>{fmtNum(n, 3)}</Text><Text style={[T.small, { color: C.inkSoft, textAlign: 'center' }]}>{w}</Text></View>;
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => load()}>
    <Header title={$t(K + 'title', 'My trials')} sub={$t(K + 'sub', 'Only you can see this')} />
    {!list ? <LoadState loading={!err} err={err} onRetry={load} /> : !list.length ? <LoadState empty={$t(K + 'empty', 'No trials yet. When you post a video, choose "Try on new people first".')} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} /> : null}
    {list?.map(t => <Card key={t.id}>
      <Text style={T.h3} numberOfLines={2}>{t.text || $t(K + 'untitled', 'Video')}</Text><Text style={[T.small, { color: C.inkSoft, marginBottom: S.sm }]}>{state(t)}</Text>
      <View style={{ flexDirection: 'row', marginBottom: S.sm }}>{num(t.views, $t(K + 'views', 'views'))}{num(t.likes, $t(K + 'likes', 'likes'))}{num(t.followers, $t(K + 'followers', 'new followers in this time'))}</View>
      {t.compared ? <Text style={[T.small, { marginBottom: S.sm }]}>{t.compared === 'better' ? $t(K + 'better', 'More likes for each view than your usual video.') : t.compared === 'lower' ? $t(K + 'lower', 'Fewer likes for each view than your usual video.') : $t(K + 'same', 'About as many likes for each view as your usual video.')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {t.state === 'running' || t.state === 'over' ? <><Btn small disabled={busy} title={sure === t.id + 'share' ? $t(K + 'sure_share', 'Tap again to share') : $t(K + 'share', 'Share with everyone')} onPress={() => act(t, 'share')} /><Btn small kind="ghost" disabled={busy} title={sure === t.id + 'end' ? $t(K + 'sure_end', 'Tap again to end') : $t(K + 'end', 'End the trial')} onPress={() => act(t, 'end')} /></> : null}
        <Btn small kind="ghost" title={$t(K + 'open', 'Open')} onPress={() => nav.navigate('PostDetail', { id: t.id })} /></View>
    </Card>)}
  </Screen>{toast}</View>;
}
