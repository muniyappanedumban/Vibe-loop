// RAJI reads a paper (number 12 of the 16, owner 16 Dec; server raji_paper.py; features.rajiPaper OFF). A photo of a bill or a letter: the last day, the amount, and a reminder the person makes.
// The photo is deleted after the reading. The day and the words can be changed before anything is saved; RAJI never pays.
import React, { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { Btn, Chip, Field, Header, Row, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { paperAt, paperDay } from '../lib/rajiTalk';
import { RajiPaperDrafts } from '../components/RajiPaperDrafts';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.RajiPaper.';
type Paper = { kind: string | null; due: string | null; amount: number | null; others: string[]; remind: number | null; say: string; text: string; read: boolean };
export function RajiPaper({ navigation }: any) {
  const on = useConfig(x => ['rji', 'rjiScheduling', 'rajiPaper'].every(k => (x.cfg.features as any)[k] === true)); const [p, setP] = useState<Paper | null>(null), [busy, setBusy] = useState(''), [err, setErr] = useState(''), [all, setAll] = useState(false), [saved, setSaved] = useState<number | null>(null);
  const keepOn = useConfig(x => (x.cfg.features as any).rjiTools === true && (x.cfg.features as any).rajiMeaning === true); const [kept, setKept] = useState(false);
  const [edit, setEdit] = useState(false), [text, setText] = useState(''), [day, setDay] = useState(''), [hour, setHour] = useState('9:00'); const live = useRef(true); useEffect(() => () => { live.current = false; }, []);
  const fill = (x: Paper, at: number | null) => { const d = at ? paperDay(at) : null; setText(x.kind ? (/bill|fee|payment|rent|insurance/i.test(x.kind) ? $t(K + 'pay', 'Pay: {w}') : '{w}').replace('{w}', x.kind) + (x.amount ? `, ${inr(x.amount)}` : '') : ''); setDay(d?.day ?? ''); setHour(d?.hour ?? '9:00'); setEdit(!at); };
  const take = async (from: 'camera' | 'gallery') => { if (busy) return; setErr(''); try {
    const [f] = await pickMany(from, { allow: 'images', max: 1, original: true }); if (!f) return; setBusy($t(K + 'reading', 'RAJI is reading…')); setP(null); setKept(false); setSaved(null); setAll(false);
    const up = await uploadMedia(f.uri, f.mime, f.name); const r = await call<Paper>('POST', '/raji/paper/read', { url: up.url }, 60000); if (!live.current) return; setP(r); if (r.read) fill(r, r.remind); } catch (e: any) { if (live.current) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.')); } finally { if (live.current) setBusy(''); } };
  const at = paperAt(day, hour); const ok = !!text.trim() && at != null && at > Date.now();
  const save = async () => { if (!ok || busy) return; setBusy($t(K + 'saving', 'Saving…')); setErr(''); try { await call('POST', '/raji/paper/remind', { text: text.trim(), at }); if (live.current) setSaved(at); } catch (e: any) { if (live.current) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.')); } finally { if (live.current) setBusy(''); } };
  const keep = async () => { if (!p?.text || busy || kept) return; setBusy($t(K + 'saving', 'Saving…')); setErr(''); try { await call('POST', '/me/notes', { title: (p.kind || $t(K + 'paper', 'Paper')).slice(0, 120), body: p.text.slice(0, 10000) }); if (live.current) setKept(true); } catch (e: any) { if (live.current) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.')); } finally { if (live.current) setBusy(''); } };
  const title = $t(K + 'title', 'Read a paper'); if (!on) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiAi.off', 'RAJI is not available right now.')} of={['rji', 'rjiScheduling', 'rajiPaper']} /></Screen>;
  return <Screen><Header title={title} sub={$t(K + 'sub', 'The photo is deleted after RAJI has read it.')} />
    {!p && !busy ? <Card><Text style={T.body}>{$t(K + 'how', 'Put the paper on a dark table in good light, and take a photo of all of it.')}</Text></Card> : null}
    {p ? <><Card><Text style={T.body} accessibilityLiveRegion="polite">{p.say}</Text>{p.amount ? <Text style={[T.h2, { marginTop: S.sm }]}>{inr(p.amount)}</Text> : null}
      {p.read && saved == null ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{!p.due ? p.others.map(d => <Chip key={d} label={dateTime(new Date(d + 'T09:00:00'), { day: 'numeric', month: 'long' })} onPress={() => { setDay(paperDay(new Date(d + 'T09:00:00').getTime()).day); setEdit(true); }} />) : null}
        {!edit ? <><Btn title={$t(K + 'remind', 'Remind me')} disabled={!ok || !!busy} onPress={save} /><Btn kind="ghost" title={$t(K + 'change', 'Change it')} onPress={() => setEdit(true)} /></> : null}</View> : null}</Card>
      {p.read && edit && saved == null ? <Card><Field label={$t(K + 'what', 'Remind me of')} value={text} onChangeText={setText} maxLength={300} />
        <Field label={$t(K + 'day', 'Day, for example 21/12/2026')} value={day} onChangeText={setDay} maxLength={10} keyboardType="numbers-and-punctuation" /><Field label={$t(K + 'hour', 'Time, for example 9:00')} value={hour} onChangeText={setHour} maxLength={5} keyboardType="numbers-and-punctuation" />
        {at != null && at <= Date.now() ? <Text style={[T.small, { color: C.pink }]}>{$t(K + 'past', 'That time has passed.')}</Text> : null}<Btn title={$t(K + 'save', 'Save the reminder')} disabled={!ok || !!busy} onPress={save} style={{ marginTop: S.sm }} /></Card> : null}
      {saved != null ? <Card><Row icon="check" title={$t(K + 'saved', 'RAJI reminds you')} sub={dateTime(saved)} onPress={() => navigation.navigate('RjiTasks')} /></Card> : null}
      {p.text ? <Card><Row icon="text" title={all ? $t(K + 'hide', 'Hide the words') : $t(K + 'show', 'Show the words on the paper')} onPress={() => setAll(!all)} />{all ? <Text selectable style={[T.small, { marginTop: S.sm }]}>{p.text}</Text> : null}
        {keepOn ? <Row icon={kept ? 'check' : 'bookmark'} title={kept ? $t(K + 'kept', 'Kept in your notes') : $t(K + 'keep', 'Keep the words in my notes')} sub={kept ? $t(K + 'keptfind', 'Ask RAJI tools to find it later, in your own words.') : undefined} onPress={kept ? undefined : keep} /> : null}</Card> : null}
      {p.read ? <RajiPaperDrafts paper={p} navigation={navigation} /> : null}
      <Text style={T.small}>{$t(K + 'check', 'Please check the date and the amount. RAJI never pays a bill by itself.')}</Text></> : null}
    {busy || err ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: S.sm }, err ? { color: C.pink } : null]}>{busy || err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn kind={p ? 'ghost' : undefined} title={p ? $t(K + 'another', 'Another paper') : $t(K + 'take', 'Take a photo')} disabled={!!busy || !online()} onPress={() => take('camera')} /><Btn kind="ghost" title={$t(K + 'choose', 'Choose a photo')} disabled={!!busy || !online()} onPress={() => take('gallery')} /></View>
  </Screen>;
}
