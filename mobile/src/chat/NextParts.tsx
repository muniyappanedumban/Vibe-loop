// Next phase (owner yes 21 Dec), vibeloop6: the app side of state_season.py and family_circle.py. Each part shows only when its switch is on;
// the server says nothing while it is off, so nothing here is empty or made up.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { DrawPad, type DrawStroke } from '../components/DrawPad';
import { toMarkup } from './MarkupSheet';
import { MoModal } from '../lib/motion';
import { call } from '../lib/api';
import { flash } from '../lib/flash';
import { goTo } from '../lib/guard';
import { t as $t, useFeature } from '../lib/config';
import { CBtn, CCard, CInput, ct } from './ui';
import { CC } from './theme';
import { date, clockTime } from '../lib/locale';

type Season = { state: string; festivals?: { name: string; date: string; today: boolean }[]; language?: string; exam?: { label: string; until: string } };
const day = (d: string) => date(new Date(d + 'T00:00:00+05:30'), { day: 'numeric', month: 'short' });

/** Hush home: today's festival, the next ones, and the state's exam weeks. */
export function SeasonCard() {
  const f1 = useFeature('festivalCalendar'), f2 = useFeature('examMode'), looks = useFeature('festivalLooks'); const on = f1 || f2; const [s, setS] = useState<Season | null>(null);
  useEffect(() => { if (on) call<Season>('GET', '/me/season').then(setS).catch(() => setS(null)); }, [on]);
  if (!on || !s || (!s.festivals?.length && !s.exam)) return null;
  const now = s.festivals?.find(f => f.today); const next = (s.festivals ?? []).filter(f => !f.today).slice(0, 2);
  const hide = (k: 'noFestivals' | 'noExam') => call<Season>('PUT', '/me/season', { [k]: true }).then(() => call<Season>('GET', '/me/season')).then(setS).catch((e: any) => flash(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err'));
  return <CCard style={{ marginBottom: 12, gap: 6 }}>
    {now && !looks ? <Text style={ct.h3}>{$t('app.chat.NextParts.happy', 'Happy {name}!').replace('{name}', now.name)}</Text> : null}
    {next.length ? <Text style={ct.small}>{$t('app.chat.NextParts.coming', 'Coming up')}: {next.map(f => `${f.name} · ${day(f.date)}`).join('  ·  ')}</Text> : null}
    {s.exam ? <Text style={ct.small}>{$t('app.chat.NextParts.exam', 'Exam weeks in your state until {d}. Good luck!').replace('{d}', day(s.exam.until))}{s.exam.label ? ` (${s.exam.label})` : ''}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {looks ? <CBtn small kind="ghost" title={$t('app.chat.NextParts.choose_look', 'Choose the look')} onPress={() => goTo('FestivalDays')} /> : null}
      {s.festivals?.length ? <CBtn small kind="ghost" title={$t('app.chat.NextParts.no_fest', 'Hide festivals')} onPress={() => hide('noFestivals')} /> : null}
      {s.exam ? <CBtn small kind="ghost" title={$t('app.chat.NextParts.no_exam', 'Not for me')} onPress={() => hide('noExam')} /> : null}
    </View>
  </CCard>;
}

type Board = { on: boolean; quick?: string[]; people: { id: string; at: number; kind: string; note: string }[] };
const QUICK: Record<string, string> = { home: 'Home', school: 'At school', work: 'At work', safe: 'Safe', late: 'Running late' };

/** In a group chat: mark it as family, then one-tap check-ins. */
export function FamilyBoard({ cid, nameOf }: { cid: string; nameOf: (id: string) => string }) {
  const on = useFeature('familyCircle'); const [b, setB] = useState<Board | null>(null); const [err, setErr] = useState('');
  const load = useCallback(() => call<Board>('GET', `/conv/${cid}/family`).then(x => { setB(x); setErr(''); }).catch(() => setB(null)), [cid]);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on || !b) return null;
  const act = (p: Promise<any>) => p.then(load).catch(e => setErr(e?.message ?? $t('app.chat.NextParts.not_saved', 'Not saved. Try again.')));
  if (!b.on) return <CBtn small kind="ghost" title={$t('app.chat.NextParts.mark', 'Mark as family')} onPress={() => act(call('PUT', `/conv/${cid}/family`, { on: true }))} />;
  return <CCard style={{ marginBottom: 12, gap: 8 }}>
    <Text style={ct.h3}>{$t('app.chat.NextParts.family', 'Family check-in')}</Text>
    {b.people.map(p => <Text key={p.id} style={ct.small}>{nameOf(p.id)}: {$t('app.chat.NextParts.q_' + p.kind, QUICK[p.kind] ?? p.kind)}{p.note ? ` · ${p.note}` : ''} · {clockTime(new Date(p.at))}</Text>)}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(b.quick ?? Object.keys(QUICK)).map(k => <CBtn key={k} small title={$t('app.chat.NextParts.q_' + k, QUICK[k] ?? k)} onPress={() => act(call('POST', `/conv/${cid}/family/checkin`, { kind: k }))} />)}</View>
    {err ? <Text style={[ct.small, { color: CC.ink }]} accessibilityLiveRegion="polite">{err}</Text> : null}
  </CCard>;
}

// Next phase 30 (callBoard, OFF): a shared drawing board during an answered two-person call (call_parts.py /calls/{cid}/board).
type Line = { at: number; by: string; color: string; width: number; tool?: string; opacity?: number; points: [number, number][] };
export function CallBoard({ callId }: { callId: string | null }) {
  const on = useFeature('callBoard'); const [open, setOpen] = useState(false); const [lines, setLines] = useState<DrawStroke[]>([]); const [err, setErr] = useState(false);
  const last = React.useRef(0);
  const pull = useCallback(() => { if (!callId) return; call<{ lines: Line[]; cleared: number }>('GET', `/calls/${callId}/board?after=${last.current}`).then(r => {
    const fresh = r.lines.map(x => ({ pts: x.points, color: x.color, width: x.width * 360, opacity: x.opacity } as DrawStroke));
    const wiped = r.cleared > last.current && last.current > 0; if (r.lines.length) last.current = Math.max(last.current, ...r.lines.map(x => x.at)); else if (r.cleared) last.current = Math.max(last.current, r.cleared);
    setLines(s => (wiped ? fresh : fresh.length ? [...s, ...fresh] : s)); setErr(false); }).catch(() => setErr(true)); }, [callId]);
  useEffect(() => { if (!open) return; pull(); const t = setInterval(pull, 2000); return () => clearInterval(t); }, [open, pull]);
  if (!on || !callId) return null;
  const send = (s: DrawStroke[]) => { const clear = s.length < lines.length; const add = clear ? s : s.slice(lines.length); setLines(s);
    call('POST', `/calls/${callId}/board`, { clear, strokes: toMarkup(add).slice(-40) }).then(pull).catch(() => setErr(true)); };
  return <>
    <CBtn small title={$t('app.chat.NextParts.board', 'Board')} onPress={() => setOpen(true)} />
    <MoModal visible={open} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,0.5)' }}><CCard>
        <Text style={ct.h3}>{$t('app.chat.NextParts.board_title', 'Draw together')}</Text>
        {err ? <Text style={[ct.small, { color: CC.ink }]}>{$t('app.chat.NextParts.not_saved', 'Not saved. Try again.')}</Text> : null}
        <DrawPad strokes={lines} onChange={send} />
        <CBtn title={$t('app.chat.NextParts.close', 'Close')} onPress={() => setOpen(false)} />
      </CCard></View>
    </MoModal></>;
}

