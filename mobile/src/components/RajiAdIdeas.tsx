// Ideas for the words of an ad (features.adsTaglineIdeas, OFF). One small part for every ad form: the ready lines staff keep (ads_taglines.py), and new ones
// RAJI writes from one sentence (raji_ads.py; only with RAJI for ads on). A tap puts a line into the person's own field, where every word can be changed.
// It saves nothing and sends nothing.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { moduleCall } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { Btn, Chip, Field, Row } from './UI';
import { Card } from './CompactCard';

type Group = { id: string; name: string; lines: string[] }; type Got = { lines: string[]; left: number | null; source: 'model' | 'list'; note: string };
const call = moduleCall('ads'); const FEW = 6;
export function RajiAdIdeas({ about, group, kind = 'tagline', onPick }: { /** what the form already says; the person can change it here */ about?: string; group?: 'brand' | 'product' | 'business' | 'creator' | 'offers' | 'app'; kind?: 'tagline' | 'headline'; onPick: (line: string) => void }) {
  const on = useSwitch('adsTaglineIdeas'), raji = useSwitch('rjiAds'); const [open, setOpen] = useState(false); const [text, setText] = useState(''); const [typed, setTyped] = useState(false);
  const [ready, setReady] = useState<Group[] | null>(null); const [at, setAt] = useState<string | undefined>(group); const [all, setAll] = useState(false);
  const [got, setGot] = useState<Got | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  useEffect(() => { if (!on || !open || ready) return; call<{ groups: Group[] }>('GET', '/ads/taglines').then(r => { if (live.current) setReady(r.groups); }).catch(() => { if (live.current) setReady([]); }); }, [on, open, ready]);
  if (!on) return null;
  const said = (typed ? text : about ?? '').trim(); const mine = ready?.find(g => g.id === at) ?? ready?.[0];
  const pick = (x: string) => { onPick(x); setOpen(false); };
  const ask = async () => {
    if (busy || said.length < 3) return; setBusy(true); setErr('');
    try { const r = await call<Got>('POST', '/ads/taglines/ideas', { about: said.slice(0, 400), kind, ...(mine ? { group: mine.id } : group ? { group } : {}) }, 45_000); if (live.current) setGot(r); }
    catch (e: any) { if (live.current) setErr(e?.message ?? $t('app.components.RajiAdIdeas.failed', 'That did not work. Try again.')); } finally { if (live.current) setBusy(false); }
  };
  if (!open) return <Btn small kind="ghost" icon="spark" title={$t('app.components.RajiAdIdeas.ideas', 'Ideas for this line')} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} />;
  return (<Card style={{ marginBottom: S.md }}>
    {mine ? <>
      {ready!.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{ready!.map(g => <Chip key={g.id} label={g.name} active={g.id === mine.id} onPress={() => { setAt(g.id); setAll(false); }} />)}</View> : null}
      {(all ? mine.lines : mine.lines.slice(0, FEW)).map(x => <Row key={x} icon="text" title={x} onPress={() => pick(x)} />)}
      {!all && mine.lines.length > FEW ? <Btn small kind="ghost" title={$t('app.components.RajiAdIdeas.more', 'Show more')} onPress={() => setAll(true)} style={{ alignSelf: 'flex-start' }} /> : null}
    </> : null}
    {raji ? <Field label={$t('app.components.RajiAdIdeas.about', 'What is the ad about? One sentence is enough.')} value={typed ? text : about ?? ''} onChangeText={v => { setTyped(true); setText(v); }} maxLength={400} multiline />
      : ready && !mine ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.RajiAdIdeas.none', 'No ready lines right now. Write your own.')}</Text> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: got ? S.sm : 0 }}>
      {raji ? <Btn small title={busy ? $t('app.components.RajiAdIdeas.busy', 'Writing…') : got || err ? $t('app.components.RajiAdIdeas.again', 'Try again') : $t('app.components.RajiAdIdeas.write', 'Write ideas with RAJI')} disabled={busy || said.length < 3} onPress={ask} /> : null}
      <Btn small kind="ghost" title={$t('app.components.RajiAdIdeas.close', 'Close')} onPress={() => setOpen(false)} />
    </View>
    {got?.source === 'model' || !mine ? got?.lines.map(x => <Row key={x} icon="text" title={x} onPress={() => pick(x)} />) : null}
    {got ? <Text style={T.small} accessibilityLiveRegion="polite">{got.note}{got.left !== null ? ` ${$t('app.components.RajiAdIdeas.left', 'Left today:')} ${got.left}` : ''}</Text> : null}
  </Card>);
}
