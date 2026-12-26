// Live engines of the home part that open inside a chat (owner 26 Dec 2026, OFF): two kites, the candles of a birthday shared there, and the story lamp of a voice note. All of them close when the chat is covered by its lock.
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, useWindowDimensions, View } from 'react-native';
import type { Conv } from '../../../chat/useChat';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { fits, kiteFrom, KITES, kiteOf, type Kite } from '../../../lib/live27/homeReal';
import { onEvent, rtSend } from '../../../lib/realtime';
import { festivalOf } from '../../../theme/festivalLook';
import { C, S, T } from '../../../theme/tokens';
import { Btn, Chip, Row } from '../../UI';
import { useCovered } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
import { Candles } from './home';
import { homeWords } from './homeWords';
import { Over } from './roadChat';
const K = 'app.components.engines.live27.home.';
const HUES = ['Red', 'Green', 'Violet'];
/** A page in the colours of the app on the dark cover; it scrolls on a small phone. */
const Sheet = ({ children }: { children: React.ReactNode }) => { const h = useWindowDimensions().height; return <ScrollView style={{ maxHeight: h * 0.8, flexGrow: 0, backgroundColor: C.bg, borderRadius: 18 }} contentContainerStyle={{ padding: S.md, gap: S.md }}>{children}</ScrollView>; };
/** Two known people, the switch, the live line and a kite festival today. */
const useKites = (c: Conv) => { const on = useSwitch('kiteDuel'), live = useSwitch('realtime'), day = useConfig(s => fits(festivalOf(s.cfg), KITES)); return on && live && day && !c.group && !c.request && !c.self && !!c.members[0]?.id; };
/** The friend's kite; without a word for three seconds it is gone. */
const useTheirs = (cid: string, uid?: string) => {
  const [k, setK] = useState<(Kite & { t: number }) | null>(null); useEffect(() => { setK(null); const off = onEvent('kite', e => { const q = e.convId === cid && e.userId === uid ? kiteFrom(e) : null; if (q) setK({ ...q, t: Date.now() }); }); const t = setInterval(() => setK(a => (a && Date.now() - a.t > 3000 ? null : a)), 1000); return () => { off(); clearInterval(t); }; }, [cid, uid]); return k;
};
function KitePage({ c, onClose }: { c: Conv; onClose: () => void }) {
  const p = c.members[0], there = useTheirs(c.id, p.id), covered = useCovered(), mine = useRef<Kite>({ x: 0.3, y: 0.4, w: 0, n: 0, c: 0 }); const [was, setWas] = useState(false), [col, setCol] = useState(-1), say = homeWords().drawn; useEffect(() => { if (there) setWas(true); }, [!!there]);      // eslint-disable-line react-hooks/exhaustive-deps
  const tell = () => rtSend({ type: 'kite', convId: c.id, ...mine.current }); useEffect(() => { if (covered) return; tell(); const t = setInterval(tell, 1200); return () => clearInterval(t); }, [c.id, covered]);      // eslint-disable-line react-hooks/exhaustive-deps
  return <Over title={$t(K + 'kites', 'Kite duel')} onClose={onClose}><LivePhoto bare engine="kiteDuel" navigation={null} real={{ data: { friend: { name: p.name }, there: there ? { x: there.x, y: there.y, w: there.w, n: there.n, c: there.c } : null, col }, look: true }} onAct={(n, v) => { const k = n === 'kite' ? kiteOf(v) : null; if (k && !covered) { mine.current = k; tell(); } }} />
    <Text accessibilityLiveRegion="polite" style={{ color: '#fff', textAlign: 'center' }}>{(there ? $t(K + 'kite_there', '{name} is flying with you') : was ? $t(K + 'kite_left', '{name} let go. You fly on with a practice kite.') : $t(K + 'kite_wait', 'Waiting for {name}. They see it when this chat is open.')).replace('{name}', p.name)}</Text>
    <View style={{ flexDirection: 'row', justifyContent: 'center', flexWrap: 'wrap', gap: 6 }}>{HUES.map((x, i) => <Chip key={x} label={say[x]} active={col === i} onPress={() => setCol(i)} />)}</View></Over>;
}
/** In the settings of a chat. */
export function KiteDoor({ c }: { c: Conv }) {
  const on = useKites(c), [open, setOpen] = useState(false); if (!on) return null;
  return <><Row icon="send" title={$t(K + 'kites', 'Kite duel')} sub={$t(K + 'kites_sub', 'Cross your strings in one sky')} onPress={() => setOpen(true)} />{open ? <KitePage c={c} onClose={() => setOpen(false)} /> : null}</>;
}
/** In the open chat: the other one is flying. */
export function KiteInvite({ c }: { c: Conv }) { return useKites(c) ? <Invite c={c} /> : null; }
function Invite({ c }: { c: Conv }) {
  const there = useTheirs(c.id, c.members[0].id), [open, setOpen] = useState(false);
  return <>{there && !open ? <Btn small kind="ghost" icon="send" title={$t(K + 'kite_invite', '{name} is flying a kite. Join in').replace('{name}', c.members[0].name)} onPress={() => setOpen(true)} /> : null}{open ? <KitePage c={c} onClose={() => setOpen(false)} /> : null}</>;
}
/** On a birthday somebody shared with this chat, on the day itself. */
export function CandleDoor({ name }: { name: string }) {
  const on = useSwitch('candleBlow'), [open, setOpen] = useState(false); if (!on) return null;
  return <><Btn small kind="ghost" icon="gift" title={$t(K + 't_candles', 'Blow the candles')} onPress={() => setOpen(true)} style={{ marginTop: 8 }} />{open ? <Over title={$t(K + 't_candles', 'Blow the candles')} onClose={() => setOpen(false)}><Sheet><Candles navigation={null} name={name} look /></Sheet></Over> : null}</>;
}
/** While a voice note plays. `at`: where it is, 0 to 1; null = it isn't playing. */
export function StoryLamp({ sec, at }: { sec: number; at: number | null }) { return <Sheet><LivePhoto engine="storyLamp" navigation={null} real={{ data: { sec }, look: true }} at={at} /><Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'lamp_why', 'You choose the story of the shadows. The voice is the note itself.')}</Text></Sheet>; }
