// Help in a one-to-one Hush chat (owner's yes, 26 Dec 2026; every one OFF). It looks only at what is on this phone already: the words in the box and the messages of this
// chat. Nothing is sent, nothing is kept. One line at a time, over the box; the most important one wins. A friend's hours are shown only after that friend said yes.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { clockTime, date } from '../../lib/locale';
import { CChip, CRow, CToggle, ct } from '../../chat/ui';
import { S } from '../../theme/tokens';
import { apology, begins, isSorry, openerFor, openPlan, privateBits, usualHours } from '../lib/core';
import { chooseHandy, handyNum, useHandy, useHandyStore } from '../store';
import { Strip, type Act } from './Strip';

const K = 'app.handy.live.', DAY = 86_400_000;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
type M = { id: string; from: string; text: string; plain?: string | null; kind: string; at: number; deleted?: boolean; pending?: boolean };
type P = { c: { id: string; title: string; members: { id: string; name: string }[] }; msgs: M[]; txt: string; setTxt: (v: string) => void; sealed: boolean; plain: boolean; expSec: number; setExpSec: (n: number) => void; later: ((at: number) => void) | null; show: (m: string, bad?: boolean) => void; navigation: any };
const BIT: Record<string, string> = { 'a code': 'This has a code in it', 'a payment or mail address': 'This has a payment or mail address in it', 'an account number': 'This has an account number in it', 'a password': 'Better not send a password', 'an address': 'This has an address in it' };
const AFTER: Record<number, string> = { 3600: 'Gone after 1 hour', 86400: 'Gone after 1 day', 604800: 'Gone after 7 days' };
const OPEN: Record<string, string> = { 'write the date': 'write the date', 'name the place': 'name the place', 'give a time': 'give a time', 'say when': 'say when', 'say which': 'say which', 'say who': 'say who', 'say what': 'say what' };
const PART: Record<string, string> = { 'Says sorry': 'says sorry', 'Names what happened': 'names what happened', 'Offers to put it right': 'offers to put it right', 'Has no "but"': 'has no “but”' };
const key = (x: string) => x.toLowerCase().replace(/[^a-z]+/g, '_').replace(/^_|_$/g, '');

/** The box after a short rest, so that a line does not jump up while somebody is still typing. */
function useRest(v: string, ms = 900) { const [x, setX] = useState(v); useEffect(() => { if (!v) { setX(''); return; } const t = setTimeout(() => setX(v), ms); return () => clearTimeout(t); }, [v]); return x; }