// vl6 preview idea 11 (callAgenda, OFF): the caller writes up to three points; both people see them on the call screen.
export function CallAgenda({ callId, caller }: { callId: string | null; caller: boolean }) {
  const on = useFeature('callAgenda'); const [pts, setPts] = useState<string[] | null>(null); const [text, setText] = useState(''); const [edit, setEdit] = useState(false); const [err, setErr] = useState(false);
  useEffect(() => { if (!on || !callId) return; const get = () => call<{ points: string[] }>('GET', `/calls/${callId}/agenda`).then(r => setPts(r.points)).catch(() => {}); get(); const t = setInterval(get, 5000); return () => clearInterval(t); }, [on, callId]);
  if (!on || !callId) return null;
  const save = () => call<{ points: string[] }>('PUT', `/calls/${callId}/agenda`, { points: text.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 3) }).then(r => { setPts(r.points); setEdit(false); setErr(false); }).catch(() => setErr(true));
  const white = { color: '#fff' };
  return <View style={{ alignSelf: 'stretch', paddingHorizontal: 16, gap: 4 }}>
    {(pts ?? []).map((p, i) => <Text key={i} style={[ct.small, white]}>• {p}</Text>)}
    {caller && edit ? <><CInput value={text} onChangeText={setText} multiline maxLength={250} placeholder={$t('app.chat.NextParts.agenda_hint', 'Up to 3 points, one per line')} />
      {err ? <Text style={[ct.small, white]}>{$t('app.chat.NextParts.not_saved', 'Not saved. Try again.')}</Text> : null}
      <CBtn small title={$t('app.chat.NextParts.agenda_save', 'Save points')} onPress={save} /></>
      : caller && pts /* read first (asked again every 5 seconds): saving sends all points at once */ ? <CBtn small kind="ghost" title={pts.length ? $t('app.chat.NextParts.agenda_edit', 'Change points') : $t('app.chat.NextParts.agenda_add', 'Add call points')} onPress={() => { setText(pts.join('\n')); setEdit(true); }} /> : null}
  </View>;
}
