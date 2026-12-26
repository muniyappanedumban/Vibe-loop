// A board the people of a chat draw on together (owner 16 Dec 2026; features.sharedBoard, OFF): in a Hush chat or group, in a call, in a Loop Live class.
// The drawing is closed on the phone (boardCore.ts); its key goes to each person through their own device keys (e2ee.ts). The server never sees a line of it.
import { vfs } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { BackHandler, PanResponder, Platform, Pressable, ScrollView, Text, useWindowDimensions, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path, Rect, Text as SvgText } from 'react-native-svg';
import { CBtn, CCard, CChip, CHeader, CInput, CScreen, ct, useCToast } from './ui';
import { CC } from './theme';
import { S } from '../theme/tokens';
import { withVault } from '../components/VaultGate';
import { call, useSession } from '../lib/api';
import { colourName } from '../lib/colourName';
import { t as $t, useConfig } from '../lib/config';
import { confirm } from '../lib/dialog';
import { svgD, type Pt } from '../lib/drawPath';
import { onEvent, useRealtime } from '../lib/realtime';
import { savePng } from '../lib/savePng';
import { useChat } from './useChat';
import { decrypt, encryptFor, type Enc } from './e2ee';
import { SnapBar, useSnap } from '../engines/Snap';
import { addMark, boardSize, inkOn, isNight, keyNote, lastOf, makeMark, MAX_WORDS, newBoard, NIGHT, openMark, PAPER, PENS, rainbow, RATIO, readKeyNote, sealMark, stays, WIDTHS, type Glow, type Mark, type Sealed } from './boardCore';
import { useSwitch } from '../lib/config';
import { useEngineRun } from '../lib/engineRun';
import { useEngineValues } from '../lib/socialEngines';
import { SlideBar } from '../components/SlideBar';
import { G, Circle } from 'react-native-svg';

const K = 'app.chat.Board.';
export const useBoardOn = () => useConfig(x => (x.cfg.features as any).sharedBoard === true && (x.cfg.features as any).e2ee === true);
type Key = { by: string; enc: Enc };
type View_ = { open: boolean; canDraw: boolean; most: number; hours: number; id?: string; by?: { id: string; name: string }; mine?: boolean; canClose?: boolean; key?: Key | null; want?: string[]; marks?: Sealed[] };
const says = (e: any) => e?.message ?? $t(K + 'failed', 'That did not work. Please try again.');

