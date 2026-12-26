// Handy answers: the page with all of them, one part of it, and one answer. Everything is worked out on this phone; nothing a person types is sent.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, Toggle, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';
import { BOOK, SECTIONS, answer, first, handy, within } from './lib/index';
import type { Handy } from './lib/base';
import { chooseHandy, loadHandy, openedHandy, swOf, useHandyStore, countUse } from './store';
import { mineFor } from './mine';
import { Answer, Box, ICON, K, Line, nameOf, sayOf } from './parts';
import { Own } from './live/Notices';

const secName = (id: string) => { const s = SECTIONS.find(x => x.id === id); return s ? $t(`${K}p.${s.id}`, s.name) : ''; };
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };

/** What this person may see, in the order of the book. Hidden ones are apart. */
function useBook() {
  const got = useHandyStore(s => s.got), late = useHandyStore(s => s.late), at = useHandyStore(s => s.at); useEffect(() => { void loadHandy(); }, []);
  return useMemo(() => { const has = (id: string) => !!got?.items[id]; const tools = BOOK.filter(x => x.how === 'tool' && has(x.id)), autos = BOOK.filter(x => x.how === 'auto' && has(x.id));
    const pick = (l: string[]) => l.map(handy).filter((x): x is Handy => !!x && x.how === 'tool' && has(x.id));
    return { got, at, tools, autos, fav: pick(got?.fav ?? []), late: pick(late), hidden: BOOK.filter(x => got?.off.includes(x.id)) }; }, [got, late, at]);
}

export function HandyHome({ route, navigation }: any) {
  const sec: string | undefined = route?.params?.sec; const b = useBook(); const [q, setQ] = useState(''); const [tab, setTab] = useState<'ask' | 'self'>(route?.params?.self ? 'self' : 'ask'); const { toast, show } = useToast();
  const open = (x: Handy) => navigation.navigate('HandyAnswer', { id: x.id }); const w = q.trim().toLowerCase(); const here = (l: Handy[]) => (sec ? l.filter(x => x.sec === sec) : l);
  const found = w.length < 2 ? null : here(b.tools).filter(x => `${nameOf(x)} ${sayOf(x)} ${secName(x.sec)}`.toLowerCase().includes(w)); const parts = SECTIONS.filter(s => b.tools.some(x => x.sec === s.id));
  const choose = (x: Handy, v: { off: boolean }) => chooseHandy(x.id, v).catch(e => show(e?.message ?? $t(K + 'failed', 'Not saved. Try again.'), 'err'));
  const main = useSwitch('handy'); const own = [...here(b.autos), ...here(b.hidden).filter(x => x.how === 'auto')].sort((p, r) => BOOK.indexOf(p) - BOOK.indexOf(r));
  return <View style={{ flex: 1 }}><Screen onRefresh={() => loadHandy(true)}><Header title={sec ? secName(sec) : $t(K + 'title', 'Handy answers')} sub={sec ? undefined : $t(K + 'sub', 'Small answers for everyday questions')} />
    {!main ? <LoadState empty={$t(K + 'none', 'Nothing is open for you yet.')} /> : !b.got ? <LoadState loading={!b.at} offline={!online()} err={b.at ? $t(K + 'no_list', 'Your answers could not be read.') : null} onRetry={() => loadHandy(true)} /> : <View style={{ gap: S.md }}>
      {own.length ? <Segmented options={[{ key: 'ask', label: $t(K + 'tab_ask', 'You ask') }, { key: 'self', label: $t(K + 'tab_self', 'Works by itself') }]} value={tab} onChange={setTab} /> : null}
      {tab === 'self' && own.length ? <><Text style={T.small}>{$t(K + 'self_words', 'These help you while you use LoopVib. Turn off what you do not want. They are worked out on your phone.')}</Text>
          {own.map(x => { const hid = b.got!.off.includes(x.id), fixed = b.got!.items[x.id]?.own === false; return <View key={x.id} style={{ gap: S.sm }}><Line x={x} right={fixed ? <Text style={T.small}>{$t(K + 'fixed', 'Always on')}</Text> : <Toggle label={nameOf(x)} value={!hid} onChange={v => { void choose(x, { off: !v }); }} />} />{hid ? null : <Own id={x.id} />}</View>; })}</>
      : <><Field accessibilityLabel={$t(K + 'search', 'Search an answer')} placeholder={$t(K + 'search', 'Search an answer')} value={q} onChangeText={setQ} maxLength={60} />
          {found ? (found.length ? found.map(x => <Line key={x.id} x={x} onPress={() => open(x)} />) : <LoadState empty={$t(K + 'no_hit', 'No answer with these words.')} />)
          : sec ? here(b.tools).map(x => <Line key={x.id} x={x} onPress={() => open(x)} />)
          : <>{b.fav.length ? <><Text accessibilityRole="header" style={T.h3}>{$t(K + 'fav', 'Your favourites')}</Text><View style={wrap}>{b.fav.map(x => <Chip key={x.id} icon="star" label={nameOf(x)} onPress={() => open(x)} />)}</View></> : null}
              {b.late.length ? <><Text accessibilityRole="header" style={T.h3}>{$t(K + 'late', 'Opened lately')}</Text><View style={wrap}>{b.late.map(x => <Chip key={x.id} icon="clock" label={nameOf(x)} onPress={() => open(x)} />)}</View></> : null}
              {parts.length ? <Card>{parts.map(s => <Row key={s.id} icon={ICON[s.id]} title={secName(s.id)} sub={b.tools.filter(x => x.sec === s.id).slice(0, 3).map(nameOf).join(', ')} onPress={() => navigation.push('Handy', { sec: s.id })} />)}</Card> : <LoadState empty={$t(K + 'none', 'Nothing is open for you yet.')} />}</>}
          {!found && here(b.hidden).some(x => x.how === 'tool') ? <><Text accessibilityRole="header" style={T.h3}>{$t(K + 'hidden', 'Hidden by you')}</Text>{here(b.hidden).filter(x => x.how === 'tool').map(x => <Line key={x.id} x={x} right={<Btn small kind="ghost" title={$t(K + 'back', 'Show again')} onPress={() => { void choose(x, { off: false }); }} />} />)}</> : null}</>}
    </View>}</Screen>{toast}</View>;
}

