// RAJI marketing helper (features.rajiMarketing OFF, inside RAJI for business): ideas from the shop's own last 30 days and words for an ad.
// "Use it" opens the existing ad draft page with the words in it; the owner approves every ad there. Nothing is posted or spent from here.
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { Btn, Chip, Field, LoadState, Row } from './UI';
import { Card, Text } from '../screens/rjiKit';
import { C, S, T } from '../theme/tokens';

type Idea = { id: string; kind: 'best' | 'quiet' | 'asked'; title: string; text: string; about?: string; topic?: string };
const LANGS: ['en' | 'ta' | 'hi', string][] = [['en', 'English'], ['ta', 'தமிழ்'], ['hi', 'हिन्दी']];
export function RajiMarketing({ onAsked }: { onAsked: (topic: string) => void }) {
  const on = useConfig(x => ['rji', 'rajiBusiness', 'rajiMarketing'].every(k => (x.cfg.features as any)[k] === true)); const nav = useNavigation<any>();
  const [got, setGot] = useState<{ ideas: Idea[]; note: string } | null>(null); const [err, setErr] = useState<string | null>(null); const [about, setAbout] = useState(''); const [lang, setLang] = useState<'en' | 'ta' | 'hi'>('en'); const [busy, setBusy] = useState(false);
  const [lines, setLines] = useState<string[]>([]); const [note, setNote] = useState(''); const [pick, setPick] = useState<number | null>(null);
  const load = () => { setErr(null); call<{ ideas: Idea[]; note: string }>('GET', '/raji/marketing').then(setGot).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return null;
  const write = () => { setBusy(true); setErr(null); setPick(null); call<{ lines: string[]; note: string }>('POST', '/raji/marketing/words', { about: about.trim(), lang }, 60000).then(r => { setLines(r.lines); setNote(r.note); }).catch(e => setErr(e?.message ?? 'Not written')).finally(() => setBusy(false)); };
  const use = (i: Idea) => (i.kind === 'asked' ? onAsked(i.topic ?? '') : setAbout(i.about || i.title));
  return <Card><Text style={[T.body, { color: C.ink, fontWeight: '800' }]}>{$t('app.components.RajiMarketing.title', 'RAJI for my shop')}</Text>
    {!got ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {got.ideas.map(i => <Row key={i.id} title={i.title} sub={i.text} right={<Btn small kind="ghost" title={$t('app.components.RajiMarketing.use', 'Use it')} onPress={() => use(i)} />} />)}
      <Text style={[T.small, { color: C.inkSoft }]}>{got.note}</Text>
      <View style={{ marginTop: S.md, gap: S.xs }}><Field label={$t('app.components.RajiMarketing.about', 'What the ad is about, in your words')} value={about} onChangeText={setAbout} multiline maxLength={300} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{LANGS.map(([c, n]) => <Chip key={c} label={n} active={lang === c} onPress={() => setLang(c)} />)}</View>
        <Btn small title={busy ? '…' : $t('app.components.RajiMarketing.write', 'Write three lines')} disabled={busy || about.trim().length < 4} onPress={write} style={{ alignSelf: 'flex-start' }} /></View>
      {lines.map((l, i) => pick === i ? <Field key={i} label={$t('app.components.RajiMarketing.change', 'You can change them')} value={l} onChangeText={t => setLines(lines.map((x, k) => (k === i ? t : x)))} maxLength={120} /> : <Row key={i} title={l} onPress={() => setPick(i)} />)}
      {lines.length ? <><Text style={[T.small, { color: C.inkSoft }]}>{note}</Text><Btn small title={$t('app.components.RajiMarketing.use_words', 'Use these words')} disabled={pick === null || !lines[pick]?.trim()} onPress={() => nav.navigate('RjiAds', { idea: lines[pick as number] })} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></> : null}
      {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}</>}</Card>;
}