function useBoard(cid: string, show: (m: string, err?: boolean) => void) {
  const me = useSession(s => s.activeId) ?? ''; const [d, setD] = useState<View_ | null>(null), [err, setErr] = useState(''), [key, setKey] = useState<string | null>(null), [marks, setMarks] = useState<Mark[]>([]), [busy, setBusy] = useState(false);
  const at = `/conv/${encodeURIComponent(cid)}/board`, live = useRealtime(s => s.status === 'live');
  const [fresh, setFresh] = useState<{ ref: string; at: number } | null>(null);      // the line that came in just now: it is drawn as if by hand, with a name at its tip
  const now = useRef({ key: null as string | null, id: '', mine: false, on: true, round: 0 }), asked = useRef(''), given = useRef(new Set<string>());
  const give = useCallback(async (to: string) => {      // a person without the key asks: whoever opened the board answers at once, the others only if nobody did
    const { id, key: k, mine } = now.current; if (!k || to === me || given.current.has(`${id}:${to}`)) return; given.current.add(`${id}:${to}`);
    try {
      if (!mine) { await new Promise(r => setTimeout(r, 3000 + Math.random() * 3000)); if (!now.current.on || now.current.id !== id) return; if (!(await call<View_>('GET', `${at}?peek=true`)).want?.includes(to)) return; }
      const { enc } = await encryptFor(to, keyNote(id, k)); if (now.current.on) await call('POST', `${at}/keys`, { id, to, enc });
    } catch (e) { if (mine) show(says(e), true); }
    finally { setTimeout(() => given.current.delete(`${id}:${to}`), 15_000); }      // they may ask again with a new phone
  }, [at, me]);
  const load = useCallback(async () => {
    const n = ++now.current.round;
    try {
      const v = await call<View_>('GET', at); let k: string | null = null;
      if (v.open && v.key) k = now.current.id === v.id && now.current.key ? now.current.key : readKeyNote(v.id!, await decrypt(v.key.enc, v.key.by, v.key.by === me));
      if (!now.current.on || n !== now.current.round) return; now.current = { ...now.current, key: k, id: v.id ?? '', mine: !!v.mine };
      setErr(''); setD(v); setKey(k); setMarks(k ? (v.marks ?? []).map(x => openMark(v.id!, k!, x)).filter((x): x is Mark => !!x && stays(x, Date.now()) > 0) : []);
      if (v.open && !k && asked.current !== v.id) { asked.current = v.id!; await call('POST', `${at}/want`, { id: v.id }); }
      if (k) v.want?.forEach(give);
    } catch (e) { if (now.current.on && n === now.current.round) setErr(says(e)); }
  }, [at, me, give]);
  useEffect(() => { now.current = { key: null, id: '', mine: false, on: true, round: now.current.round }; asked.current = ''; setD(null); setKey(null); setMarks([]); load(); return () => { now.current.on = false; now.current.key = null; }; }, [load]);
  useEffect(() => {
    const mine = (f: (ev: any) => void) => (ev: any) => { if (ev.convId === cid) f(ev); }, same = (f: (ev: any) => void) => mine(ev => { if (ev.id === now.current.id) f(ev); });
    const off = [onEvent('board.open', mine(load)), onEvent('board.close', mine(load)), onEvent('reconnected', () => { load(); }), onEvent('board.key', same(load)), onEvent('board.want', same(ev => give(ev.userId))),
      onEvent('board.clean', same(() => setMarks([]))), onEvent('board.undo', same(ev => setMarks(l => l.filter(x => !(x.ref === ev.ref && x.by === ev.userId))))),
      onEvent('board.mark', same(ev => { const k = now.current.key, m = k && openMark(now.current.id, k, { ref: ev.ref, by: ev.userId, box: ev.box }); if (m) { setMarks(l => addMark(l, m)); setFresh({ ref: m.ref, at: Date.now() }); } }))];
    return () => off.forEach(f => f());
  }, [cid, load, give]);
  useEffect(() => { if (live && (!d?.open || key)) return; const t = setInterval(load, 5000); return () => clearInterval(t); }, [live, d?.open, key, load]);      // no live connection, or still waiting for the key
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(says(e), true); } finally { setBusy(false); } };
  /** A faded line leaves everybody's page by itself; its author takes it off the server, so the board doesn't fill up with lines nobody sees. */
  const faded = useCallback((m: Mark) => { setMarks(l => l.filter(x => x.ref !== m.ref)); if (m.by === me && now.current.id) call('DELETE', `${at}/marks/${m.ref}?id=${now.current.id}`).catch(() => {}); }, [at, me]);
  return { me, d, err, key, marks, busy, load, fresh, faded,
    open: () => run(async () => { const b = newBoard(), { enc } = await encryptFor(me, keyNote(b.id, b.key)); await call('POST', at, { id: b.id, enc }); await load(); }),
    again: () => run(async () => { await call('POST', `${at}/want`, { id: d!.id }); }),
    add: async (m: Mark) => { const { id, key: k } = now.current; if (!k) return; setMarks(l => addMark(l, m)); try { await call('POST', `${at}/marks`, { id, ref: m.ref, box: sealMark(id, k, m) }); } catch (e) { setMarks(l => l.filter(x => x.ref !== m.ref)); show(says(e), true); } },
    undo: () => run(async () => { const m = lastOf(marks, me); if (!m) return; await call('DELETE', `${at}/marks/${m.ref}?id=${d!.id}`); setMarks(l => l.filter(x => x.ref !== m.ref)); }),
    clean: () => run(async () => { if (!(await confirm({ title: $t(K + 'clean_q', 'Clean the board?'), message: $t(K + 'clean_w', 'Everything on it goes, for everybody.'), ok: $t(K + 'clean', 'Clean the board'), destructive: true }))) return; await call('POST', `${at}/clean`, { id: d!.id }); setMarks([]); }),
    close: () => run(async () => { if (!(await confirm({ title: $t(K + 'close_q', 'Close the board for everybody?'), message: $t(K + 'close_w', 'The drawing is deleted. Save it as a picture first if you want to keep it.'), ok: $t(K + 'close', 'Close the board'), destructive: true }))) return; await call('DELETE', `${at}?id=${d!.id}`); await load(); }) };
}

