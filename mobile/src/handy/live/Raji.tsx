// Help where RAJI talks and asks (owner's yes, 26 Dec 2026; every one OFF): how sure an answer is, its sums worked out a second time, many questions taken one by one,
// something that does not fit what RAJI was told, what can be taken back before a yes, many yes in a row, memories nobody needs any more, and a note for the team.
// All of it is worked out on the phone from what is on the page. Nothing here sends, pays or changes a rule by itself.
import React, { useEffect, useMemo, useState } from 'react';
import { Text, View } from 'react-native';
import { Field } from '../../components/UI';
import { call, online } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { flash } from '../../lib/flash';
import { num } from '../../lib/locale';
import type { Source } from '../../lib/rajiTrust';
import { C, S, T } from '../../theme/tokens';
import { clashes, handNote, privateBits, splitAsk, strength, sumsIn, sureOf, TRUST, yesInRow } from '../lib/core';
import { answeredRaji, handyNum, useHandy, useHandyStore } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', DAY = 86_400_000;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
const failed = (e: any) => flash(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err');

/** Under an answer of RAJI: how sure it is and why, and whether its sums are right. */
export function AnswerMarks({ l, ink, soft }: { l: { text: string; sources?: Source[]; agree?: boolean }; ink: string; soft: string }) {
  const a = useHandy('raji-how-sure-am-i') && !!l.sources?.length, b = useHandy('raji-works-it-out-twice'); const sums = useMemo(() => (b ? sumsIn(l.text) : []), [b, l.text]); if (!a && !sums.length) return null;
  const n = l.sources?.length ?? 0, s = a ? sureOf(l.sources!, l.agree !== false, Date.now()) : null, bad = sums.filter(x => !x.ok);
  const word = !s ? '' : l.agree === false || s.step === 0 ? $t(K + 'sure_0', 'Only a guess') : s.step === 1 ? $t(K + 'sure_1', 'Not very sure') : $t(K + 'sure_2', 'Quite sure');
  const why = !s ? '' : l.agree === false ? $t(K + 'sure_differ', 'the sources do not agree') : fill(n > 1 ? $t(K + 'sure_many', '{n} sources say the same') : $t(K + 'sure_one', 'one source'), { n }) + (s.days === null ? '' : ', ' + (s.days < 1 ? $t(K + 'sure_today', 'from today') : fill($t(K + 'sure_days', 'the newest is {d} days old'), { d: s.days })));
  return <View style={{ marginTop: S.xs }}>{s ? <Text style={[T.small, { color: soft }]}><Text style={{ fontWeight: '700', color: ink }}>{word}</Text>{`: ${why}`}</Text> : null}
    {bad.map(x => <Text key={x.said} accessibilityLiveRegion="polite" style={[T.small, { color: C.pink, fontWeight: '700' }]}>{fill($t(K + 'sum_bad', 'Please check: {x}. Worked out again it is {r}.'), { x: x.said, r: num(x.right, 3) })}</Text>)}
    {sums.length && !bad.length ? <Text style={[T.small, { color: soft }]}>{$t(K + 'sum_ok', 'Sums worked out twice: right')}</Text> : null}</View>;
}

type Kept = { id: string; text: string; at?: number; used?: number; usedAt?: number; editedAt?: number };
/** Over the field where RAJI is asked. `memory`: false in a chat that does not use what RAJI remembers. */
export function AskHelp({ text, busy, memory, onParts, navigation }: { text: string; busy: boolean; memory: boolean; onParts: (q: string[]) => void; navigation: any }) {
  const one = useHandy('raji-one-at-a-time'), told = useHandy('raji-you-said-before') && memory, begun = told && text.trim().length > 3; const [kept, setKept] = useState<Kept[] | null>(null), [fine, setFine] = useState<string[]>([]), [x, setX] = useState('');
  useEffect(() => { const h = setTimeout(() => setX(text.trim()), 500); return () => clearTimeout(h); }, [text]);      // while somebody types, nothing jumps
  useEffect(() => { if (!begun || kept || !online()) return; let live = true; call<{ items: Kept[] }>('GET', '/rji/memory').then(r => { if (live) setKept(r.items ?? []); }).catch(() => { if (live) setKept([]); }); return () => { live = false; }; }, [begun, kept]);
  if (busy || x.length < 8) return null; const hit = told ? kept?.find(m => !fine.includes(m.id) && clashes(m.text, x)) : undefined;
  if (hit) return <Strip key={hit.id} id="raji-you-said-before" icon="bookmark" navigation={navigation} big={fill($t(K + 'told', 'You told RAJI: “{x}”'), { x: hit.text.slice(0, 120) })} sub={$t(K + 'told_words', 'What you write now does not fit. Is it still right?')}
    acts={[{ label: $t(K + 'still_right', 'It is still right'), on: () => setFine(q => [...q, hit.id]) }, { label: $t(K + 'change_it', 'Change it'), on: () => navigation.navigate('RjiPanel', { tab: 'memory' }) }]} />;
  const q = one ? splitAsk(x) : []; if (q.length < 2 || q.length > 5) return null;
  return <Strip key="parts" id="raji-one-at-a-time" navigation={navigation} big={fill($t(K + 'parts', '{n} questions in one'), { n: q.length })} sub={$t(K + 'parts_words', 'RAJI can answer them one after the other. Each one counts as a message.')} acts={[{ label: $t(K + 'parts_go', 'One at a time'), main: true, on: () => onParts(q.map(y => y[0].toUpperCase() + y.slice(1))) }]} />;
}

/** Before a yes in RAJI's inbox: can it be taken back? */
export function UndoLine({ it, ink, soft }: { it: { kind: string; costPaise?: number }; ink: string; soft: string }) {
  if (!useHandy('raji-can-i-undo-it')) return null;
  const [a, b] = (it.costPaise ?? 0) > 0 ? [$t(K + 'undo_no', 'No'), $t(K + 'undo_pay', 'Money comes back only as a refund.')] : it.kind === 'dm' || it.kind === 'lead' ? [$t(K + 'undo_while', 'Yes, for a while'), $t(K + 'undo_msg', 'You can delete it for everybody. They may have read it.')]
    : it.kind === 'comment' ? [$t(K + 'undo_yes', 'Yes'), $t(K + 'undo_comment', 'You can delete your comment. Some may have read it.')] : [$t(K + 'undo_unknown', 'Not known'), $t(K + 'undo_read', 'Read it once more before you say yes.')];
  return <View accessible style={{ flexDirection: 'row', gap: S.sm, marginTop: S.xs }}><Text style={[T.small, { color: soft, width: 110 }]}>{$t(K + 'undo', 'Can I undo it?')}</Text><Text style={[T.small, { color: ink, flex: 1 }]}>{`${a}. ${b}`}</Text></View>;
}

/** Over RAJI's inbox: after so many yes in a row without a change it shows the way to the person's own rules; after a no it offers to be asked first again. */
export function TrustStep({ navigation }: { navigation: any }) {
  const on = useHandy('raji-trust-steps'), yes = useHandyStore(s => s.yes), need = handyNum('raji-trust-steps', TRUST); const [auto, setAuto] = useState(false);
  useEffect(() => { if (!on || !online()) return; let live = true; call<{ approval?: string }>('GET', '/rji/settings').then(s => { if (live) setAuto(s.approval === 'auto'); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on) return null; const kinds = ['dm', 'comment'] as const, no = auto ? kinds.find(k => yes[k]?.endsWith('n')) : undefined, k = kinds.find(x => yesInRow([...(yes[x] ?? '')]) >= need);
  if (no) return <Strip key={'no' + no} id="raji-trust-steps" icon="shield" navigation={navigation} big={$t(K + 'trust_no', 'You said no')} sub={$t(K + 'trust_no_words', 'RAJI may send some replies by itself now. Shall it ask you first again?')} onClose={() => answeredRaji(no, null)}
    acts={[{ label: $t(K + 'trust_first', 'Ask me first'), main: true, on: () => call('PUT', '/rji/settings', { approval: 'approve' }).then(() => { answeredRaji(no, null); setAuto(false); flash($t(K + 'quiet_done', 'Saved')); }, failed) }, { label: $t(K + 'trust_leave', 'Leave it'), on: () => answeredRaji(no, null) }]} />;
  if (!k) return null;
  return <Strip key={k} id="raji-trust-steps" icon="check" navigation={navigation} big={fill($t(K + 'trust', '{n} times yes in a row'), { n: yesInRow([...(yes[k] ?? '')]) })} sub={k === 'dm' ? $t(K + 'trust_dm', 'In your rules you can let RAJI send replies in chats without asking. Only this one job, never money, and you can take it back.') : $t(K + 'trust_comment', 'In your rules you can let RAJI answer comments without asking. Only this one job, never money, and you can take it back.')} onClose={() => answeredRaji(k, null)}
    acts={[{ label: $t(K + 'trust_rules', 'Open my rules'), main: true, on: () => { answeredRaji(k, null); navigation.navigate('RjiRules'); } }, { label: $t(K + 'trust_ask', 'Keep asking me'), on: () => answeredRaji(k, null) }]} />;
}

/** On the memory page: something RAJI was told long ago and that nobody needed since. Keeping it counts as a use, so it lasts longer. */
export function FadingMemory({ items, onKeep, onForget }: { items: Kept[]; onKeep: (m: any) => unknown; onForget: (m: any) => unknown }) {
  const on = useHandy('raji-memory-that-fades'); const days = (m: Kept) => (Date.now() - Math.max(m.usedAt ?? 0, m.editedAt ?? 0, m.at ?? Date.now())) / DAY;
  const m = on ? items.filter(x => strength(days(x), x.used ?? 0) < 0.2).sort((a, b) => days(b) - days(a))[0] : undefined; if (!m) return null;
  return <Strip key={m.id} id="raji-memory-that-fades" icon="clock" big={$t(K + 'fade', 'Should RAJI forget this?')} sub={fill($t(K + 'fade_words', '“{x}” You told it {d} days ago.'), { x: m.text.slice(0, 140), d: Math.floor((Date.now() - (m.at ?? Date.now())) / DAY) })}
    acts={[{ label: $t(K + 'fade_keep', 'Keep it'), main: true, on: () => onKeep(m) }, { label: $t(K + 'fade_forget', 'Forget it'), on: () => onForget(m) }]} />;
}

/** Before a question goes to a person of the team: what was tried and what is wanted, so nobody has to tell it twice. The person reads the note first; it goes only with their own tap on Send. */
export function HandNote({ problem, onNote }: { problem: string; onNote: (x: string) => void }) {
  const on = useHandy('raji-handover-note'); const [tried, setTried] = useState(''), [want, setWant] = useState(''); const no = privateBits(`${tried} ${want}`), x = on && !no.length && (tried.trim() || want.trim()) ? handNote(problem, tried, want) : ''; useEffect(() => { onNote(x); }, [x]); if (!on) return null;
  return <View style={{ gap: S.xs }}><Field label={$t(K + 'hand_tried', 'What did you already try?')} value={tried} onChangeText={setTried} maxLength={300} multiline /><Field label={$t(K + 'hand_want', 'What do you want?')} value={want} onChangeText={setWant} maxLength={300} multiline />
    {no.length ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.pink, fontWeight: '700' }]}>{$t(K + 'hand_first', 'Take out codes, passwords, account numbers and addresses first. Until then this note does not go along.')}</Text> : x ? <Text style={T.small}>{$t(K + 'hand_ready', 'Our team gets this:') + '\n' + x}</Text> : null}</View>;
}
