// RAJI pictures from words (owner, 16 Dec; server rji_pictures.py; features.rajiPictures and rajiPictureClips, OFF). People see this page and its
// door only while our own picture server works. Every picture is looked at by our team first; it carries "Made with RAJI".
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Platform, ScrollView, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { saveFile } from '../lib/savePng';
import { Btn, Chip, Field, Header, LoadError, Row, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';

type Pic = { id: string; words: string; shape: 'square' | 'wide' | 'tall'; at: number; status: 'queued' | 'running' | 'checking' | 'done' | 'failed' | 'hidden'; why: string | null; url: string | null };
type Mine = { left: number; perDay: number; people: boolean; clips: boolean; items: Pic[] };
const RATIO = { square: 1, wide: 1.5, tall: 0.667 } as const;
const useOn = () => useConfig(x => ['rji', 'rjiStudio', 'rajiPictures'].every(k => (x.cfg.features as any)[k] === true));

export function RajiPictures({ navigation }: any) {
  const on = useOn(), [d, setD] = useState<Mine | null>(null), [shut, setShut] = useState(false), [words, setWords] = useState(''), [shape, setShape] = useState<Pic['shape']>('square'), [busy, setBusy] = useState(false), [err, setErr] = useState(''), [sure, setSure] = useState('');
  const live = useRef(true); useEffect(() => () => { live.current = false; }, []);
  const load = useCallback(() => call<Mine>('GET', '/raji/pictures').then(r => { if (live.current) { setD(r); setShut(false); } }).catch(e => { if (live.current) { if (e?.status === 404) setShut(true); else setErr(e?.message ?? ''); } }), []);
  useEffect(() => { if (on) void load(); }, [on, load]);
  const waiting = !!d?.items.some(p => ['queued', 'running', 'checking'].includes(p.status)); useEffect(() => { if (!waiting) return; const t = setInterval(() => void load(), 20000); return () => clearInterval(t); }, [waiting, load]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); setErr(''); try { await f(); await load(); } catch (e: any) { if (live.current) setErr(e?.message ?? $t('app.screens.RajiPictures.failed', 'Not done. Please try again.')); } finally { if (live.current) setBusy(false); } };
  const make = () => run(async () => { await call('POST', '/raji/pictures', { words: words.trim(), shape }); if (live.current) setWords(''); });
  const save = (p: Pic) => run(async () => { const r = await call<{ jpg: string }>('GET', `/raji/pictures/${p.id}/image`); await saveFile(r.jpg, 'raji-picture', 'jpg', 'image/jpeg'); });
  const clip = (p: Pic) => run(async () => { const r = await call<{ mp4: string }>('POST', `/raji/pictures/${p.id}/clip`, { sec: 6 }, 120000); await saveFile(r.mp4, 'raji-video', 'mp4', 'video/mp4'); });
  const title = $t('app.screens.RajiPictures.title', 'Pictures from words');
  if (!on || shut) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RajiPictures.off', 'Pictures are not available right now.')} of={['rji', 'rjiStudio', 'rajiPictures']} /></Screen>;
  const say: Record<Pic['status'], string> = { queued: $t('app.screens.RajiPictures.queued', 'In the queue'), running: $t('app.screens.RajiPictures.running', 'RAJI is drawing it'), checking: $t('app.screens.RajiPictures.checking', 'Our team is looking at it first'), done: $t('app.screens.RajiPictures.done', 'Ready'), failed: $t('app.screens.RajiPictures.notmade', 'Not made'), hidden: $t('app.screens.RajiPictures.hidden', 'Not shown') };
  return <Screen><Header title={title} sub={$t('app.screens.RajiPictures.sub', 'Write it in your own words. RAJI draws it.')} />
    <Card><Field label={$t('app.screens.RajiPictures.words', 'What do you want to see?')} placeholder={$t('app.screens.RajiPictures.example', 'A red kite over green hills, morning light')} value={words} onChangeText={setWords} multiline maxLength={300} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{([['square', $t('app.screens.RajiPictures.square', 'Square')], ['tall', $t('app.screens.RajiPictures.tall', 'Tall')], ['wide', $t('app.screens.RajiPictures.wide', 'Wide')]] as const).map(([k, n]) => <Chip key={k} label={n} active={shape === k} onPress={() => setShape(k)} />)}</View>
      <Text style={[T.small, { marginBottom: S.sm }]}>{d?.people ? $t('app.screens.RajiPictures.rules_people', 'English words. No real people, no children. Our team looks at every picture before you see it.') : $t('app.screens.RajiPictures.rules', 'English words. Things, places, animals and patterns, not people. Our team looks at every picture before you see it.')}</Text>
      <Btn title={$t('app.screens.RajiPictures.make', 'Make the picture')} disabled={busy || !online() || words.trim().length < 5 || !d || d.left <= 0} onPress={make} />
      {d ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.RajiPictures.left', '{n} left for now').replace('{n}', String(d.left))}</Text> : null}</Card>
    <RajiSeries navigation={navigation} />
    {err && !d ? <LoadError msg={err} onRetry={() => { setErr(''); void load(); }} style={{ marginVertical: S.sm }} /> : err ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.pink, marginVertical: S.sm }]}>{err}</Text> : null}
    {d?.items.map(p => <Card key={p.id}>
      {p.url ? <Image source={{ uri: mediaUri(p.url) ?? undefined }} accessibilityLabel={`${$t('app.screens.RajiPictures.alt', 'Picture made by RAJI:')} ${p.words}`} style={{ width: '100%', maxWidth: 520, aspectRatio: RATIO[p.shape], borderRadius: 12, marginBottom: S.sm }} resizeMode="cover" /> : null}
      <Text style={T.body}>{p.words}</Text><Text style={T.small}>{p.why || say[p.status]}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {p.url ? <><Btn small title={$t('app.screens.RajiPictures.post', 'Use in a post')} disabled={busy} onPress={() => navigation.navigate('NewPost', { mediaUrl: p.url, aiMade: true })} /><Btn small kind="ghost" title={$t('app.screens.RajiPictures.save', 'Save')} disabled={busy} onPress={() => save(p)} />
          {d.clips ? <Btn small kind="ghost" title={$t('app.screens.RajiPictures.clip', 'Save as a short video')} disabled={busy} onPress={() => clip(p)} /> : null}</> : null}
        {sure === p.id ? <><Btn small kind="danger" title={$t('app.screens.RajiPictures.yes', 'Yes, delete it')} disabled={busy} onPress={() => run(() => call('DELETE', `/raji/pictures/${p.id}`))} /><Btn small kind="ghost" title={$t('app.screens.RajiPictures.keep', 'Keep it')} onPress={() => setSure('')} /></> : p.status !== 'running' ? <Btn small kind="ghost" title={$t('app.screens.RajiPictures.delete', 'Delete')} disabled={busy} onPress={() => setSure(p.id)} /> : null}</View></Card>)}
  </Screen>;
}

