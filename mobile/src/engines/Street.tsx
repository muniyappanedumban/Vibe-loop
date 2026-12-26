// Street problems (features.streetIssues, OFF; owner yes 26 Dec 2026): a broken street light, a hole in the road, rubbish or a water leak, seen by the people of one town. Server: backend/app/street_issues.py.
// The town is the one in the profile, the street is typed. The exact point is asked only for a tap, only where the admin opened places, and it is the place of the problem, not of the person.
import React, { useState } from 'react';
import { Image, Pressable, Share, Text, View } from 'react-native';
import * as Location from 'expo-location';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { call, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { date } from '../lib/locale';
import { pickMedia } from '../lib/media';
import { openMapApp } from '../lib/openMapApp';
import { placeNow } from '../lib/placeNow';
import { askPlace } from '../lib/placePerm';
import { showUrl } from '../lib/showUrl';
import { speakUp } from '../lib/speakUp';
import { uploadMedia } from '../lib/uploads';
import { ago } from '../lib/util';
import { Btn, Card, Field, LoadState, Segmented, Tag } from '../components/UI';
import { Head, line, Note, Page, Sure, useDo, useRead, wrap } from '../ideas/kit';
import { C, R, S, T } from '../theme/tokens';

const K = 'app.engines.Street.';
type Say = 'here' | 'fixed' | 'none';
export type Issue = { id: string; kind: string; kindName: string; words: string; place: string; town: string; photo: string | null; at: number; state: 'wait' | 'open' | 'fixed' | 'no'; here: number; fixed: number; fixedFrom: number; mine: boolean; say: 'here' | 'fixed' | null; note: string | null; lat?: number; lng?: number; already?: boolean };
type Board = { town: string; kinds: { id: string; name: string }[]; review: boolean; point: boolean; items: Issue[] };
export const kindWord = (k: string): string => ({ light: $t(K + 'light', 'Street light'), road: $t(K + 'road', 'Hole in the road'), rubbish: $t(K + 'rubbish', 'Rubbish'), water: $t(K + 'water', 'Water leak'), drain: $t(K + 'drain', 'Open or blocked drain'), tree: $t(K + 'tree', 'Fallen tree or wire'), other: $t(K + 'other', 'Something else') } as Record<string, string>)[k] ?? k;
/** Our own small drawings, one for each kind. */
const ART: Record<string, React.ReactNode> = {
  light: <><Path d="M16 44V12c0-5 4-8 9-8h6" stroke="#545B72" strokeWidth={4} fill="none" strokeLinecap="round" /><Path d="M27 4h12l3 8H24z" fill="#1A2550" /><Path d="M25 14h16l5 20H20z" fill="#FFC53D" opacity={0.35} /><Path d="M28 19l10 10M38 19L28 29" stroke="#C80013" strokeWidth={3} strokeLinecap="round" /></>,
  road: <><Path d="M14 4h20l12 40H2z" fill="#545B72" /><Path d="M24 6v7M24 38v5" stroke="#fff" strokeWidth={3} strokeLinecap="round" /><Path d="M12 25c4-6 20-7 25-1 3 5-3 9-13 9s-16-3-12-8z" fill="#1B1B1F" /><Path d="M14 25c5-4 17-4 21-1" stroke="#8D8D93" strokeWidth={2} fill="none" /></>,
  rubbish: <><Path d="M8 18c6-6 12-4 14 0 2 6 6 8 5 16-1 6-20 7-22 0-1-6 2-10 3-16z" fill="#1A2550" /><Path d="M12 14l3-6 4 6" stroke="#1A2550" strokeWidth={3} fill="none" /><Rect x={28} y={26} width={14} height={14} rx={2} fill="#AD7F58" transform="rotate(12 35 33)" /><Circle cx={33} cy={18} r={4} fill="#F76B15" /><Path d="M4 42h40" stroke="#545B72" strokeWidth={3} strokeLinecap="round" /></>,
  water: <><Path d="M2 14h16v-4h8v4h20v10H26v5h-8v-5H2z" fill="#8D8D93" /><Path d="M22 30c5 6 7 9 7 12a7 7 0 0 1-14 0c0-3 2-6 7-12z" fill="#0090FF" /><Path d="M34 28l3 6M10 28l-3 6" stroke="#0090FF" strokeWidth={3} strokeLinecap="round" /></>,
  drain: <><Rect x={4} y={10} width={40} height={30} rx={5} fill="#545B72" /><Path d="M12 16v18M20 16v18M28 16v18M36 16v18" stroke="#1B1B1F" strokeWidth={4} strokeLinecap="round" /><Path d="M3 42c7-5 14 3 21 0s14 3 21 0" stroke="#0090FF" strokeWidth={3} fill="none" strokeLinecap="round" /></>,
  tree: <><Path d="M4 38L36 20" stroke="#7A4A24" strokeWidth={6} strokeLinecap="round" /><Circle cx={36} cy={16} r={10} fill="#2B8A3E" /><Circle cx={27} cy={13} r={7} fill="#46A758" /><Path d="M2 8c14 8 30 2 44 34" stroke="#1B1B1F" strokeWidth={2} fill="none" /><Path d="M4 43h40" stroke="#545B72" strokeWidth={3} strokeLinecap="round" /></>,
  other: <><Path d="M24 5l21 37H3z" fill="#FFC53D" stroke="#1B1B1F" strokeWidth={2.500} strokeLinejoin="round" /><Path d="M24 18v12M24 36v1" stroke="#1B1B1F" strokeWidth={4} strokeLinecap="round" /></>,
};
export const KindArt = ({ k, size = 40 }: { k: string; size?: number }) => <Svg width={size} height={size} viewBox="0 0 48 48">{ART[k] ?? ART.other}</Svg>;
/** A ready message for the office in charge. The person sends it themselves; LoopVib reports nothing to anybody. */
export const officeWords = (i: Issue): string => [`${kindWord(i.kind)}: ${i.place}, ${i.town}.`, i.words, i.here > 1 ? $t(K + 'o_people', '{n} people of the town see this problem.').replace('{n}', String(i.here)) : '', $t(K + 'o_since', 'Reported on {d}. Please have it repaired.').replace('{d}', date(i.at))].filter(Boolean).join('\n');

const STATE = (i: Issue) => (i.state === 'wait' ? <Tag label={$t(K + 'waits', 'Our staff look at it first')} color={C.warn} bg={C.warnSoft} /> : i.state === 'no' ? <Tag label={$t(K + 'not_shown', 'Not shown to others')} color={C.danger} bg={C.dangerSoft} /> : i.state === 'fixed' ? <Tag label={$t(K + 'repaired', 'Repaired')} /> : null);
function Voices({ i, onSay, busy }: { i: Issue; onSay: (w: Say) => void; busy: boolean }) {
  if (i.state === 'wait' || i.state === 'no') return null; const share = Math.min(1, i.fixed / Math.max(1, i.fixedFrom));
  return <View style={{ gap: S.sm }}><Text style={T.small}>{i.here === 1 ? $t(K + 'one_sees', '1 person sees it') : $t(K + 'n_see', '{n} people see it').replace('{n}', String(i.here))}{i.fixed ? ` · ${$t(K + 'n_fixed', '{n} say it is repaired').replace('{n}', String(i.fixed))}` : ''}</Text>
    {i.fixed && i.state === 'open' ? <View accessible accessibilityLabel={$t(K + 'needs', 'It counts as repaired from {n} people on').replace('{n}', String(i.fixedFrom))} style={{ height: 6, borderRadius: 3, backgroundColor: C.track, overflow: 'hidden' }}><View style={{ width: `${Math.round(share * 100)}%`, height: 6, backgroundColor: C.violet }} /></View> : null}
    <View style={wrap}><Btn small icon={i.say === 'here' ? 'check' : 'eye'} kind={i.say === 'here' ? 'prism' : 'ghost'} title={$t(K + 'here', 'I see it too')} disabled={busy} onPress={() => onSay(i.say === 'here' ? 'none' : 'here')} /><Btn small icon={i.say === 'fixed' ? 'check' : undefined} kind={i.say === 'fixed' ? 'prism' : 'ghost'} title={$t(K + 'fixed', 'It is repaired')} disabled={busy} onPress={() => onSay(i.say === 'fixed' ? 'none' : 'fixed')} /></View></View>;
}
const Photo = ({ uri, h }: { uri: string; h: number }) => <Image source={{ uri: showUrl(uri) ?? undefined }} accessibilityLabel={$t(K + 'photo_of', 'Photo of the problem')} style={{ width: '100%', height: h, borderRadius: R.md, backgroundColor: C.line }} />;
const Top = ({ i }: { i: Issue }) => <View style={line}><KindArt k={i.kind} /><View style={{ flex: 1, minWidth: 0 }}><Text style={T.h3}>{kindWord(i.kind)}</Text><Text style={T.small}>{`${i.place} · ${ago(i.at)}`}</Text></View></View>;

export function StreetIssues({ route, navigation }: any) { const id: string | undefined = route?.params?.id; return id ? <One id={id} navigation={navigation} /> : <List navigation={navigation} />; }

function List({ navigation }: any) {
  const [state, setState] = useState<'open' | 'fixed'>('open'), [form, setForm] = useState(false); const read = useRead<Board>(`/street/issues?state=${state}`), d = read.d; const { run, busy, toast, show } = useDo();
  const say = (i: Issue, what: Say) => run(() => call<Issue>('PUT', `/street/issues/${encodeURIComponent(i.id)}/say`, { what }), undefined, x => { if (d) read.setD({ ...d, items: d.items.map(y => (y.id === x.id ? x : y)).filter(y => y.state !== 'fixed' || state === 'fixed') }); if (x.state === 'fixed') show($t(K + 'now_fixed', 'Repaired. Thank you for telling.')); });
  const done = (x: Issue) => { setForm(false); show(x.already ? $t(K + 'known', 'Somebody reported this already. You are counted with them.') : x.state === 'wait' ? $t(K + 'sent_wait', 'Thank you. Our staff look at it, then your town sees it.') : $t(K + 'sent', 'Your town sees it now.')); void read.load(); };
  return <Page title={$t(K + 'title', 'Street problems')} sub={d?.town} read={read} toast={toast}>{d ? form ? <Form d={d} onDone={done} onNo={() => setForm(false)} /> : <>
    <Btn icon="plus" title={$t(K + 'report', 'Report a problem')} onPress={() => setForm(true)} />
    <Segmented options={[{ key: 'open', label: $t(K + 'open', 'Open') }, { key: 'fixed', label: $t(K + 'repaired', 'Repaired') }]} value={state} onChange={setState} />
    {d.items.length ? d.items.map(i => <Card key={i.id} style={{ gap: S.sm }}><Pressable accessibilityRole="button" accessibilityHint={$t(K + 'more_h', 'Shows everything about it')} onPress={() => navigation.push('StreetIssues', { id: i.id })} style={{ gap: S.sm }}>{i.photo ? <Photo uri={i.photo} h={150} /> : null}<Top i={i} />{i.words ? <Text style={T.body}>{i.words}</Text> : null}{STATE(i)}</Pressable><Voices i={i} busy={busy} onSay={w => say(i, w)} /></Card>)
      : <LoadState empty={state === 'open' ? $t(K + 'none', 'No open problems in your town. Is a light out or a road broken? Be the first to say it.') : $t(K + 'none_fixed', 'Nothing was repaired yet.')} />}</> : null}</Page>;
}

function One({ id, navigation }: { id: string; navigation: any }) {
  const p = `/street/issues/${encodeURIComponent(id)}`, read = useRead<Issue>(p), i = read.d, me = useSession(s => s.activeId); const { run, busy, toast } = useDo(); const [sure, setSure] = useState(false);
  const send = () => { Share.share({ message: officeWords(i!) }).catch(() => {}); };
  return <Page title={i ? kindWord(i.kind) : $t(K + 'title', 'Street problems')} read={read} toast={toast}>{i ? <><Card style={{ gap: S.sm }}>{i.photo ? <Photo uri={i.photo} h={240} /> : null}<Top i={i} />{i.words ? <Text style={T.body}>{i.words}</Text> : null}{STATE(i)}{i.note ? <Note>{i.note}</Note> : null}
      <Voices i={i} busy={busy} onSay={what => run(() => call<Issue>('PUT', `${p}/say`, { what }), undefined, read.setD)} /></Card>
    {i.state === 'open' ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'office', 'Tell the office in charge')}</Head><Note>{$t(K + 'office_w', 'We write the message, you choose where it goes: the town office, your ward member or a group.')}</Note><Text selectable style={[T.body, { backgroundColor: C.violetSoft, borderRadius: R.md, padding: S.sm }]}>{officeWords(i)}</Text><Btn small icon="send" title={$t(K + 'send', 'Send the message')} onPress={send} style={{ alignSelf: 'flex-start' }} /></Card> : null}
    <View style={wrap}>{i.lat != null && i.lng != null ? <Btn small kind="ghost" icon="pin" title={$t(K + 'map', 'Show on the map')} onPress={() => { void openMapApp({ lat: i.lat!, lng: i.lng!, name: kindWord(i.kind) }); }} /> : null}
      {i.mine ? <Btn small kind="ghost" icon="trash" title={$t(K + 'take_back', 'Take it back')} onPress={() => setSure(true)} /> : <Btn small kind="ghost" icon="flag" title={$t(K + 'flag', 'Report this post')} disabled={busy} onPress={() => run(() => speakUp(call, me, { category: 'violation', targetType: 'street', targetId: id, details: `${kindWord(i.kind)}: ${i.words}`.slice(0, 500) }), $t(K + 'flagged', 'Reported. Our team looks at it.'))} />}</View>
    {sure ? <Sure words={$t(K + 'back_q', 'Take your report back? It goes for everybody.')} yes={$t(K + 'take_back', 'Take it back')} busy={busy} onNo={() => setSure(false)} onYes={() => run(() => call('DELETE', p), undefined, () => navigation.goBack())} /> : null}</> : null}</Page>;
}