const ink = () => [ct.small, { fontSize: vfs(15), lineHeight: 22, color: CC.ink }];
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, alignItems: 'center', marginTop: S.sm } as const;
/** One line with its pen: plain, neon (a soft light round a white core) or rainbow; turned round the middle as often as asked. */
function Stroke({ m, p, w, h, night }: { m: Pick<Mark, 'c' | 'w' | 'k' | 'm' | 'ref'>; p: Pt[]; w: number; h: number; night: boolean }) {
  const c = inkOn(m.c, night), t = m.w * w, times = m.m ?? 1; const line = { strokeLinecap: 'round', strokeLinejoin: 'round', fill: 'none' } as const;
  const one = m.k === 'rainbow' ? rainbow(p, parseInt(m.ref.slice(0, 2), 16) * 1.4 || 0, times > 3 ? 12 : 24).map((x, i) => <Path key={i} d={svgD([x.p], w, h)} stroke={x.c} strokeWidth={t} {...line} />)
    : m.k === 'neon' ? (d => <><Path d={d} stroke={c} strokeOpacity={0.19} strokeWidth={t * 3.6} {...line} /><Path d={d} stroke={c} strokeOpacity={0.19} strokeWidth={t * 2} {...line} /><Path d={d} stroke="#fff" strokeWidth={t * 0.75} {...line} /><Path d={d} stroke={c} strokeOpacity={0.55} strokeWidth={t * 0.9} {...line} /></>)(svgD([p], w, h))
      : <Path d={svgD([p], w, h)} stroke={c} strokeWidth={t} {...line} />;
  return times === 1 ? <>{one}</> : <>{Array.from({ length: times }, (_, i) => <G key={i} transform={`rotate(${(i * 360) / times} ${w / 2} ${h / 2})`}>{one}</G>)}</>;
}
const DRAWS = 900, NAMED = 2600;
const Drawn = React.memo(function Drawn({ m, w, h, night = false, live, name, onFaded }: { m: Mark; w: number; h: number; night?: boolean; /** when it came in, while it is still being drawn */ live?: number; name?: string; onFaded?: (m: Mark) => void }) {
  const [now, setNow] = useState(() => Date.now()); const left = stays(m, now), busy = !!live && now - live < NAMED;
  useEffect(() => { if (busy) { const t = setInterval(() => setNow(Date.now()), now - (live ?? 0) < DRAWS ? 33 : 300); return () => clearInterval(t); } if (left === Infinity) return; if (left <= 0) { onFaded?.(m); return; } const t = setTimeout(() => setNow(Date.now()), left > 1000 ? left - 1000 : 90); return () => clearTimeout(t); }, [now, busy, left]);
  const part = busy ? Math.min(1, (now - live!) / DRAWS) : 1, p = part < 1 && !m.s ? m.p.slice(0, Math.max(2, Math.ceil(m.p.length * part))) : m.p, tip = p[p.length - 1], fades = left < 1000 ? Math.max(0, left / 1000) : 1;
  if (!m.s && (m.k || m.m || m.f || live)) return <G opacity={fades}><Stroke m={m} p={p} w={w} h={h} night={night} />{busy && name ? <G><Circle cx={tip[0] * w} cy={tip[1] * h} r={4} fill={inkOn(m.c, night)} /><Rect x={Math.min(tip[0] * w + 8, w - name.length * 7.4 - 14)} y={Math.min(tip[1] * h + 8, h - 22)} width={name.length * 7.4 + 12} height={20} rx={10} fill="#1A1424" /><SvgText x={Math.min(tip[0] * w + 14, w - name.length * 7.4 - 8)} y={Math.min(tip[1] * h + 22, h - 8)} fill="#fff" fontSize={12} fontWeight="700">{name}</SvgText></G> : null}</G>;
  m = night ? { ...m, c: inkOn(m.c, night) } : m;
  return m.s ? <SvgText x={m.p[0][0] * w} y={m.p[0][1] * h} fill={m.c} fontSize={Math.max(0.035, m.w * 4) * w} fontWeight="600">{m.s}</SvgText>
    : <Path d={svgD([m.p], w, h)} stroke={m.c} strokeWidth={m.w * w} strokeLinecap="round" strokeLinejoin="round" fill="none" />;
});

