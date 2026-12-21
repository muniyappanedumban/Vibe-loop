// Creator Studio 1.0: ready-made films (features.studioTemplates, OFF; server studio_templates.py). Choose one, put in clips and words, and it opens
// in the ordinary editor, where every part can still be changed. Nothing is made, posted or sent here. Only the ones staff approved are listed.
import { vfs } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { mediaUri } from '../components/AudioPlayer';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { DEVICE } from '../lib/drafts';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { uid } from '../lib/util';
import { enough, move, places, type Card as Tpl, type Put } from '../lib/studioTemplates';

const K = 'app.screens.StudioTemplates.';
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const, gap = { marginBottom: S.md } as const;
const tell = (e: any) => e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.');

/** The film's shape with its words where they will stand: an arrangement, not somebody's video. */
function Look({ x, words, h = 150, widest = 320 }: { x: Tpl; words?: Record<string, string>; h?: number; widest?: number }) {
  const [a, b] = x.shape.split(':').map(Number), w = Math.min(widest, (h * a) / b); h = Math.min(h, (w * b) / a);
  return <View accessible accessibilityLabel={`${x.name}, ${x.shape}`} style={{ width: w, height: h, borderRadius: 12, overflow: 'hidden', backgroundColor: '#22345F', alignItems: 'center' }}>
    <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: h * 0.45, backgroundColor: '#3B2F6B' }} /><View style={{ position: 'absolute', top: h * 0.68 - 13 }}><Icon name="film" size={26} color="rgba(255,255,255,0.35)" /></View>
    {places(x).map(p => <Text key={p.key + p.when} numberOfLines={1} maxFontSizeMultiplier={1} style={{ position: 'absolute', top: p.y * h - 8, maxWidth: w - 8, fontSize: vfs(9) + p.scale * 4, fontWeight: '800', color: p.color }}>{words?.[p.key]?.trim() || p.label}</Text>)}</View>;
}

