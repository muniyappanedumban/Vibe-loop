// Study cards to share (features.deckShare with flashcards, OFF; owner yes 26 Dec 2026). One subject gets a name and goes to a friend, a class or everybody; whoever takes the cards learns them
// in their own study cards, at their own pace. Server: backend/app/deck_share.py. How well somebody knows a card stays private, as before.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Pressable, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, G, Path, Rect } from 'react-native-svg';
import { call, online, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { openRoute } from '../lib/guard';
import { useReduceMotion } from '../lib/motion';
import { speakUp } from '../lib/speakUp';
import { CC } from '../chat/theme';
import { chat } from '../chat/useChat';
import { Btn, Card, Chip, Field, LoadState, Segmented, Tag, ToggleRow } from '../components/UI';
import { withVault } from '../components/VaultGate';
import { Head, line, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from '../ideas/kit';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { deckToken } from './core';
import { SendTo } from './SendTo';

const K = 'app.engines.Decks.';
type By = (NonNullable<Who> & { teacherChecked?: boolean }) | null;
type Deck = { id: string; title: string; subject: string; n: number; got: number; at: number; public: boolean; by: By; mine: boolean; state: 'open' | 'wait' | 'off'; note: string | null; look?: { front: string; back: string }[]; have?: number };
type Mine = { items: Deck[]; subjects: { name: string; n: number }[]; most: number; open: boolean; waits: boolean };
const cardsOf = (n: number) => (n === 1 ? $t(K + 'one_card', '1 card') : $t(K + 'cards', '{n} cards').replace('{n}', String(n)));

// ---------------------------------------------------------------- the picture of a set: three cards in a fan, with a sign of its own for each name
const INKS: [string, string, string][] = [['#6A4DFF', '#B7A8FF', '#E5DFFF'], ['#C2410C', '#FDBA74', '#FFEAD5'], ['#0F766E', '#5EC6BA', '#D3F3EF'], ['#BE185D', '#F39AC0', '#FFE0EE'], ['#1D4ED8', '#8FB2FF', '#DDE8FF'], ['#4D7C0F', '#B5D66B', '#EBF7D0']];
const SIGNS = ['M50 20a21 21 0 0 0-12 38c3 3 4 6 4 9h16c0-3 1-6 4-9a21 21 0 0 0-12-38zM43 74h14M45 81h10', 'M50 16l9.500 20.500 22.500 2.600-16.700 15.200 4.500 22.200L50 65.500l-19.800 11 4.500-22.200L18 39.100l22.500-2.600z', 'M22 30c10-6 20-5 28 2 8-7 18-8 28-2v42c-10-6-20-5-28 2-8-7-18-8-28-2zM50 32v42', 'M50 82V46M50 56C50 38 36 28 20 28c0 18 12 28 30 28zM50 48c0-14 12-24 30-24 0 16-12 24-30 24z', 'M50 18a32 32 0 1 0 .1 0zM18 50h64M50 18c-14 18-14 46 0 64M50 18c14 18 14 46 0 64', 'M26 74l12-34 14 14 22-30M26 74h48'];
const numberOf = (s: string) => { let h = 7; for (const c of s) h = (h * 31 + c.codePointAt(0)!) >>> 0; return h; };
export function DeckArt({ name, size }: { name: string; size: number }) {
  const h = numberOf(name), [deep, mid, soft] = INKS[h % INKS.length], sign = SIGNS[Math.floor(h / 7) % SIGNS.length];
  return <Svg width={size} height={size} viewBox="0 0 120 120"><Rect x={26} y={18} width={62} height={84} rx={12} fill={soft} stroke={mid} strokeWidth={2} transform="rotate(-15 57 60)" /><Rect x={30} y={18} width={62} height={84} rx={12} fill={mid} transform="rotate(-3 61 60)" />
    <G transform="rotate(9 64 60)"><Rect x={32} y={18} width={64} height={86} rx={12} fill={deep} /><Rect x={37} y={23} width={54} height={76} rx={8} fill="none" stroke="#fff" strokeOpacity={0.35} strokeWidth={2} /><Circle cx={64} cy={61} r={25} fill="#fff" fillOpacity={0.16} /><G transform="translate(39.500 36.500) scale(.49)"><Path d={sign} fill="none" stroke="#fff" strokeWidth={6.500} strokeLinecap="round" strokeLinejoin="round" /></G></G></Svg>;
}
/** One card that turns round when it is tapped: the question, then the answer. */
export function FlipCard({ front, back, name, width }: { front: string; back: string; name: string; width: number }) {
  const rm = useReduceMotion(), v = useRef(new Animated.Value(0)).current; const [turned, setTurned] = useState(false); const [deep, , soft] = INKS[numberOf(name) % INKS.length];
  useEffect(() => { setTurned(false); v.setValue(0); }, [front, v]);
  const flip = () => { const to = turned ? 0 : 1; setTurned(!turned); if (rm) v.setValue(to); else Animated.timing(v, { toValue: to, duration: DUR.gentle, easing: EASE.inOut, useNativeDriver: true }).start(); };
  const side = (from: string, to: string) => ({ position: 'absolute' as const, left: 0, top: 0, right: 0, bottom: 0, borderRadius: 24, padding: S.lg, alignItems: 'center' as const, justifyContent: 'center' as const, gap: S.sm, backfaceVisibility: 'hidden' as const, transform: [{ perspective: 900 }, { rotateY: v.interpolate({ inputRange: [0, 1], outputRange: [from, to] }) }] });
  const words = (t: string, ink: string) => <Text adjustsFontSizeToFit minimumFontScale={0.6} numberOfLines={7} style={{ color: ink, fontSize: vfs(t.length > 90 ? 17 : 22), fontWeight: '800', textAlign: 'center' }}>{t}</Text>;
  return <Pressable accessibilityRole="button" accessibilityLabel={turned ? back : front} accessibilityHint={turned ? $t(K + 'see_q', 'Tap to see the question') : $t(K + 'see_a', 'Tap to see the answer')} onPress={flip} style={{ alignSelf: 'center', width, height: Math.round(width * 0.62) }}>
    <Animated.View style={[side('0deg', '180deg'), { backgroundColor: deep }]}>{words(front, '#fff')}<Text style={{ color: '#fff', opacity: 0.85, fontSize: vfs(13) }}>{$t(K + 'see_a', 'Tap to see the answer')}</Text></Animated.View>
    <Animated.View style={[side('180deg', '360deg'), { backgroundColor: soft, borderWidth: 2, borderColor: deep }]}>{words(back, C.night)}</Animated.View></Pressable>;
}

// ---------------------------------------------------------------- in a chat
const known = new Map<string, Promise<Deck>>();
const deckOf = (id: string, me: string): Promise<Deck> => { const k = `${me}|${id}`; let p = known.get(k); if (!p) { p = call<Deck>('GET', `/decks/${encodeURIComponent(id)}`); p.catch(() => known.delete(k)); if (known.size > 60) known.delete(known.keys().next().value!); known.set(k, p); } return p; };
export function DeckChatCard({ id, me }: { id: string; me: boolean }) {
  const who = useSession(s => s.activeId) ?? '', [d, setD] = useState<Deck | null | 'gone'>(null), ink = me ? '#fff' : CC.ink;
  useEffect(() => { let live = true; if (online()) deckOf(id, who).then(x => { if (live) setD(x); }).catch(() => { if (live) setD('gone'); }); return () => { live = false; }; }, [id, who]);
  if (d === 'gone') return <Text style={{ color: ink, fontWeight: '700' }}>{$t(K + 'gone', 'These study cards are not here any more')}</Text>;
  return <Pressable accessibilityRole="button" accessibilityLabel={d ? `${$t(K + 'a_deck', 'Study cards')}: ${d.title}, ${cardsOf(d.n)}` : $t(K + 'a_deck', 'Study cards')} onPress={() => openRoute('StudyDecks', { id })} style={{ minWidth: 212, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
    <DeckArt name={d?.title ?? ''} size={76} /><View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={2} style={{ fontWeight: '800', fontSize: vfs(16), color: ink }}>{d?.title ?? $t(K + 'a_deck', 'Study cards')}</Text>{d ? <Text style={{ fontSize: vfs(13), color: ink }}>{cardsOf(d.n)}</Text> : null}
      <Text style={{ fontWeight: '700', fontSize: vfs(14), color: me ? ink : CC.teal, textDecorationLine: 'underline' }}>{$t(K + 'look', 'Look at them')}</Text></View></Pressable>;
}

// ---------------------------------------------------------------- the pages
export const StudyDecks = withVault('StudyDecks', StudyDecksScreen);
function StudyDecksScreen({ route, navigation }: any) {
  const p = route?.params ?? {}; return p.id ? <OneDeck key={p.id} id={p.id} navigation={navigation} convId={p.convId} /> : <AllDecks navigation={navigation} convId={p.convId} />;
}
const Row = ({ d, onPress }: { d: Deck; onPress: () => void }) => <Card onPress={onPress}><View style={[line, { gap: S.md }]}><DeckArt name={d.title} size={72} /><View style={{ flex: 1, minWidth: 0, gap: 3 }}><Text numberOfLines={2} style={T.h3}>{d.title}</Text><Text style={T.small}>{[cardsOf(d.n), d.mine ? '' : d.by?.name].filter(Boolean).join(' · ')}</Text>
  {d.by?.teacherChecked ? <Tag label={$t(K + 'teacher', 'A teacher we checked')} /> : null}{d.mine && d.state === 'wait' ? <Tag label={$t(K + 'waits', 'Our staff look at it')} /> : d.mine && d.public ? <Tag label={$t(K + 'for_all', 'For everybody')} /> : null}</View></View></Card>;
function AllDecks({ navigation, convId }: any) {
  const [tab, setTab] = useState<'mine' | 'all'>(convId ? 'mine' : 'all'), [q, setQ] = useState(''), [ask, setAsk] = useState(''); const all = useRead<{ items: Deck[] }>(`/decks${ask ? `?q=${encodeURIComponent(ask)}` : ''}`), mine = useRead<Mine>('/me/decks'), m = mine.d; const { run, busy, toast } = useDo(); const [subject, setSubject] = useState(''), [title, setTitle] = useState('');
  useEffect(() => navigation.addListener?.('focus', () => { void all.load(); void mine.load(); }), [navigation, all.load, mine.load]);
  useEffect(() => { const t = setTimeout(() => setAsk(q.trim()), 350); return () => clearTimeout(t); }, [q]);
  const pick = (name: string) => { setSubject(name); setTitle(t => (t && t !== subject ? t : name)); }; const big = m && subject ? (m.subjects.find(x => x.name === subject)?.n ?? 0) > m.most : false;
  const share = () => run(() => call<Deck>('POST', '/me/decks', { subject, title: title.trim() }), undefined, d => { setSubject(''); setTitle(''); navigation.push('StudyDecks', { id: d.id, convId }); }); const open = (d: Deck) => navigation.push('StudyDecks', { id: d.id, convId });
  return <Page title={$t(K + 'title', 'Share study cards')} sub={$t(K + 'sub', 'Learn the same cards as your friends, each at their own pace')} read={mine} toast={toast}>{m ? <>
    <Segmented options={[{ key: 'all', label: $t(K + 't_find', 'Find cards') }, { key: 'mine', label: $t(K + 't_mine', 'My cards') }]} value={tab} onChange={setTab} />
    {tab === 'all' ? <><Field label={$t(K + 'search', 'Search by name')} placeholder={$t(K + 'search_p', 'Class 10 science')} value={q} onChangeText={setQ} maxLength={40} />
        {!all.d ? <LoadState loading={all.busy} err={all.err} onRetry={all.load} /> : all.d.items.length ? all.d.items.map(d => <Row key={d.id} d={d} onPress={() => open(d)} />) : <LoadState empty={ask ? $t(K + 'none_found', 'No cards with this name. Try another word, or make your own.') : $t(K + 'none_all', 'Nobody shared cards with everybody yet.')} />}</>
      : <><Card style={{ gap: S.sm }}><Head>{$t(K + 'share_new', 'Share one of your subjects')}</Head>
          {m.subjects.length ? <><View style={wrap}>{m.subjects.map(x => <Chip key={x.name} label={`${x.name} · ${x.n}`} active={subject === x.name} onPress={() => pick(x.name)} />)}</View>
            {subject ? <><Field label={$t(K + 'name', 'Name of the cards')} value={title} onChangeText={setTitle} maxLength={40} />{big ? <Note>{$t(K + 'too_many', 'Up to {n} cards can be shared together.').replace('{n}', String(m.most))}</Note> : null}<Btn small icon="send" title={$t(K + 'share', 'Share')} disabled={busy || big || title.trim().length < 2} onPress={share} style={{ alignSelf: 'flex-start' }} /></> : null}
            <Note>{$t(K + 'only_words', 'Only the questions and answers are shared. Nobody sees how well you know them.')}</Note></>
            : <><Note>{$t(K + 'no_cards', 'You have no study cards yet. Write a few first.')}</Note><Btn small icon="plus" title={$t(K + 'write', 'Write study cards')} onPress={() => openRoute('StudyCards')} style={{ alignSelf: 'flex-start' }} /></>}</Card>
        {m.items.map(d => <Row key={d.id} d={d} onPress={() => open(d)} />)}</>}</> : null}</Page>;
}

function OneDeck({ id, navigation, convId }: { id: string; navigation: any; convId?: string }) {
  const p = `/decks/${encodeURIComponent(id)}`, read = useRead<Deck>(p), d = read.d, me = useSession(s => s.activeId), mine = useRead<Mine>(d?.mine ? '/me/decks' : null); const { run, busy, toast, show } = useDo(); const { width } = useWindowDimensions(), w = Math.min(width - 2 * S.lg, 420); const [i, setI] = useState(0), [ask, setAsk] = useState<'' | 'send' | 'gone'>(''), [took, setTook] = useState<number | null>(null);
  const look = d?.look ?? [], card = look[Math.min(i, look.length - 1)], all = useMemo(() => !!d && d.have === d.n, [d]);
  const take = () => run(() => call<{ added: number }>('POST', `${p}/take`), undefined, r => { setTook(r.added); known.clear(); void read.load(); });
  const renew = () => d && run(() => call<Deck>('POST', '/me/decks', { id, subject: d.subject, title: d.title }), $t(K + 'renewed', 'The cards of today are shared now'), x => { known.clear(); read.setD(x); });
  const open = (on: boolean) => run(() => call<Deck>('POST', `${p}/open`, { on }), undefined, x => { if (d) read.setD({ ...d, ...x }); if (on && x.state === 'wait') show($t(K + 'open_waits', 'Our staff look at the cards first. We tell you when everybody can find them.')); });
  return <Page title={d?.title ?? $t(K + 'a_deck', 'Study cards')} sub={d ? cardsOf(d.n) : undefined} read={read} toast={toast}>{d ? <>
    {card ? <><FlipCard front={card.front} back={card.back} name={d.title} width={w} />
      <View style={[wrap, { alignItems: 'center', justifyContent: 'center' }]}>{look.length > 1 ? look.map((_, j) => <Pressable key={j} accessibilityRole="button" accessibilityLabel={$t(K + 'card_n', 'Card {n}').replace('{n}', String(j + 1))} accessibilityState={{ selected: i === j }} onPress={() => setI(j)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: i === j ? 22 : 10, height: 10, borderRadius: 5, backgroundColor: i === j ? C.violet : C.line }} /></Pressable>) : null}{d.n > look.length ? <Text style={T.small}>{$t(K + 'more_inside', 'and {n} more').replace('{n}', String(d.n - look.length))}</Text> : null}</View></> : null}
    {!d.mine && d.by ? <Card><Person who={d.by} sub={d.by.teacherChecked ? $t(K + 'teacher', 'A teacher we checked') : $t(K + 'made', 'Shared these cards')} /></Card> : null}
    {took !== null ? <Card style={{ gap: S.sm }}><Text accessibilityLiveRegion="polite" style={T.h3}>{took ? $t(K + 'took', '{n} new cards are in your study cards').replace('{n}', String(took)) : $t(K + 'took_none', 'You already had all of these cards')}</Text><Btn small icon="play" title={$t(K + 'learn', 'Start learning')} onPress={() => openRoute('StudyCards')} style={{ alignSelf: 'flex-start' }} /></Card>
      : d.mine ? null : all ? <Card style={{ gap: S.sm }}><Note>{$t(K + 'have_all', 'All of these cards are in your study cards already.')}</Note><Btn small icon="play" title={$t(K + 'learn', 'Start learning')} onPress={() => openRoute('StudyCards')} style={{ alignSelf: 'flex-start' }} /></Card>
      : <Btn icon="plus" title={d.have ? $t(K + 'take_rest', 'Take the {n} new cards').replace('{n}', String(d.n - d.have)) : $t(K + 'take', 'Take these cards')} disabled={busy} onPress={take} />}
    {d.mine && d.state === 'off' ? <Card><Note>{$t(K + 'not_allowed', 'These cards were not allowed for others.')} {d.note}</Note></Card> : null}
    {d.mine && d.got ? <Note>{d.got === 1 ? $t(K + 'got_one', 'One person took these cards') : $t(K + 'got', '{n} people took these cards').replace('{n}', String(d.got))}</Note> : null}
    {d.mine && d.state === 'off' ? null : <View style={wrap}>{convId ? <Btn small icon="send" title={$t(K + 'send_here', 'Send in this chat')} disabled={busy} onPress={() => run(() => chat.sendWords(convId, deckToken(id)), undefined, () => navigation.pop(2))} /> : <Btn small icon="send" title={$t(K + 'send', 'Send in a chat')} onPress={() => setAsk(ask === 'send' ? '' : 'send')} />}
      {d.mine ? <Btn small kind="ghost" icon="undo" title={$t(K + 'renew', 'Bring up to date')} disabled={busy} onPress={renew} /> : <Btn small kind="ghost" icon="flag" title={$t(K + 'report', 'Report')} disabled={busy} onPress={() => run(() => speakUp(call, me, { category: 'violation', targetType: 'deck', targetId: id, details: d.title }), $t(K + 'reported', 'Reported. Our team looks at it.'))} />}</View>}
    {ask === 'send' ? <Card><SendTo words={deckToken(id)} onDone={x => { setAsk(''); show(x); }} /></Card> : null}
    {d.mine && d.state !== 'off' && (mine.d?.open || d.public) ? <Card><ToggleRow label={$t(K + 'everybody', 'Everybody can find these cards')} value={d.public || d.state === 'wait'} onChange={open} /><Note>{d.state === 'wait' ? $t(K + 'wait_long', 'Our staff look at them. Until then only people you send them to see them.') : mine.d?.waits && !d.public ? $t(K + 'first_staff', 'Our staff look at them first.') : $t(K + 'who_sees', 'While this is off, only people you send them to see them.')}</Note></Card> : null}
    {d.mine ? ask === 'gone' ? <Sure words={$t(K + 'remove_q', 'Stop sharing these cards? Your own study cards stay. People who took them keep their copy.')} yes={$t(K + 'remove', 'Stop sharing')} busy={busy} onNo={() => setAsk('')} onYes={() => run(() => call('DELETE', p), undefined, () => { known.clear(); navigation.goBack(); })} /> : <Btn small kind="ghost" icon="trash" title={$t(K + 'remove', 'Stop sharing')} onPress={() => setAsk('gone')} style={{ alignSelf: 'flex-start' }} /> : null}</> : null}</Page>;
}
