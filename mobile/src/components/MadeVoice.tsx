// Words to voice (features.studioVoice, OFF; backend app/studio_voice.py): one of our own voices reads the words, and tells when each sentence is said, for the captions. Always marked as a made voice.
// A machine may put the words into another language, but only into the field, to be read first; a festival's ready words are only ever used in the languages staff approved.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { onLeave, same, scope } from '../lib/accountScope';
import { call } from '../lib/api';
import { LANG_NAMES, t as $t, useSwitch } from '../lib/config';
import { DEVICE } from '../lib/drafts';
import { quietLines, type Line } from '../lib/people';
import { nextAsk, type StudioJob, type ToolInfo, type Tools } from '../lib/studioTools';
import * as E from '../lib/studioEdit';
import { AudioPlayer } from './AudioPlayer';
import { Btn, Card, Chip, Field, ToggleRow } from './UI';
import { C, S, T } from '../theme/tokens';
const K = 'app.components.MadeVoice.', wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
export type Made = { url: string; sec: number; lines: Line[]; view?: string | null };
export type Turn = { who: 0 | 1; text: string };
let kept: ToolInfo | null | undefined; onLeave(() => { kept = undefined; });
/** Our voices, or null where there are none. */
export function useVoices(): ToolInfo | null | undefined {
  const on = useSwitch('studioVoice'), jobs = useSwitch('studioJobs'), [v, setV] = useState(kept);
  useEffect(() => { if (!on || !jobs) return; if (kept !== undefined) { setV(kept); return; } let live = true; const who = scope(); call<Tools>('GET', '/studio/tools').then(r => { if (!same(who)) return; kept = r.tools.tts ?? null; if (live) setV(kept); }, () => { if (live) setV(null); }); return () => { live = false; }; }, [on, jobs]);
  return on && jobs ? v : null;
}

/** turns: two people speak, each in their own voice. onVoice(null): the words changed, so the made voice no longer fits. */
export function MadeVoice({ text, turns, names, made, onVoice, onLang }: { text: string; turns?: Turn[]; names?: string[]; made: Made | null; onVoice: (v: Made | null) => void; /** the language of the chosen voice */ onLang?: (lang: string) => void }) {
  const info = useVoices(), all = info?.voices ?? [], [pick, setPick] = useState<[string, string]>(['', '']), [busy, setBusy] = useState(''), [no, setNo] = useState(''), live = useRef(true), run = useRef(0); useEffect(() => { live.current = true; return () => { live.current = false; run.current++; }; }, []);
  const at = (n: 0 | 1) => all.find(x => x.id === pick[n]) ?? (n && all.length ? all.filter(x => x.lang === at0?.lang)[1] ?? at0 : all[0]), at0 = all.find(x => x.id === pick[0]) ?? all[0], two = !!turns && new Set(turns.map(x => x.who)).size > 1, said = turns ? turns.map(x => x.text).join('\n') : text, key = JSON.stringify([said, at0?.id, two ? at(1)?.id : '', turns?.map(x => x.who)]), was = useRef(key);
  useEffect(() => { if (was.current !== key) { was.current = key; run.current++; setBusy(''); if (made) onVoice(null); } }, [key]);
  useEffect(() => { if (at0) onLang?.(at0.lang); }, [at0?.id]);
  if (info === undefined || (!info && !all.length)) return info === null ? <Text style={T.small}>{$t(K + 'none', 'There is no voice here yet. Captions still work.')}</Text> : null;
  const most = info?.maxLetters ?? 1500, long = said.length > most, empty = !said.trim();
  const make = async () => {
    if (busy || empty || long || !at0) return; const my = ++run.current, on = () => live.current && run.current === my; setNo(''); setBusy($t(K + 'waits', 'Waiting its turn'));
    try {
      let j = await call<StudioJob>('POST', '/studio/jobs', { type: 'tts', ...(turns ? { turns: turns.map(x => ({ voice: (two ? at(x.who) : at0)!.id, text: x.text.slice(0, 600) })) } : { text: text.trim(), lang: at0.id }) });
      for (let n = 0; on() && (j.status === 'queued' || j.status === 'running' || (j.status === 'done' && !j.view && n < 30)); n++) { setBusy(j.status === 'queued' ? $t(K + 'waits', 'Waiting its turn') : $t(K + 'reads', 'Reading it aloud')); await new Promise(q => setTimeout(q, Math.min(6, nextAsk(n)) * 1000)); if (!on()) return; j = await call<StudioJob>('GET', `/studio/jobs/${encodeURIComponent(j.id)}`); }
      if (!on()) return; if (j.status !== 'done' || !j.out || !j.lines?.length) throw new Error(j.error || $t(K + 'fail', 'The voice could not be made. Try again.')); onVoice({ url: j.out, sec: j.sec ?? j.lines[j.lines.length - 1].until, lines: j.lines, view: j.view });
    } catch (e: any) { if (on()) setNo(e?.message || $t(K + 'fail', 'The voice could not be made. Try again.')); } finally { if (on()) setBusy(''); }
  };
  const langs = [...new Set(all.map(x => x.lang))], choose = (n: 0 | 1) => { const now = at(n), l = all.filter(x => x.lang === now?.lang), set = (id: string) => setPick(p => (n ? [p[0], id] : [id, p[1]])); return <View key={n} style={{ gap: 6 }}>{two ? <Text style={T.small}>{$t(K + 'voice_of', 'Voice of {name}').replace('{name}', names?.[n] || String(n + 1))}</Text> : null}
    {langs.length > 1 ? <View accessibilityRole="radiogroup" style={wrap}>{langs.map(x => <Chip key={x} label={LANG_NAMES[x] ?? x} active={now?.lang === x} onPress={() => set(all.find(q => q.lang === x)!.id)} />)}</View> : null}
    {l.length > 1 ? <View accessibilityRole="radiogroup" style={wrap}>{l.map((x, i) => <Chip key={x.id} label={x.name || $t(K + 'voice_n', 'Voice {n}').replace('{n}', String(i + 1))} active={now?.id === x.id} onPress={() => set(x.id)} />)}</View> : null}</View>; };
  return <View style={{ gap: 8 }}>{choose(0)}{two ? choose(1) : null}
    {long ? <Text style={T.small}>{$t(K + 'long', 'Up to {n} letters in one go').replace('{n}', String(most))}</Text> : null}
    {made ? <AudioPlayer url={made.view ?? made.url} title={$t(K + 'made', 'Made voice')} durationSec={made.sec} /> : <Btn small icon="mic" title={busy || $t(K + 'make', 'Make the voice')} disabled={!!busy || empty || long} onPress={() => void make()} style={{ alignSelf: 'flex-start' }} />}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{no}</Text> : null}<Text style={T.small}>{$t(K + 'marked', 'A made voice is always marked in the film and on the post.')}</Text></View>;
}

