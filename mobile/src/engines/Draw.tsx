// Fair draw (features.fairDraw, OFF; owner yes 26 Dec 2026): a creator gives something away under a post, and everybody can check on their own phone that nobody chose the winner.
// Server: backend/app/fair_draw.py. Entering is always free; LoopVib holds no prize and no money.
import { withParams } from '../components/RouteGuard';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Pressable, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useNavigation } from '@react-navigation/native';
import { call, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { useReduceMotion } from '../lib/motion';
import { Btn, Card, Chip, Field, Tag, ToggleRow } from '../components/UI';
import { Head, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from '../ideas/kit';
import { DUR } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { leftParts, verify, type Result, type Verdict } from './drawRules';

const K = 'app.engines.Draw.';
type Mini = { prize: string; ends: number; n: number; state: string; number: number | null };
type Full = Result & { id: string; prize: string; ends: number; most: number; state: 'open' | 'done' | 'off'; mine: boolean; stopped: string | null; me: { number: number; word: string } | null; claimBy?: number; claimed?: boolean; won?: boolean; winner?: Who };
const UNIT = () => ({ d: $t(K + 'd', '{n} days'), h: $t(K + 'h', '{n} h'), m: $t(K + 'm', '{n} min'), s: $t(K + 's', '{n} s') });
export const leftWords = (ms: number): string => { const u = UNIT(); return leftParts(ms).map(([n, k]) => (k === 'd' && n === 1 ? $t(K + 'one_day', '1 day') : u[k].replace('{n}', String(n)))).join(' '); };
/** Looks at the clock once a second near the end, once a minute before that, and only while it is on the screen. */
function useLeft(ends: number): number { const [, turn] = useState(0); const left = ends - Date.now(); useEffect(() => { if (left <= 0) return; const t = setTimeout(() => turn(x => x + 1), left < 300_000 ? 1000 : 60_000); return () => clearTimeout(t); }); return left; }

/** A number that rolls into place, one digit after the other. Played by the phone's animation thread; still for people who asked for less motion. */
export function Reel({ n, size = 44 }: { n: number; size?: number }) {
  const rm = useReduceMotion(); const t = useRef(new Animated.Value(rm ? 1 : 0)).current; const ds = [...String(n)].map(Number); const h = size * 1.25;
  useEffect(() => { if (rm) { t.setValue(1); return; } t.setValue(0); const a = Animated.timing(t, { toValue: 1, duration: DUR.story + DUR.quick * ds.length, easing: Easing.out(Easing.cubic), useNativeDriver: true }); a.start(); return () => a.stop(); }, [n, rm]);
  return <View accessible accessibilityLabel={String(n)} style={{ flexDirection: 'row', gap: 4 }}>{ds.map((d, i) => { const end = 1 - (ds.length - 1 - i) * 0.12, rows = 20 + d;
    return <View key={`${n}-${i}`} style={{ height: h, width: size * 0.78, borderRadius: 10, overflow: 'hidden', backgroundColor: C.violetSoft }}><Animated.View style={{ transform: [{ translateY: t.interpolate({ inputRange: [0, end, 1.0001], outputRange: [0, -rows * h, -rows * h] }) }] }}>
      {Array.from({ length: rows + 1 }, (_, r) => <Text key={r} allowFontScaling={false} style={{ height: h, lineHeight: h, textAlign: 'center', fontSize: size, fontWeight: '800', color: C.ink }}>{r % 10}</Text>)}</Animated.View></View>; })}</View>;
}

/** Under a post in Glow. */
export function DrawCard({ post, dark }: { post: any; dark?: boolean }) {
  const on = useSwitch('fairDraw'), nav = useNavigation<any>(); const d: Mini | undefined = on ? post?.draw : undefined; const left = useLeft(d?.state === 'open' ? d.ends : 0); if (!d || d.state === 'off') return null;
  const ink = dark ? '#fff' : C.ink, soft = dark ? 'rgba(255,255,255,.8)' : C.inkSoft, over = d.state !== 'open' || left <= 0;
  return <Pressable accessibilityRole="button" accessibilityHint={$t(K + 'open_h', 'Opens the draw')} onPress={() => nav.navigate('FairDraw', { id: post.id })} style={{ flexDirection: 'row', alignItems: 'stretch', marginVertical: S.sm, borderRadius: 16, borderWidth: 1.5, borderStyle: 'dashed', borderColor: dark ? 'rgba(255,255,255,.55)' : C.violet, minHeight: 64, overflow: 'hidden' }}>
    <View style={{ flex: 1, padding: S.md, gap: 2 }}><Text style={{ fontWeight: '800', fontSize: vfs(15), color: ink }}>{d.prize}</Text><Text style={{ fontSize: vfs(13), color: soft }}>{over ? $t(K + 'over', 'The draw is over') : $t(K + 'left', 'Free to enter. {t} left').replace('{t}', leftWords(left))}</Text></View>
    <View style={{ justifyContent: 'center', alignItems: 'center', paddingHorizontal: S.md, minWidth: 84, borderLeftWidth: 1.5, borderStyle: 'dashed', borderColor: dark ? 'rgba(255,255,255,.55)' : C.violet }}><Text style={{ fontWeight: '800', fontSize: vfs(18), color: ink }}>{over ? (d.number ?? '–') : d.n}</Text><Text style={{ fontSize: vfs(12), color: soft }}>{over ? $t(K + 'won_no', 'won') : $t(K + 'in', 'taking part')}</Text></View></Pressable>;
}

const seen = (me: string | null | undefined, id: string) => `vl.draw.${me ?? ''}.${id}`;
const randomWord = (): string => [...(require('expo-crypto').getRandomBytes(16) as Uint8Array)].map(b => b.toString(16).padStart(2, '0')).join('');

function FairDrawPage({ route }: any) {
  const id = String(route?.params?.id ?? ''), p = `/posts/${encodeURIComponent(id)}/draw`, me = useSession(s => s.activeId); const q = useRead<{ draw: Full | null }>(id ? p : null); const { run, busy, toast } = useDo();
  const [said, setSaid] = useState<Verdict | null>(null), [ask, setAsk] = useState<'' | 'off' | 'next' | 'claim'>(''); const d = q.d?.draw; const left = useLeft(d?.state === 'open' ? d.ends : 0); const was = useRef(false);
  useEffect(() => { if (d?.state !== 'open') return; if (left > 0) was.current = true; else if (was.current) { was.current = false; const t = setTimeout(() => void q.load(), 1200); return () => clearTimeout(t); } }, [left <= 0, d?.state]);
  if (q.d && !d) return <Start id={id} onDone={x => q.setD(x)} />;
  const set = (x: { draw: Full | null }) => { q.setD(x); setAsk(''); };
  const enter = () => run(async () => { const word = randomWord(); const x = await call<{ draw: Full }>('POST', `${p}/enter`, { word }); if (x.draw?.me) await AsyncStorage.setItem(seen(me, id), JSON.stringify({ number: x.draw.me.number, word: x.draw.me.word, code: x.draw.code })).catch(() => {}); return x; }, $t(K + 'you_in', 'You are in'), set);
  const check = () => run(async () => { const words: string[] = []; for (let after: number | null = 0; after !== null;) { const r: { words: string[]; next: number | null } = await call('GET', `${p}/words?after=${after}`); words.push(...r.words); after = r.next; }
    const kept = await AsyncStorage.getItem(seen(me, id)).then(x => (x ? JSON.parse(x) : null)).catch(() => null); return verify(d!, words, kept ?? d!.me); }, undefined, setSaid);
  const SAID: Record<Verdict, string> = { ok: $t(K + 'v_ok', 'Checked on this phone: the draw is right. Nobody could choose the winner.'), secret: $t(K + 'v_secret', 'The secret is not the one of the start. Please report this draw.'), words: $t(K + 'v_words', 'The list of words does not fit. Please report this draw.'), number: $t(K + 'v_number', 'The sum gives another number. Please report this draw.'), mine: $t(K + 'v_mine', 'Your own word is not in the list. Please report this draw.') };
  return <Page title={$t(K + 'title', 'Free draw')} sub={d ? d.prize : undefined} read={q} toast={toast}>{d ? <>
    <Card style={{ gap: S.sm, alignItems: 'center' }}>
      <Text style={[T.h2, { textAlign: 'center' }]}>{d.prize}</Text>
      {d.state === 'off' ? <Note>{d.stopped ?? $t(K + 'off', 'This draw was called off.')}</Note> : d.state === 'open' ? <><Text accessibilityLiveRegion="polite" style={[T.h3, { color: C.violet }]}>{left > 0 ? $t(K + 'time', '{t} left').replace('{t}', leftWords(left)) : $t(K + 'drawing', 'Drawing now…')}</Text><Note>{$t(K + 'people', '{n} people take part. It ends on {d}.').replace('{n}', String(d.n)).replace('{d}', dateTime(d.ends))}</Note></>
        : d.number ? <><Text style={T.small}>{$t(K + 'winning', 'The winning number')}</Text><Reel n={d.number} /><Note>{$t(K + 'of', 'of {n} people').replace('{n}', String(d.n))}</Note>{d.winner ? <Person who={d.winner} /> : null}</> : <Note>{d.n ? $t(K + 'nobody', 'Nobody who took part can get it any more.') : $t(K + 'none', 'Nobody took part.')}</Note>}
      {d.me && d.state !== 'off' ? <Tag label={$t(K + 'my_no', 'Your number: {n}').replace('{n}', String(d.me.number))} /> : null}
      {d.state === 'open' && !d.mine && left > 0 ? d.me ? <Btn small kind="ghost" title={$t(K + 'leave', 'Leave the draw')} disabled={busy} onPress={() => run(() => call('DELETE', `${p}/enter`), $t(K + 'left_ok', 'You left the draw'), () => void q.load())} /> : <Btn title={$t(K + 'enter', 'Take part, free')} disabled={busy} onPress={enter} /> : null}
      {d.won && !d.claimed ? <><Text style={[T.h3, { color: C.violet, textAlign: 'center' }]}>{$t(K + 'won', 'You won! Say yes before {d}.').replace('{d}', dateTime(d.claimBy ?? 0))}</Text><View style={wrap}><Btn title={$t(K + 'claim', 'Yes, I want it')} disabled={busy} onPress={() => run(() => call('POST', `${p}/claim`, { showName: false }), undefined, set)} /><Btn kind="ghost" title={$t(K + 'claim_name', 'Yes, and show my name')} disabled={busy} onPress={() => run(() => call('POST', `${p}/claim`, { showName: true }), undefined, set)} /></View></> : null}
      {d.won && d.claimed ? <Note>{$t(K + 'claimed', 'You said yes. The person who posted it will write to you.')}</Note> : null}
    </Card>
    {d.mine && d.state === 'open' && left > 0 ? ask === 'off' ? <Sure words={$t(K + 'off_q', 'Call off this draw? People who took part see that it was called off.')} yes={$t(K + 'off_y', 'Call it off')} busy={busy} onNo={() => setAsk('')} onYes={() => run(() => call('DELETE', p), undefined, set)} /> : <Btn small kind="ghost" title={$t(K + 'off_y', 'Call it off')} onPress={() => setAsk('off')} /> : null}
    {d.mine && d.state === 'done' && d.number ? <Card style={{ gap: S.sm }}><Note>{d.claimed ? $t(K + 'to_you', 'The winner said yes. Write to them and hand over the prize.') : $t(K + 'waits', 'The winner has until {d} to answer.').replace('{d}', dateTime(d.claimBy ?? 0))}</Note>{!d.claimed && (d.claimBy ?? 0) < Date.now() ? <Btn small title={$t(K + 'next', 'Draw another number')} disabled={busy} onPress={() => run(() => call('POST', `${p}/next`), undefined, set)} /> : null}</Card> : null}
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'fair', 'Why nobody can cheat')}</Head>
      <Note>{$t(K + 'f1', 'At the start a secret was locked, and this code of it was shown to everybody.')}</Note><Text selectable style={[T.small, { fontFamily: 'monospace', color: C.ink }]}>{d.code}</Text>
      <Note>{$t(K + 'f2', 'Every phone that takes part adds its own random word. The winning number is worked out from the secret and all the words together, so neither the person who gives the prize nor anybody who takes part can steer it.')}</Note>
      {d.state === 'done' ? <>{(d.tries ?? []).map(x => <Note key={x.turn}>{(x.why === 'left' ? $t(K + 'try_left', 'Number {n} came first, but no longer takes part.') : $t(K + 'try_quiet', 'Number {n} did not answer in three days.')).replace('{n}', String(x.number))}</Note>)}
        <Btn small title={$t(K + 'check', 'Check it on my phone')} disabled={busy} onPress={check} />{said ? <Text accessibilityRole="alert" style={[T.body, { fontWeight: '700', color: said === 'ok' ? C.ink : C.danger }]}>{SAID[said]}</Text> : null}</> : null}</Card>
  </> : null}</Page>;
}

