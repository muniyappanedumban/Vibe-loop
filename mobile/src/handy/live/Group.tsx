// Help in a Hush group (owner's yes, 26 Dec 2026; every one OFF): what was agreed, a new member without an answer, one person who does all the work, and for admins a group
// that talks about something else or is too busy. Worked out on the phone from what is on it; nothing is sent. A message that races through many groups is slowed by the server.
import React, { useMemo, useState } from 'react';
import { t as $t } from '../../lib/config';
import { S } from '../../theme/tokens';
import { carries, newcomer, offTopic, perDay, proposal, readShare, roomsFor } from '../lib/core';
import { words } from '../lib/base';
import { handyNum, useHandy } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', DAY = 86_400_000;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
type M = { id: string; from: string; text: string; plain?: string | null; kind: string; at: number; deleted?: boolean; sendAt?: number | null };
const lines = (m: M[]) => m.filter(x => !x.deleted && (x.kind === 'text' || x.kind === 'system')).map(x => ({ id: x.id, from: x.from, text: x.plain ?? x.text ?? '', at: x.at, note: x.kind === 'system' }));

/** Over the box of a group chat. */
export function GroupHelp({ msgs, people, nameOf, txt, setTxt, onReply, navigation }: { msgs: M[]; people: number; nameOf: (id: string) => string | undefined; txt: string; setTxt: (v: string) => void; onReply: (id: string, text: string) => void; navigation: any }) {
  const agree = useHandy('group-we-agreed'), welcome = useHandy('group-newcomer-welcome'); const [done, setDone] = useState<string[]>([]); const newest = msgs[msgs.length - 1]?.id;
  const [a, n] = useMemo(() => { if (!agree && !welcome) return [null, null]; const l = lines(msgs.slice(-60)); return [agree ? proposal(l.filter(x => Date.now() - x.at < 3 * DAY), people) : null, welcome ? newcomer(l, nameOf, Date.now(), handyNum('group-newcomer-welcome', 20)) : null]; }, [agree, welcome, newest, msgs.length, people]);
  if (txt) return null; const close = (id: string) => () => setDone(x => [...x, id]);
  if (n && !done.includes(n.id)) { const first = n.name.split(' ')[0]; return <Strip key={n.id} side="hush" id="group-newcomer-welcome" icon="users" navigation={navigation} onClose={close(n.id)} big={fill($t(K + 'new_here', '{name} is new and has no answer yet'), { name: first })} sub={$t(K + 'new_words', 'One friendly line is enough.')} acts={[{ label: $t(K + 'say_hello', 'Say hello'), main: true, on: () => { onReply(n.id, fill($t(K + 'welcome', 'Welcome, {name}! '), { name: first })); close(n.id)(); } }]} />; }
  if (a?.decided && !done.includes(a.id)) return <Strip key={a.id} side="hush" id="group-we-agreed" icon="check" navigation={navigation} onClose={close(a.id)} big={$t(K + 'agreed', 'It looks decided')} sub={`“${a.x.slice(0, 80)}” · ${fill($t(K + 'agreed_words', '{y} for it, {n} against'), { y: a.yes, n: a.no })}`} acts={[{ label: $t(K + 'write_down', 'Write it down'), main: true, on: () => { setTxt(fill($t(K + 'decided', 'Decided: {what}'), { what: a.x.replace(/\?\s*$/, '').slice(0, 200) })); close(a.id)(); } }]} />;
  return null;
}
/** On the shared checklists: one person has done far more than a fair share. Said kindly, and with who could go next. */
export function WorkHelp({ items, names, navigation }: { items: { done: boolean; by: string | null }[]; names: Record<string, string>; navigation: any }) {
  const on = useHandy('group-who-does-the-work'); const w = useMemo(() => { if (!on) return null; const n: Record<string, number> = Object.fromEntries(Object.keys(names).map(x => [x, 0])); for (const i of items) if (i.done && i.by && names[i.by]) n[i.by]++; return carries(Object.entries(n)); }, [on, items, names]);
  if (!w?.one || w.all < 6) return null; return <Strip id="group-who-does-the-work" icon="heart" navigation={navigation} style={{ marginTop: S.md }} big={fill($t(K + 'carries', '{name} did {n}% of it'), { name: names[w.one], n: Math.round(w.share * 100) })} sub={fill($t(K + 'carries_words', 'A thank you is nice. Next could be {name}.'), { name: w.next && w.next !== w.one ? names[w.next] : $t(K + 'somebody', 'somebody else') })} />;
}
/** On the group's page, for admins: half the talk is about something else, or there is so much of it that people stop reading. */
export function GroupCare({ msgs, about, admin, navigation }: { msgs: M[]; about: string; admin: boolean; navigation: any }) {
  const offOn = useHandy('group-off-topic-meter'), bigOn = useHandy('group-too-big-to-talk');
  const r = useMemo(() => {
    if (!admin || (!offOn && !bigOn)) return null; const l = lines(msgs).filter(x => !x.note && Date.now() - x.at < 7 * DAY), day = bigOn ? perDay(l.map(x => x.at)) : 0; if (day && roomsFor(day) > 1) return { big: true, day: Math.round(day), rooms: roomsFor(day), read: Math.round(readShare(day) * 100) };
    const w = [...new Set(words(about).filter(x => x.length > 3))], said = l.map(x => x.text).filter(x => x.split(/\s+/).length > 2).slice(-40); if (!offOn || w.length < 3 || said.length < 12) return null; const o = offTopic(w, said); return o.off > o.on ? { big: false, off: Math.round((o.off / said.length) * 100) } : null;
  }, [msgs, about, admin, offOn, bigOn]); if (!r) return null;
  return r.big ? <Strip side="hush" id="group-too-big-to-talk" icon="users" navigation={navigation} big={fill($t(K + 'too_busy', 'About {n} messages a day'), { n: r.day! })} sub={fill($t(K + 'too_busy_words', 'A member reads about {p}% of them. {k} rooms would be calmer: see Rooms & plans below.'), { p: r.read!, k: r.rooms! })} />
    : <Strip side="hush" id="group-off-topic-meter" icon="comment" navigation={navigation} big={fill($t(K + 'off_topic', '{n}% of the talk is about something else'), { n: r.off! })} sub={$t(K + 'off_topic_words', 'A second room for it keeps this one easy to follow: see Rooms & plans below.')} />;
}
