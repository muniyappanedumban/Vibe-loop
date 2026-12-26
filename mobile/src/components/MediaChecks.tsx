// Before you post (page 99, 26 Dec): one list of checks for a photo or a video of one's own (pictureCheck, brandCheck, soundCheck), an estimate of the first three seconds (openingGuess)
// and the parts of a talk (voiceTurns). All OFF. Hints only: nothing is stopped and nothing is posted. Server: backend/app/media_checks.py, studio_smart.py, captions.py.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens'; import { Icon } from './Icon';
import { Btn, Card, Field } from './UI';
import { pickOne } from './PhotoTools';

export type Check = { key: string; ok: boolean; says: string }; export type Group = { key: string; checks: Check[] };
type Opening = { ready: boolean; estimate?: 'strong' | 'middle' | 'weak'; checks?: Check[]; says?: string }; type Turns = { ready: boolean; voices?: number; turns?: { voice: number; at: number; until: number; text: string }[]; says?: string };
const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const heads: Record<string, () => string> = { picture: () => $t('app.components.MediaChecks.picture', 'Picture'), brand: () => $t('app.components.MediaChecks.brand', 'Your brand'), sound: () => $t('app.components.MediaChecks.sound', 'Sound'), words: () => $t('app.components.MediaChecks.words', 'Words'), film: () => $t('app.components.MediaChecks.film', 'Film') };
const guess: Record<string, () => string> = { strong: () => $t('app.components.MediaChecks.strong', 'Estimate: a strong start'), middle: () => $t('app.components.MediaChecks.middle', 'Estimate: a fair start'), weak: () => $t('app.components.MediaChecks.weak', 'Estimate: a weak start') };

/** Each line says in words whether it is fine, so colour is never needed to read it. */
export function CheckLines({ checks }: { checks: Check[] }) {
  return <View style={{ gap: 4 }}>{checks.map(c => { const mark = c.ok ? $t('app.components.MediaChecks.fine', 'Fine') : $t('app.components.MediaChecks.look', 'Look at this');
    return <View key={c.key} accessible accessibilityLabel={`${mark}: ${c.says}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Icon name={c.ok ? 'check' : 'eye'} size={16} color={c.ok ? C.money : C.warn} /><Text style={[T.small, { flex: 1 }, c.ok ? null : { color: C.ink, fontWeight: '700' }]}>{c.says}</Text></View>; })}</View>;
}

export function MediaChecks({ show }: { show: (m: string, k?: any) => void }) {
  const p = useSwitch('pictureCheck'), b = useSwitch('brandCheck'), s = useSwitch('soundCheck'), smart = useSwitch('studioSmart'), first = useSwitch('openingGuess') && smart, who = useSwitch('voiceTurns') && smart; const list = p || b || s;
  const [text, setText] = useState(''); const [busy, setBusy] = useState(''); const [got, setGot] = useState<{ groups: Group[]; note: string } | null>(null); const [open, setOpen] = useState<Opening | null>(null); const [turns, setTurns] = useState<Turns | null>(null);
  const job = useRef(0); useEffect(() => () => { job.current++; }, []); if (!list && !first && !who) return null;
  const film = async (url: string, me: number) => {      // looked through once on the server, then read until it is there
    setBusy('film'); await call('POST', '/studio/look', { urls: [url] });
    for (let i = 0; i < 90; i++) { const r = (await call<any>('GET', `/studio/look?urls=${encodeURIComponent(url)}`)).items[url]; if (me !== job.current) return; if (r.state === 'done') break; if (r.state === 'failed' || r.state === 'cancelled') throw new Error($t('app.components.MediaChecks.unread', 'This video can’t be read. Choose another.')); await new Promise(z => setTimeout(z, 3000)); if (me !== job.current) return; }
    const [o, t] = await Promise.all([first ? call<Opening>('GET', `/studio/opening?url=${encodeURIComponent(url)}`) : null, who ? call<Turns>('GET', `/studio/turns?url=${encodeURIComponent(url)}`) : null]); if (me !== job.current) return;
    if ((o && !o.ready) || (t && !t.ready)) throw new Error($t('app.components.MediaChecks.later', 'This takes longer than usual. Try again in a few minutes.')); setOpen(o); setTurns(t);
  };
  const go = async () => { if (busy) return; const me = ++job.current; setBusy('list');
    try { const m = await pickOne(p || b ? ['images', 'videos'] : ['videos']); if (!m || me !== job.current) return; setGot(null); setOpen(null); setTurns(null);
      if (list) { const r = await call<any>('POST', '/me/checks', { url: m.url, text }); if (me !== job.current) return; setGot(r); }
      if (m.kind === 'video' && (first || who)) await film(m.url, me); }
    catch (e: any) { if (me === job.current) show(e?.message ?? $t('app.components.MediaChecks.failed', 'That didn’t work. Try again.'), 'err'); } finally { if (me === job.current) setBusy(''); } };
  return <Card><Text style={T.h3}>{$t('app.components.MediaChecks.title', 'Look it over before you post')}</Text>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.MediaChecks.sub', 'Choose something of yours. These are hints: nothing is posted and you decide.')}</Text>
    {list ? <Field label={$t('app.components.MediaChecks.caption', 'The words you want to post with it (optional)')} value={text} onChangeText={setText} maxLength={2200} multiline /> : null}
    <Btn small icon="image" disabled={!!busy} title={p || b ? $t('app.components.MediaChecks.pick', 'Choose a photo or video') : $t('app.components.MediaChecks.pick_video', 'Choose a video')} onPress={go} />
    {busy ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{busy === 'film' ? $t('app.components.MediaChecks.watching', 'Looking through the video…') : $t('app.components.MediaChecks.working', 'Looking at it…')}</Text> : null}
    {got && !got.groups.length && !open && !turns && !busy ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.MediaChecks.none', 'There is nothing to check in this one.')}</Text> : null}
    {got?.groups.map(g => <View key={g.key} style={{ marginTop: S.md, gap: 4 }}><Text style={T.body}>{heads[g.key]?.() ?? g.key}</Text><CheckLines checks={g.checks} /></View>)}
    {open?.estimate ? <View style={{ marginTop: S.md, gap: 4 }}><Text style={T.body}>{$t('app.components.MediaChecks.first', 'First three seconds')}</Text><Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{guess[open.estimate]!()}</Text><CheckLines checks={open.checks ?? []} /><Text style={T.small}>{$t('app.components.MediaChecks.promise', 'An estimate from your own film. It is no promise of views.')}</Text></View> : null}
    {turns ? <View style={{ marginTop: S.md, gap: 4 }}><Text style={T.body}>{$t('app.components.MediaChecks.turns', 'Whose turn it is')}</Text>
      {(turns.voices ?? 0) > 1 ? turns.turns!.slice(0, 60).map((x, i) => <Text key={i} style={T.small}>{`${clock(x.at)} – ${clock(x.until)}  `}<Text style={{ color: C.ink, fontWeight: '700' }}>{x.voice === 1 ? $t('app.components.MediaChecks.voice1', 'Voice 1') : $t('app.components.MediaChecks.voice2', 'Voice 2')}</Text>{x.text ? `  ${x.text}` : ''}</Text>) : null}
      <Text style={T.small}>{turns.says}</Text></View> : null}
    {got?.groups.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.MediaChecks.note', 'These are hints. You decide what you post.')}</Text> : null}</Card>;
}