/** The board with its tools. The same in a page and over a call. */
type PenKind = 'plain' | 'neon' | 'rainbow';
export function BoardBody({ cid, rest = 380, onConfirm }: { cid: string; rest?: number; /** opens the page where a new phone is confirmed */ onConfirm?: () => void }) {
  const check = useConfig(x => (x.cfg.features as any).e2eeDeviceCheck === true);
  const { toast, show } = useCToast(); const b = useBoard(cid, show); const win = useWindowDimensions(), { w, h } = boardSize(win.width, win.height, rest); const svg = useRef<any>(null);
  const [pen, setPen] = useState(PENS[0]), [size, setSize] = useState(WIDTHS[0][1]), [words, setWords] = useState<string | null>(null), [saving, setSaving] = useState(false); const line = useRef<Pt[] | null>(null); const [, tick] = useState(0);
  const glow = useSwitch('drawGlow'), own = useEngineValues('drawGlow'), { still, save: slow } = useEngineRun('drawGlow'); const people = useChat(s => s.convs.find(c => c.id === cid)?.members); const [kind, setKind] = useState<PenKind>(own.drawPen as PenKind), [thick, setThick] = useState(own.drawThick), [turns, setTurns] = useState(own.drawMirrors), [fade, setFade] = useState(own.drawFade), [more, setMore] = useState(false);
  const g: Glow | undefined = glow ? { k: kind === 'plain' ? undefined : kind, m: turns, f: fade || undefined } : undefined, wide = glow ? thick / 220 : size;
  const snap = useSnap(), draws = !!b.key && !!b.d?.canDraw, st = useRef({ pen, size: wide, words, w, h, draws, add: b.add, me: b.me, g, snap }); st.current = { pen, size: wide, words, w, h, draws, add: b.add, me: b.me, g, snap };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => st.current.draws, onMoveShouldSetPanResponder: () => st.current.draws, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { st.current.snap.now(); line.current = [spot(e)]; tick(x => x + 1); },
    onPanResponderMove: e => { if (!line.current || st.current.words !== null) return; line.current.push(spot(e)); tick(x => x + 1); },
    onPanResponderRelease: () => { const p = line.current, c = st.current; line.current = null; tick(x => x + 1); if (!p) return; const give = (q: Pt[]) => { line.current = null; tick(x => x + 1); const m = makeMark(c.me, c.pen, c.size, q, c.words ?? undefined, c.g && { ...c.g, t: Date.now() }); if (m) { c.add(m); if (c.words !== null) setWords(null); } }; if (c.words !== null) give(p); else c.snap.go(p, RATIO, q => { line.current = q; tick(x => x + 1); }, give); },
    onPanResponderTerminate: () => { line.current = null; tick(x => x + 1); },
  })).current;
  function spot(e: any): Pt { const c = st.current; return [Math.max(0, Math.min(1, e.nativeEvent.locationX / c.w)), Math.max(0, Math.min(1, e.nativeEvent.locationY / c.h))]; }
  const save = async () => {
    if (saving) return; setSaving(true);
    try { const png = await new Promise<string>((ok, no) => { if (!svg.current?.toDataURL) return no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))); const t = setTimeout(() => no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))), 10_000); svg.current.toDataURL((x: string) => { clearTimeout(t); ok(x.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')); }, { width: 1200, height: 1600 }); });
      if (await savePng(png, 'board')) show($t(K + 'saved', 'Picture saved')); } catch (e) { show(says(e), true); } finally { setSaving(false); }
  };
  const { d, key, marks, busy } = b; const night = isNight(marks, glow && line.current && words === null ? kind : undefined), paper = night ? NIGHT : PAPER;
  if (!d) return b.err ? <CCard><Text style={ink()}>{b.err}</Text><CBtn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={b.load} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></CCard> : <Text style={ct.small}>{$t(K + 'loading', 'One moment…')}</Text>;
  if (!d.open) return <><CCard><Text style={ink()}>{$t(K + 'intro', 'Draw together. Everybody in this chat can add lines and words at the same time.')}</Text><Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'sealed', 'The drawing is encrypted. LoopVib never sees it. It goes when you close the board, or after {n} hours without a new line.').replace('{n}', String(d.hours))}</Text>
    {d.canDraw ? <CBtn title={$t(K + 'open', 'Open a board')} disabled={busy} onPress={b.open} style={{ marginTop: S.md, alignSelf: 'flex-start' }} /> : <Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'no_write', 'You can look here, but only people who can write in this chat open a board.')}</Text>}</CCard>{toast}</>;
  if (!key) return <><CCard><Text style={ink()}>{$t(K + 'waiting', 'Waiting for the key to this board.')}</Text><Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'waiting_w', '{a} opened it. Your phone gets the key from them, or from somebody who has the board open now.').replace('{a}', d.by?.name || $t(K + 'somebody', 'Somebody'))}</Text>{check ? <Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'confirm_first', 'Only confirmed phones get the key. If this phone is new, confirm it first.')}</Text> : null}<View style={row}>{check && onConfirm ? <CBtn small title={$t(K + 'confirm_go', 'Confirm this phone')} onPress={onConfirm} /> : null}<CBtn small kind="ghost" title={$t(K + 'ask', 'Ask again')} disabled={busy} onPress={b.again} />{d.canClose ? <CBtn small kind="ghost" title={$t(K + 'close', 'Close the board')} disabled={busy} onPress={b.close} /> : null}</View></CCard>{toast}</>;
  return <View style={{ alignItems: 'center' }}>
    <View {...pan.panHandlers} accessible accessibilityRole="image" accessibilityLabel={$t(K + 'label', 'Shared board, {n} lines and words').replace('{n}', String(marks.length))} style={{ width: w, height: h, borderRadius: 16, overflow: 'hidden', backgroundColor: paper, borderWidth: 1, borderColor: CC.line, ...(Platform.OS === 'web' ? { touchAction: 'none', userSelect: 'none' } as any : {}) }}>
      <View pointerEvents="none"><Svg ref={svg} width={w} height={h}><Rect x={0} y={0} width={w} height={h} fill={paper} />{marks.map(m => <Drawn key={m.ref} m={m} w={w} h={h} night={night} live={glow && !still && !slow && b.fresh?.ref === m.ref ? b.fresh.at : undefined} name={glow ? people?.find(x => x.id === m.by)?.name.split(' ')[0] : undefined} onFaded={b.faded} />)}
        {line.current && words === null ? glow && line.current.length > 1 ? <Stroke m={{ c: pen, w: wide, k: g?.k, m: g?.m, ref: '00' }} p={line.current} w={w} h={h} night={night} /> : <Path d={svgD([line.current], w, h)} stroke={pen} strokeWidth={wide * w} strokeLinecap="round" strokeLinejoin="round" fill="none" /> : null}</Svg></View></View>
    <View style={{ width: w }}>
      {draws ? <><View style={row}>{PENS.map((c, i) => <Pressable key={c} onPress={() => setPen(c)} accessibilityRole="button" accessibilityLabel={`${$t('app.lib.colourName.pen', 'Pen colour')} ${i + 1}: ${colourName(c)}`} accessibilityState={{ selected: pen === c }} hitSlop={6} style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: pen === c ? 3 : 1, borderColor: pen === c ? CC.teal : CC.inkSoft }} />)}</View>
        {glow ? <><View style={row}>{([['plain', $t(K + 'marker', 'Marker')], ['neon', $t(K + 'neon', 'Neon')], ['rainbow', $t(K + 'rainbow', 'Rainbow')]] as [PenKind, string][]).map(([k, l]) => <CChip key={k} label={l} active={kind === k} onPress={() => setKind(k)} />)}<CChip label={$t(K + 'more', 'More')} active={more} onPress={() => setMore(!more)} /></View>
          <SlideBar label={$t(K + 'thick', 'Thickness')} min={2} max={18} step={1} unit="" color={CC.teal} value={thick} onChange={setThick} />
          {more ? <><SlideBar label={$t(K + 'mirrors', 'Mirrors')} min={1} max={10} step={1} unit="" color={CC.teal} value={turns} onChange={setTurns} /><SlideBar label={$t(K + 'fades', 'Fades after')} min={0} max={20} step={1} unit=" s" color={CC.teal} value={fade} onChange={setFade} /><Text style={ct.small}>{fade ? $t(K + 'fades_why', 'Your lines fade for everybody. Words stay.') : $t(K + 'stays_why', 'Your lines stay until somebody takes them away.')}</Text></> : null}</> : null}
        <View style={row}>{(glow ? [] : WIDTHS).map(([n, s]) => <CChip key={n} label={n} active={size === s} onPress={() => setSize(s)} />)}<CChip label={$t(K + 'words', 'Words')} active={words !== null} onPress={() => setWords(words === null ? '' : null)} /></View>
        {words !== null ? <View style={{ marginTop: S.sm }}><CInput value={words} onChangeText={setWords} maxLength={MAX_WORDS} placeholder={$t(K + 'write', 'Write here, then tap the board')} /></View> : <SnapBar snap={snap} as={CChip} onKeep={raw => { const was = lastOf(marks, b.me), m = was && makeMark(b.me, was.c, was.w, raw); if (m) void b.undo().then(() => b.add(m)); }} />}</> : <Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'look', 'You can look. Only people who can write in this chat can draw.')}</Text>}
      <View style={row}>{draws ? <CBtn small kind="ghost" title={$t(K + 'undo', 'Undo')} disabled={busy || !lastOf(marks, b.me)} onPress={b.undo} /> : null}<CBtn small kind="ghost" title={$t(K + 'save', 'Save as a picture')} disabled={saving || !marks.length} onPress={save} />
        {d.mine ? <CBtn small kind="ghost" title={$t(K + 'clean', 'Clean the board')} disabled={busy || !marks.length} onPress={b.clean} /> : null}{d.canClose ? <CBtn small kind="ghost" title={$t(K + 'close', 'Close the board')} disabled={busy} onPress={b.close} /> : null}</View>
      <Text style={[ct.small, { marginTop: S.sm }]}>{$t(K + 'by', 'Opened by {a}. Encrypted: LoopVib never sees the drawing.').replace('{a}', d.mine ? $t(K + 'you', 'you') : d.by?.name || $t(K + 'somebody', 'Somebody'))}</Text></View>{toast}</View>;
}