/** The words in another language, into the field: a festival's ready words only as staff approved them, own words by the machine, to be read first. */
export function OtherLang({ text, ready, onText }: { text: string; ready?: { fest: string; who: string; lang: string } | null; /** who: for whom the ready words are, which may be another one than before */ onText: (t: string, lang: string, who?: string) => void }) {
  const on = useSwitch('translation'), [langs, setLangs] = useState<string[] | null>(null), [busy, setBusy] = useState(false), [note, setNote] = useState(''), [no, setNo] = useState(''), [open, setOpen] = useState(false);
  useEffect(() => { if (!ready) { setLangs(null); return; } let live = true; call<{ langs?: string[] }>('GET', `/me/festivals/words?id=${encodeURIComponent(ready.fest)}`).then(r => live && setLangs(r.langs ?? []), () => live && setLangs([])); return () => { live = false; }; }, [ready?.fest]);
  if (ready ? !(langs ?? []).length : !on) return null;
  const go = async (l: string) => { if (busy) return; setBusy(true); setNo(''); setNote(''); try {
    if (ready) { const r = await call<{ items: { who: string; lang: string; text: string }[] }>('GET', `/me/festivals/words?id=${encodeURIComponent(ready.fest)}&lang=${l}`), x = r.items.find(i => i.who === ready.who) ?? r.items[0]; if (!x) throw new Error($t(K + 'no_words', 'There are no approved words in this language yet.')); onText(x.text, l, x.who); }
    else { const r = await call<{ text: string; source: string }>('POST', '/translate', { text: text.slice(0, 5000), target: l }); if (r.source !== l) { onText(r.text, l); setNote($t(K + 'machine', 'Put into this language by a machine. Read it before you use it.')); } }
  } catch (e: any) { setNo(e?.message || $t(K + 'fail_lang', 'Not done. Try again.')); } finally { setBusy(false); } };
  const list = ready ? langs! : Object.keys(LANG_NAMES).filter(l => /^(en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$/.test(l));
  return <View style={{ gap: 6 }}><Btn small kind="ghost" icon="globe" title={$t(K + 'other', 'In another language')} disabled={!ready && !text.trim()} onPress={() => setOpen(!open)} style={{ alignSelf: 'flex-start' }} />{open ? <View style={wrap}>{list.map(l => <Chip key={l} label={LANG_NAMES[l] ?? l} active={ready?.lang === l} onPress={() => void go(l)} />)}</View> : null}
    {note ? <Text accessibilityLiveRegion="polite" style={T.small}>{note}</Text> : null}{no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{no}</Text> : null}</View>;
}

/** The same film without its captions and its made voice, with these words as its new captions; the voice is made in the new film. */
export function inLang(p: E.Project, text: string, lang: string, who?: string): E.Project {
  const at = Math.min(...E.items(p, 'captions').map(x => x.at), 0.4), tracks = p.tracks.filter(x => x.kind !== 'captions').map(x => (x.kind === 'voice' ? { ...x, items: x.items.filter(i => i.name !== 'Made voice') } : x)), q: E.Project = { ...p, title: `${p.title.slice(0, 100)} · ${LANG_NAMES[lang] ?? lang}`, tracks, ...(p.ready ? { ready: { ...p.ready, lang, ...(who ? { who } : {}) } } : {}) };
  return quietLines(text, Math.max(0, at)).reduce((z, x) => E.addItem(z, 'captions', x), q);
}

/** The editor's card: read these words aloud from here, with captions, or the same film in another language. */
export function VoiceCard({ p, t, all, edit, show }: { p: E.Project; t: number; all: number; edit: (f: (x: E.Project) => E.Project) => void; show: (m: string, k?: any) => void }) {
  const info = useVoices(), nav = useNavigation<any>(), old = useMemo(() => E.items(p, 'captions').map(x => String(x.text)).join('\n'), []), [text, setText] = useState(old.slice(0, 5000)), [made, setMade] = useState<Made | null>(null), [caps, setCaps] = useState(true), [copy, setCopy] = useState<{ text: string; lang: string; who?: string } | null>(null), [busy, setBusy] = useState(false);
  if (!info) return null;
  const put = () => { if (!made) return; edit(q => { let z = E.addItem(q, 'voice', { at: t, until: t + made.sec, src: made.url, name: 'Made voice', gain: 0 }); if (caps) { const first = made.lines.map(x => ({ at: t + x.at, until: t + x.until, text: x.text })); z = E.items(z, 'captions').filter(c => c.at < t + made.sec && c.until > t).reduce((y, c) => E.dropItem(y, 'captions', c.id), z); z = first.reduce((y, x) => E.addItem(y, 'captions', x), z); } return z; }); setMade(null); show($t(K + 'on_film', 'The voice is on the film. Undo takes it off again')); };
  const save = async () => { if (!copy || busy) return; setBusy(true); try { const id = `sp${E.id()}`; await call('PUT', `/me/drafts/${id}`, { kind: 'studio', body: inLang(p, copy.text, copy.lang, copy.who), device: DEVICE }); nav.push('StudioEditor', { id }); } catch (e: any) { show(e?.message ?? '', 'err'); } finally { setBusy(false); } };
  return <Card style={{ gap: S.sm, marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'title', 'Words to voice')}</Text><Field label={$t(K + 'words', 'Words to read aloud')} value={text} onChangeText={setText} multiline maxLength={5000} />
    <MadeVoice text={text} made={made} onVoice={setMade} />{made ? <><ToggleRow label={$t(K + 'caps', 'Captions too')} value={caps} onChange={setCaps} /><Btn small icon="plus" title={$t(K + 'put', 'Put it on the film here')} disabled={t >= all - 0.2} onPress={put} style={{ alignSelf: 'flex-start' }} /></> : null}
    {old ? <View style={{ gap: 6, borderTopWidth: 1, borderTopColor: C.line, paddingTop: S.sm }}><Text style={T.h3}>{$t(K + 'same', 'The same film in another language')}</Text><OtherLang text={old} ready={p.ready} onText={(x, lang, who) => setCopy({ text: x, lang, who })} />{copy ? <><Field label={LANG_NAMES[copy.lang] ?? copy.lang} value={copy.text} editable={!p.ready} onChangeText={v => setCopy({ ...copy, text: v })} multiline maxLength={5000} /><Btn small title={$t(K + 'copy', 'Make a copy with these words')} disabled={busy || !copy.text.trim()} onPress={() => void save()} style={{ alignSelf: 'flex-start' }} /><Text style={T.small}>{$t(K + 'copy_note', 'This film stays as it is. Make the voice in the new one.')}</Text></> : null}</View> : null}</Card>;
}