export function ChatHelp({ c, msgs, txt, setTxt, sealed, plain, expSec, setExpSec, later, show, navigation }: P) {
  const vanish = useHandy('chat-should-this-vanish'), sleep = useHandy('chat-let-them-sleep'), day = useHandy('chat-which-day'), sorry = useHandy('chat-good-apology'), first = useHandy('chat-long-silence-opener'), rhythm = useHandy('chat-reply-rhythm');
  const f = c.members[0], name = f?.name?.split(' ')[0] || c.title; const [w, setW] = useState<{ ok: string[]; wakes: number | null } | null>(null); const [done, setDone] = useState<string[]>([]); const rest = useRest(txt); const mine = useRef<string | null>(null);
  useEffect(() => { if (!(sleep || rhythm) || !f?.id || !online()) return; let live = true; call<{ ok: string[]; wakes: number | null }>('GET', `/handy/with/${encodeURIComponent(f.id)}`).then(r => { if (live) setW(r); }).catch(() => {}); return () => { live = false; }; }, [sleep, rhythm, f?.id]);
  // "Gone after 1 hour" was chosen here for one message only: when that message is out, the chat is as it was.
  const newest = useMemo(() => [...msgs].reverse().find(m => m.from === 'me')?.id ?? '', [msgs]); useEffect(() => { if (mine.current !== null && mine.current !== newest) { mine.current = null; setExpSec(0); } }, [newest]);
  useEffect(() => { if (!txt && mine.current !== null) { mine.current = null; setExpSec(0); } }, [txt]);      // sent, or taken out of the box: the next message is an ordinary one
  const last = msgs[msgs.length - 1], quiet = last ? (Date.now() - last.at) / DAY : 0;
  const hours = useMemo(() => { if (!rhythm || !w?.ok.includes('chat-reply-rhythm') || last?.from !== 'me' || Date.now() - last.at > DAY) return null; const t = msgs.filter(m => m.from !== 'me' && m.kind !== 'system').slice(-80); if (t.length < 10) return null; const h = usualHours(t.map(m => new Date(m.at).getHours())); return h.length && h[0][1] >= 3 ? h[0][0] : null; }, [rhythm, w, last?.id, msgs.length]);
  const say = (id: string, tag: string, big: string, sub: string | undefined, acts?: Act[], icon?: any, more?: React.ReactNode) => <Strip key={tag} side="hush" id={id} icon={icon} navigation={navigation} big={big} sub={sub} acts={acts} onClose={() => setDone(x => [...x, tag])}>{more}</Strip>;
  const x = rest.trim(), new_ = (tag: string) => !done.includes(tag);
  if (plain && x) {
    const bit = vanish && !sealed && !expSec ? privateBits(x)[0] : undefined; if (bit && new_('v:' + bit.what)) return say('chat-should-this-vanish', 'v:' + bit.what, $t(`${K}bit_${key(bit.what)}`, BIT[bit.what]), bit.sec ? $t(K + 'bit_words', 'It can go away by itself. Somebody could still save a copy.') : $t(K + 'bit_never', 'Say it on a call instead. Nobody from LoopVib ever asks for it.'),
      bit.sec ? [{ label: $t(`${K}after_${bit.sec}`, AFTER[bit.sec]), main: true, on: () => { mine.current = newest; setExpSec(bit.sec); show($t(K + 'one_only', 'Only this message goes away')); } }] : undefined, bit.sec ? 'clock' : 'shield');
    if (sleep && later && w?.wakes && w.wakes > Date.now() && new_('s')) { const at = w.wakes; return say('chat-let-them-sleep', 's', fill($t(K + 'asleep', '{name} is asleep now'), { name }), fill($t(K + 'asleep_words', 'Your message can arrive at {time}, without waking anybody.'), { time: clockTime(at) }), [{ label: fill($t(K + 'send_at', 'Send at {time}'), { time: clockTime(at) }), main: true, on: () => later(at) }], 'clock'); }
    if (sorry && isSorry(x) && x.split(/\s+/).length > 3 && new_('a')) { const no = apology(x).filter(p => !p[1]).map(p => p[0]); if (no.length) return say('chat-good-apology', 'a', $t(K + 'sorry', 'A good sorry has four things'), fill($t(K + 'sorry_words', 'Not there yet: {parts}'), { parts: no.map(p => $t(`${K}part_${key(p)}`, PART[p])).join(', ') }),
      no.includes('Offers to put it right') ? [{ label: $t(K + 'sorry_add', 'Add: Let me put it right.'), on: () => setTxt(`${txt.trim().replace(/([^.!?])$/, '$1.')} ${$t(K + 'sorry_line', 'Let me put it right.')}`) }] : undefined, 'heart'); }
    const open = day ? openPlan(x) : []; if (open.length && new_('d:' + open[0][0])) { const tom = open.find(p => p[0] === 'tomorrow'); const d = date(Date.now() + DAY, { weekday: 'long', day: 'numeric', month: 'short' });
      return say('chat-which-day', 'd:' + open[0][0], $t(K + 'plan', 'Is the plan clear?'), open.slice(0, 3).map(p => `“${p[0]}”: ${$t(`${K}open_${key(p[1])}`, OPEN[p[1]])}`).join(' · '), tom ? [{ label: fill($t(K + 'add_day', 'Add {day}'), { day: d }), main: true, on: () => setTxt(txt.replace(/\btomorrow\b/i, m => `${m} (${d})`)) }] : undefined, 'calendar'); }
  }
  if (plain && !txt && last && first && quiet > handyNum('chat-long-silence-opener', 60) && new_('o')) return say('chat-long-silence-opener', 'o', fill($t(K + 'long_ago', 'You last wrote on {day}'), { day: date(last.at) }), $t(K + 'long_words', 'Three easy ways to begin. Tap one and change it.'), undefined, 'chat',
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{openerFor(quiet, '').map(l => <CChip key={l} label={l} onPress={() => setTxt(l)} />)}</View>);
  if (hours !== null && !txt && new_('r')) return say('chat-reply-rhythm', 'r', fill($t(K + 'rhythm', '{name} usually answers around {time}'), { name, time: clockTime(new Date(new Date().setHours(hours, 0, 0, 0))) }), $t(K + 'rhythm_words', 'From this chat, and because your friend said yes to it.'), undefined, 'clock');
  return null;
}

/** In the settings of a chat: who begins after a long quiet. Counted from the messages on this phone; only this person sees it. */
export function WhoBegins({ msgs, name }: { msgs: { at: number; from: string; kind: string }[]; name: string }) {
  const on = useHandy('chat-who-writes-first'); const [a, b] = useMemo(() => (on ? begins(msgs.filter(m => m.kind !== 'system').map(m => ({ at: m.at, me: m.from === 'me' }))) : [0, 0]), [on, msgs]); if (!on || a + b < 6) return null;
  const k = a / (a + b), both = k > 0.3 && k < 0.7; return <View accessible style={{ paddingVertical: S.sm, gap: 2 }}><Text style={[ct.small, { fontWeight: '700' }]}>{both ? $t(K + 'both_ways', 'You both begin') : fill(k >= 0.7 ? $t(K + 'you_begin', 'Mostly you begin') : $t(K + 'they_begin', 'Mostly {name} begins'), { name })}</Text><Text style={ct.small}>{fill($t(K + 'begins', 'You began {a} of {n} talks. Only you see this.'), { a, n: a + b })}</Text></View>;
}

/** The two things a friend may only see after my yes. Shown in the settings of a chat, so the choice stands where it matters; it counts for all friends. */
export function FriendsMay({ show }: { show: (m: string, bad?: boolean) => void }) {
  const a = useHandy('chat-reply-rhythm'), b = useHandy('chat-let-them-sleep'); const ok = useHandyStore(s => s.got?.ok); if ((!a && !b) || !ok) return null;
  const row = (id: string, title: string, sub: string) => <CRow key={id} icon="clock" title={title} sub={sub} right={<CToggle value={ok.includes(id)} label={title} onChange={v => { chooseHandy(id, { ok: v }).catch(e => show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), true)); }} />} />;
  return <>{a ? row('chat-reply-rhythm', $t(K + 'may_rhythm', 'Friends see when I usually answer'), $t(K + 'may_rhythm_words', 'Worked out on their phone, from our chat only')) : null}{b ? row('chat-let-them-sleep', $t(K + 'may_sleep', 'Friends see that I am asleep'), $t(K + 'may_sleep_words', 'During your quiet hours. Then they can let a message wait')) : null}</>;
}