export function HandyAnswer({ route, navigation }: any) {
  const id: string = route?.params?.id ?? ''; const x = handy(id); const got = useHandyStore(s => s.got), at = useHandyStore(s => s.at); const main = useSwitch('handy'), part = useSwitch(swOf(id || 'x-')); useEffect(() => { void loadHandy(); }, []);
  const it = got?.items[id]; if (x && x.how === 'tool' && main && part && it) return <One key={id} x={x} left={it.left} own={it.own} fav={got!.fav.includes(id)} given={route?.params?.v} navigation={navigation} />;
  return <View style={{ flex: 1 }}><Screen><Header title={x ? nameOf(x) : $t(K + 'title', 'Handy answers')} /><LoadState loading={main && !got && !at} offline={main && !online() && !got} err={main && !got && at ? $t(K + 'no_list', 'Your answers could not be read.') : null} empty={got || !main ? $t(K + 'not_open', 'This answer is not open for you now.') : null} onRetry={() => loadHandy(true)} /></Screen></View>;
}

function One({ x, left, own, fav, given, navigation }: { x: Handy; left?: number; own: boolean; fav: boolean; given?: Record<string, unknown>; navigation: any }) {
  const start = useMemo(() => ({ ...first(x), ...Object.fromEntries(x.ins.filter(i => given && typeof given === 'object' && given[i.k] !== undefined).map(i => [i.k, within(i, given![i.k])])) }), [x]); const [v, setV] = useState<Record<string, any>>(start); const [touched, setTouched] = useState(!!given); const spent = useRef(false); const [over, setOver] = useState(left === 0);
  const raji = useSwitch('rji'), fits = useSwitch('fitsRide'), rain = useSwitch('beatRain'), picture = x.id === 'move-will-it-fit' && fits ? 'fitsRide' : x.id === 'move-rain-clock' && rain ? 'beatRain' : null; const { toast, show } = useToast(); const [mine, setMine] = useState<Record<string, unknown> | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { openedHandy(x.id); let live = true; mineFor(x.id).then(m => { if (live) setMine(m); }).catch(() => {}); return () => { live = false; }; }, [x]);
  // One opening is one use, and only when the person puts in something of their own.
  const change = (n: Record<string, any>) => { if (over) return; if (!spent.current) { spent.current = true; void countUse(x.id).then(ok => { if (!ok) setOver(true); }); } setTouched(true); setV(n); };
  const a = useMemo(() => { try { return answer(x, v); } catch { return { big: $t(K + 'odd', 'That does not fit. Change a box.'), sub: '' }; } }, [x, v]);
  const text = [nameOf(x) + ': ' + a.big, a.sub, ...(a.b ?? []).map(b => `${b[0]}: ${b[2] ?? ''}`), ...(a.l ?? [])].filter(Boolean).join('\n'); const texts = x.ins.filter(i => i.type === 't');
  const mark = (b: { fav?: boolean; off?: boolean }, ok: string, then?: () => void) => { setBusy(true); chooseHandy(x.id, b).then(() => { show(ok); then?.(); }, e => show(e?.message ?? $t(K + 'failed', 'Not saved. Try again.'), 'err')).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen><Header title={nameOf(x)} sub={sayOf(x)} /><View style={{ gap: S.md }}>
    {over ? <Card style={{ gap: S.sm }}><Text accessibilityRole="alert" style={T.h3}>{$t(K + 'over', 'That is all for today')}</Text><Text style={T.body}>{$t(K + 'over_words', 'This answer is back tomorrow.')}</Text></Card>
    : <><Card style={{ gap: S.sm }}>{touched ? null : <Text style={[T.tiny, { color: linkInk() }]}>{$t(K + 'example', 'An example. Put in your own below')}</Text>}<Answer a={a} />
          <View style={wrap}><Btn small kind="ghost" icon="copy" title={$t(K + 'copy', 'Copy')} onPress={() => { Clipboard.setStringAsync(text).then(() => show($t(K + 'copied', 'Copied')), () => show($t(K + 'no_copy', 'Could not copy'), 'err')); }} />
            {raji ? <Btn small kind="ghost" icon="spark" title={$t(K + 'raji', 'Ask RAJI about it')} onPress={() => navigation.navigate('RjiAi', { q: text.slice(0, 600) })} /> : null}
            {picture ? <Btn small kind="ghost" icon="image" title={$t(K + 'picture', 'See it as a picture')} onPress={() => navigation.navigate('Engines', { kind: picture })} /> : null}</View></Card>
        <Card style={{ gap: S.md }}>{mine ? <Btn small icon="check" title={$t(K + 'mine', 'Use my own')} onPress={() => change({ ...v, ...mine })} /> : null}
          {x.ins.map(i => <Box key={i.k} x={x} i={i} v={v[i.k]} onChange={n => change({ ...v, [i.k]: n })} />)}
          <View style={wrap}>{texts.length ? <Btn small kind="ghost" title={$t(K + 'empty', 'Empty the texts')} onPress={() => change({ ...v, ...Object.fromEntries(texts.map(i => [i.k, ''])) })} /> : null}<Btn small kind="ghost" icon="undo" title={$t(K + 'again', 'Show the example')} onPress={() => { setV(first(x)); setTouched(false); }} /></View></Card></>}
    <Text style={T.small}>{$t(K + 'private', 'Worked out on your phone. Nothing you type here is sent.')}{left !== undefined && !over ? ' ' + $t(K + 'left', '{n} left today.').replace('{n}', String(left)) : ''}</Text>
    <View style={wrap}><Btn small kind="ghost" icon="star" disabled={busy} title={fav ? $t(K + 'unfav', 'Remove from favourites') : $t(K + 'to_fav', 'Add to favourites')} onPress={() => mark({ fav: !fav }, fav ? $t(K + 'unfaved', 'Removed') : $t(K + 'faved', 'Added to your favourites'))} />
      {own ? <Btn small kind="ghost" icon="eye" disabled={busy} title={$t(K + 'hide', 'Hide this answer')} onPress={() => mark({ off: true }, $t(K + 'hid', 'Hidden. You find it again under Handy answers'), () => navigation.goBack())} /> : null}</View>
  </View></Screen>{toast}</View>;
}