function SharedBoardScreen({ route, navigation }: any) {
  const on = useBoardOn(), cid = String(route?.params?.convId ?? '');
  return <CScreen><CHeader title={$t(K + 'title', 'Shared board')} />{on && cid ? <BoardBody cid={cid} onConfirm={() => navigation.navigate('Devices')} /> : <Text style={ct.small}>{$t(K + 'off', 'The board isn’t open here now.')}</Text>}</CScreen>;
}
export const SharedBoard = withVault('SharedBoard', SharedBoardScreen);

/** Over a call: the call goes on behind it. */
export function BoardOver({ cid, onClose }: { cid: string; onClose: () => void }) {
  const ins = useSafeAreaInsets(); useEffect(() => { const s = BackHandler.addEventListener('hardwareBackPress', () => { onClose(); return true; }); return () => s.remove(); }, [onClose]);
  return <View accessibilityViewIsModal style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 50, elevation: 50, backgroundColor: CC.bg, paddingTop: ins.top + S.sm }}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: S.md, marginBottom: S.sm }}><Text accessibilityRole="header" style={ct.h3}>{$t(K + 'title', 'Shared board')}</Text><CBtn small kind="ghost" title={$t(K + 'to_call', 'Back to the call')} onPress={onClose} /></View>
    <ScrollView contentContainerStyle={{ padding: S.md, paddingBottom: ins.bottom + S.lg }} keyboardShouldPersistTaps="handled"><BoardBody cid={cid} rest={400} /></ScrollView></View>;
}