// ---------------------------------------------------------------- series posts (owner 28 Dec; server rji_series.py; features.rajiSeries, OFF)
type Series = { id: string; pack: string; words: string; title: string; caption: string; at: number; status: Pic['status']; say: string; why: string | null; cards: string[]; made: number; of: number };
type SeriesMine = { left: number; perDay: number; maxCards: number; clips: boolean; packs: { key: string; name: string; cards: number }[]; items: Series[] };
const SK = 'app.screens.RajiSeries.';

/** Ask RAJI for a series like "7 days, 7 juices": a topic, the person's own words, the cards drawn on our server, then Create as a carousel, a story or a short video. */
export function RajiSeries({ navigation }: any) {
  const on = useConfig(x => ['rji', 'rjiStudio', 'rajiPictures', 'rajiSeries'].every(k => (x.cfg.features as any)[k] === true));
  const [d, setD] = useState<SeriesMine | null>(null), [shut, setShut] = useState(false), [pack, setPack] = useState(''), [words, setWords] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState(''), [sure, setSure] = useState('');
  const live = useRef(true); useEffect(() => () => { live.current = false; }, []);
  const load = useCallback(() => call<SeriesMine>('GET', '/raji/series').then(r => { if (live.current) { setD(r); setShut(false); setPack(p => p || r.packs[0]?.key || ''); } }).catch(e => { if (live.current) { if (e?.status === 404) setShut(true); else setErr(e?.message ?? ''); } }), []);
  useEffect(() => { if (on) void load(); }, [on, load]);
  const waiting = !!d?.items.some(p => ['queued', 'running', 'checking'].includes(p.status)); useEffect(() => { if (!waiting) return; const t = setInterval(() => void load(), 20000); return () => clearInterval(t); }, [waiting, load]);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); setErr(''); try { await f(); await load(); } catch (e: any) { if (live.current) setErr(e?.message ?? $t(SK + 'failed', 'Not done. Please try again.')); } finally { if (live.current) setBusy(false); } };
  const make = () => run(async () => { await call('POST', '/raji/series', { pack, words: words.trim() }); if (live.current) setWords(''); });
  const post = (s: Series, mode: 'post' | 'story') => navigation.navigate('NewPost', mode === 'story' ? { mediaUrls: [s.cards[0]], mode: 'story', aiMade: true } : { mediaUrls: s.cards, text: s.caption, aiMade: true });
  const video = (s: Series) => run(async () => {
    const v = await call<{ mp4: string; seconds: number }>('POST', `/raji/series/${s.id}/video`, { secEach: 4 }, 180000);
    if (Platform.OS === 'web') { await saveFile(v.mp4, 'raji-series', 'mp4', 'video/mp4'); return; }
    const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `raji-series-${Date.now()}.mp4`); await f.write(v.mp4.replace(/\s/g, ''), { encoding: 'base64' });
    navigation.navigate('NewPost', { captured: [{ uri: f.uri as string, mime: 'video/mp4', kind: 'video', name: 'raji-series.mp4', durationSec: v.seconds, width: 1080, height: 1080 }], text: s.caption, aiMade: true });
  });
  if (!on || shut) return null;
  const say: Record<Pic['status'], string> = { queued: $t(SK + 'queued', 'In the queue'), running: $t(SK + 'running', 'RAJI is drawing the cards'), checking: $t(SK + 'checking', 'Our team is looking at the cards first'), done: $t(SK + 'done', 'Ready to post'), failed: $t(SK + 'failed_s', 'Not made'), hidden: $t(SK + 'hidden', 'Not shown') };
  return <>
    <Card><Text style={[T.body, { fontWeight: '700', marginBottom: S.xs }]}>{$t(SK + 'title', 'A series of posts')}</Text>
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t(SK + 'sub', 'Like “7 days, 7 juices”: say the topic and what goes in. RAJI plans the cards, draws them and writes the caption. You post them.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{(d?.packs ?? []).map(p => <Chip key={p.key} label={p.name} active={pack === p.key} onPress={() => setPack(p.key)} />)}</View>
      <Field label={$t(SK + 'words', 'What is the series about?')} placeholder={$t(SK + 'example', 'Seven morning juices: carrot and ginger, beetroot, amla, cucumber and mint, orange, watermelon, tomato')} value={words} onChangeText={setWords} multiline maxLength={300} />
      <Btn title={$t(SK + 'make', 'Make the series')} disabled={busy || !online() || !pack || words.trim().length < 5 || !d || d.left <= 0} onPress={make} />
      {d ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(SK + 'left', '{n} series left today').replace('{n}', String(d.left))}</Text> : null}
      {err ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>
    {d?.items.map(s => <Card key={s.id}>
      <Text style={[T.body, { fontWeight: '700' }]}>{s.title}</Text><Text style={T.small}>{s.why || (s.status === 'running' ? `${say.running} (${s.made}/${s.of})` : say[s.status])}</Text>
      {s.cards.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: S.sm }}>{s.cards.map((u, i) => <Image key={u} source={{ uri: mediaUri(u) ?? undefined }} accessibilityLabel={`${$t(SK + 'card', 'Card')} ${i + 1}: ${s.title}`} style={{ width: 160, height: 160, borderRadius: 12, marginRight: S.sm }} />)}</ScrollView> : null}
      {s.cards.length ? <Text style={[T.small, { marginBottom: S.sm }]}>{s.caption}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {s.cards.length ? <><Btn small title={$t(SK + 'post', 'Post the cards')} disabled={busy} onPress={() => post(s, 'post')} /><Btn small kind="ghost" title={$t(SK + 'story', 'As a story')} disabled={busy} onPress={() => post(s, 'story')} />
          {d.clips ? <Btn small kind="ghost" title={$t(SK + 'video', 'As a short video')} disabled={busy} onPress={() => video(s)} /> : null}</> : null}
        {sure === s.id ? <><Btn small kind="danger" title={$t(SK + 'yes', 'Yes, delete it')} disabled={busy} onPress={() => run(() => call('DELETE', `/raji/series/${s.id}`))} /><Btn small kind="ghost" title={$t(SK + 'keep', 'Keep it')} onPress={() => setSure('')} /></>
          : <Btn small kind="ghost" title={$t(SK + 'delete', 'Delete')} disabled={busy} onPress={() => setSure(s.id)} />}
      </View></Card>)}
  </>;
}

/** The door: shown only when the server says this person can make pictures now. */
export function RajiPicturesEntry({ navigation }: any) {
  const on = useOn(), [ok, setOk] = useState(false); useEffect(() => { let live = true; if (on) call('GET', '/raji/pictures').then(() => { if (live) setOk(true); }).catch(() => { if (live) setOk(false); }); else setOk(false); return () => { live = false; }; }, [on]);
  return ok ? <Row title={$t('app.screens.RajiPictures.title', 'Pictures from words')} sub={$t('app.screens.RajiPictures.sub', 'Write it in your own words. RAJI draws it.')} onPress={() => navigation.navigate('RajiPictures')} /> : null;
}