/** The author's page: what is given away and when it ends. */
function Start({ id, onDone }: { id: string; onDone: (x: { draw: Full | null }) => void }) {
  const { run, busy, toast } = useDo(); const [prize, setPrize] = useState(''), [free, setFree] = useState(false), [when, setWhen] = useState(1);
  const at = (days: number, hour: number) => { const x = new Date(); x.setDate(x.getDate() + days); x.setHours(hour, 0, 0, 0); return x.getTime(); };
  const ends: [string, () => number][] = [[$t(K + 'e_hour', 'In one hour'), () => Date.now() + 3600_000], [$t(K + 'e_tom', 'Tomorrow, 9 in the evening'), () => at(1, 21)], [$t(K + 'e_three', 'In 3 days'), () => at(3, 21)], [$t(K + 'e_week', 'In 7 days'), () => at(7, 21)]];
  return <Page title={$t(K + 'new', 'Give something away')} sub={$t(K + 'new_s', 'A draw under your post that everybody can check')} toast={toast}>
    <Card style={{ gap: S.md }}><Field label={$t(K + 'prize', 'What do you give?')} placeholder={$t(K + 'prize_p', 'A signed cricket bat')} value={prize} onChangeText={setPrize} maxLength={120} />
      <Head>{$t(K + 'when', 'When does it end?')}</Head><View style={wrap}>{ends.map(([l], i) => <Chip key={l} label={l} active={when === i} onPress={() => setWhen(i)} />)}</View>
      <ToggleRow label={$t(K + 'free', 'Entering is free. Nobody has to pay, buy or follow anything.')} value={free} onChange={setFree} />
      <Note>{$t(K + 'you_send', 'You send the prize yourself. LoopVib never holds it. For people aged 18 or over.')}</Note>
      <Btn title={$t(K + 'start', 'Start the draw')} disabled={busy || !free || prize.trim().length < 2} onPress={() => run(() => call<{ draw: Full | null }>('PUT', `/posts/${encodeURIComponent(id)}/draw`, { prize: prize.trim(), ends: ends[when][1](), free }), undefined, onDone)} /></Card></Page>;
}
/** Opened without a post (an old link): a plain sentence instead of an empty page. */
export const FairDraw = withParams(FairDrawPage, ['id'], 'Free draw');