/** In a chat: says that a board is open now. One small question when the chat opens, then the live events. */
export function BoardBar({ convId }: { convId: string }) {
  const on = useBoardOn(), nav = useNavigation<any>(); const [by, setBy] = useState<string | null>(null);
  useEffect(() => {
    if (!on) return setBy(null); let live = true; setBy(null); const look = () => { call<View_>('GET', `/conv/${encodeURIComponent(convId)}/board?peek=true`).then(v => { if (live) setBy(v.open ? v.by?.name ?? '' : null); }).catch(() => {}); }; look();
    const off = [onEvent('board.open', ev => { if (ev.convId === convId) setBy(String(ev.name ?? '')); }), onEvent('board.close', ev => { if (ev.convId === convId) setBy(null); }), onEvent('reconnected', look)]; return () => { live = false; off.forEach(f => f()); };
  }, [on, convId]);
  if (!on || by === null) return null;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingHorizontal: S.md, paddingVertical: S.xs }}><Text style={[ct.small, { flex: 1 }]}>{$t(K + 'bar', '{a} opened a board').replace('{a}', by || $t(K + 'somebody', 'Somebody'))}</Text><CBtn small kind="ghost" title={$t(K + 'bar_go', 'Draw together')} onPress={() => nav.navigate('SharedBoard', { convId })} /></View>;
}