function Form({ d, onDone, onNo }: { d: Board; onDone: (x: Issue) => void; onNo: () => void }) {
  const { run, busy, toast, show } = useDo(); const [kind, setKind] = useState(''), [place, setPlace] = useState(''), [words, setWords] = useState(''), [photo, setPhoto] = useState<string | null>(null), [pt, setPt] = useState<{ lat: number; lng: number } | null>(null);
  const pick = () => run(async () => { const f = await pickMedia('gallery', 'images'); return f ? (await uploadMedia(f.uri, f.mime, f.name)).url : null; }, undefined, u => { if (u) setPhoto(u); });
  const here = () => run(async () => { const a = await askPlace(Location); return a.granted ? placeNow(Location as any) : null; }, undefined, x => { if (x) setPt({ lat: x.lat, lng: x.lng }); else show($t(K + 'no_place', 'Your place could not be found. The street you typed is enough.'), 'err'); });
  return <View style={{ gap: S.md }}><Card style={{ gap: S.md }}><Head>{$t(K + 'what', 'What is wrong?')}</Head>
      <View style={wrap}>{d.kinds.map(k => <Pressable key={k.id} accessibilityRole="button" accessibilityState={{ selected: kind === k.id }} onPress={() => setKind(k.id)} style={{ width: '30%', flexGrow: 1, minHeight: 92, alignItems: 'center', justifyContent: 'center', gap: 4, padding: S.xs, borderRadius: 16, borderWidth: 2, borderColor: kind === k.id ? C.violet : C.line, backgroundColor: kind === k.id ? C.violetSoft : C.surface }}><KindArt k={k.id} /><Text style={[T.small, { textAlign: 'center', fontWeight: '700', color: C.ink }]}>{kindWord(k.id)}</Text></Pressable>)}</View>
      <Field label={$t(K + 'where', 'Where is it?')} placeholder={$t(K + 'where_p', 'Cherry Road, near the school')} value={place} onChangeText={setPlace} maxLength={100} /><Note>{$t(K + 'where_n', 'A street or a known place, not the home of a person.')}</Note>
      <Field label={$t(K + 'more', 'Anything more?')} placeholder={$t(K + 'more_p', 'Dark since Monday')} value={words} onChangeText={setWords} maxLength={200} multiline />
      {photo ? <Photo uri={photo} h={160} /> : null}
      <View style={wrap}><Btn small kind="ghost" icon="camera" title={photo ? $t(K + 'photo_new', 'Another photo') : $t(K + 'photo', 'Add a photo')} disabled={busy} onPress={pick} />{d.point ? <Btn small kind={pt ? 'prism' : 'ghost'} icon={pt ? 'check' : 'pin'} title={pt ? $t(K + 'point_ok', 'Exact place added') : $t(K + 'point', 'I stand next to it now')} disabled={busy} onPress={pt ? () => setPt(null) : here} /> : null}</View>
      {photo ? <Note>{$t(K + 'photo_n', 'No faces and no number plates, please.')}</Note> : null}
      <View style={wrap}><Btn title={$t(K + 'send_it', 'Send')} disabled={busy || !kind || place.trim().length < 3} onPress={() => run(() => call<Issue>('POST', '/street/issues', { kind, place: place.trim(), words: words.trim(), ...(photo ? { photo } : {}), ...(pt ?? {}) }), undefined, onDone)} /><Btn kind="ghost" title={$t(K + 'no', 'Not now')} onPress={onNo} /></View></Card>{toast}</View>;
}