export function StudioTemplates({ navigation }: any) {
  const on = useConfig(c => { const f = c.cfg.features as any; return f.studioProjects === true && f.studioTemplates === true; }); const account = useSession(s => s.activeId); const { toast, show } = useToast();
  const [list, setList] = useState<Tpl[] | null>(null), [bad, setBad] = useState<string | null>(null), [x, setX] = useState<Tpl | null>(null), [files, setFiles] = useState<Put[]>([]), [words, setWords] = useState<Record<string, string>>({}), [busy, setBusy] = useState<string | null>(null); const here = useRef(true);
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const load = useCallback(() => { setBad(null); call<{ items: Tpl[] }>('GET', '/studio/templates').then(r => here.current && setList(r.items), e => here.current && setBad(tell(e))); }, []);
  useEffect(() => { setList(null); setX(null); setFiles([]); setWords({}); if (on) load(); }, [on, load, account]);
  const title = $t(K + 'title', 'Ready-made films');
  if (!on) return <Screen><Header title={title} /><Text style={T.body}>{$t(K + 'off', 'This part is switched off.')}</Text></Screen>;
  const add = async () => { if (busy || !x) return; const room = x.most - files.length; try {
    const got = await pickMany('gallery', { allow: 'all', max: Math.min(20, room), original: true, maxVideoSec: 7200 }); if (!got.length) return; let no = 0;
    for (const [i, m] of got.entries()) { const say = (n: number) => here.current && setBusy($t(K + 'coming', 'Bringing in {i} of {n} · {p}%').replace('{i}', String(i + 1)).replace('{n}', String(got.length)).replace('{p}', String(Math.round(n * 100)))); say(0);
      try { const u = await uploadMedia(m.uri, m.mime, m.name, say); if (!here.current) return; const k = m.kind === 'image' ? 'image' : 'video'; setFiles(f => [...f, { url: u.url, name: m.name.replace(/\.\w+$/, '').slice(0, 60), kind: k, dur: k === 'image' ? 0 : u.durationSec ?? m.durationSec ?? 0 }]); } catch (e) { no++; if (no === got.length) throw e; } }
    if (no && here.current) show($t(K + 'some', '{n} files could not be brought in').replace('{n}', String(no)), 'err');
  } catch (e) { if (here.current) show(tell(e), 'err'); } finally { if (here.current) setBusy(null); } };
  const make = async () => { if (!x || busy || enough(x, files.length)) return; setBusy($t(K + 'putting', 'Putting it together…')); try {
    const body = await call<object>('POST', `/studio/templates/${encodeURIComponent(x.id)}/film`, { files, words }); const id = uid('sp'); await call('PUT', `/me/drafts/${id}`, { kind: 'studio', body, device: DEVICE });
    if (here.current) navigation.replace('StudioEditor', { id }); } catch (e) { if (here.current) { show(tell(e), 'err'); setBusy(null); } } };
  if (!x) return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} sub={$t(K + 'sub', 'Choose one, add your clips and words. You can change everything afterwards.')} />
    <LoadState loading={!list && !bad} err={bad} onRetry={load} empty={list && !list.length ? $t(K + 'none', 'No ready-made films yet.') : null} />
    <View style={wrap}>{list?.map(t => <Card key={t.id} onPress={() => { setX(t); setFiles([]); setWords({}); }} style={{ ...gap, alignItems: 'center', justifyContent: 'flex-end', flexBasis: 150, flexGrow: 1, maxWidth: 230 }}><Look x={t} widest={118} /><Text style={[T.h3, { marginTop: 8, textAlign: 'center' }]}>{$t(K + 't_' + t.id, t.name)}</Text><Text style={[T.small, { textAlign: 'center' }]}>{takes(t)}</Text></Card>)}</View></Screen>{toast}</View>;
  const lack = enough(x, files.length);
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 't_' + x.id, x.name)} sub={takes(x)} />
    <View style={{ alignItems: 'center', ...gap }}><Look x={x} words={words} h={220} /></View>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'words', 'Your words')}</Text>{x.asks.map(a => <Field key={a.key} label={$t(`${K}a_${x.id}_${a.key}`, a.label)} placeholder={a.hint} value={words[a.key] ?? ''} onChangeText={v => setWords(w => ({ ...w, [a.key]: v }))} maxLength={40} />)}<Text style={T.small}>{$t(K + 'empty', 'What you leave empty is not shown.')}</Text></Card>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'clips', 'Videos and photos')}</Text>{files.map((f, i) => <View key={f.url + i} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>{f.kind === 'image' ? <Image source={{ uri: mediaUri(f.url) }} style={{ width: 44, height: 44, borderRadius: 8 }} /> : <Icon name="film" size={26} color={C.inkSoft} />}<Text style={[T.body, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{i + 1}. {f.name}</Text>
      {i ? <Btn small kind="ghost" title={$t(K + 'up', 'Earlier')} disabled={!!busy} onPress={() => setFiles(a => move(a, i))} /> : null}<Btn small kind="ghost" title={$t(K + 'out', 'Take out')} disabled={!!busy} onPress={() => setFiles(a => a.filter((_, k) => k !== i))} /></View>)}
      {files.length < x.most ? <Row icon="plus" title={$t(K + 'add', 'Add videos or photos')} onPress={busy ? undefined : add} /> : null}</Card>
    {busy || lack ? <Text accessibilityLiveRegion="polite" style={[T.small, gap]}>{busy ?? $t(K + 'more', '{n} more to go').replace('{n}', String(lack))}</Text> : null}
    <View style={wrap}><Btn title={$t(K + 'open', 'Open it in the editor')} disabled={!!busy || !!lack} onPress={make} /><Btn kind="ghost" title={$t(K + 'other', 'Choose another')} disabled={!!busy} onPress={() => setX(null)} /></View>
  </Screen>{toast}</View>;
}
const takes = (t: Tpl) => (t.least === t.most ? $t(K + 'just', '{n} videos or photos').replace('{n}', String(t.least)) : $t(K + 'range', '{a} to {b} videos or photos').replace('{a}', String(t.least)).replace('{b}', String(t.most)));
