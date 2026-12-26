// The live photos that show something real of the person (owner 26 Dec 2026, all OFF; backend app/engines27.py): their week, a ticket they saved, a voice note, the photos of a chat.
// They use what the app has already and store nothing. The last two open in place, inside the chat, so what locks the chat locks them too, and they are for looking only.
import React, { useEffect, useRef, useState } from 'react';
import { Image, Platform, Text, View } from 'react-native';
import { call, useSession } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { shownLang } from '../../lib/config';
import { bakeFrag, PLAIN } from '../../lib/glBake';
import { madeFrom } from '../../lib/mineMark';
import { monthsOf, weekOf, type Photo } from '../../lib/liveReal';
import { date } from '../../lib/locale';
import { picture } from '../../lib/picture';
import { C, S, T } from '../../theme/tokens';
import { ListLoading } from '../ListStates';
import { Btn, Row } from '../UI';
import { LivePhoto } from './LivePhoto';
const K = 'app.components.engines.LiveReal.';
export const Failed = ({ text, again }: { text: string; again: () => void }) => <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{text}</Text><Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={again} /></View>;
export function useOnce<X>(path: string | null): { d: X | null; err: string; again: () => void } {
  const [d, setD] = useState<X | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0);
  useEffect(() => { if (!path) return; let on = true; setErr(''); call<X>('GET', path).then(x => { if (on) setD(x); }).catch(e => { if (on) setErr(e?.message ?? ''); }); return () => { on = false; }; }, [path, n]);
  return { d, err, again: () => setN(x => x + 1) };
}

/** The last seven days as a glow (needs weekRecap): how much I wrote and posted each day, for my eyes. */
export function WeekAura({ navigation }: any) {
  const { d, err, again } = useOnce<{ week?: { d: number; n: number }[] }>(`/me/week-recap?days=true&tz=${-new Date().getTimezoneOffset()}`);
  if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  const names = [$t(K + 'mon', 'Mon'), $t(K + 'tue', 'Tue'), $t(K + 'wed', 'Wed'), $t(K + 'thu', 'Thu'), $t(K + 'fri', 'Fri'), $t(K + 'sat', 'Sat'), $t(K + 'sun', 'Sun')], week = weekOf(d.week, names);
  return week ? <LivePhoto engine="weekAura" navigation={navigation} real={{ data: { week } }} /> : <Text style={T.small}>{$t(K + 'no_week', 'Nothing yet this week. Write to a friend or post something, and your week starts to glow.')}</Text>;
}

type Tix = { id: string; frm: string; to: string; title: string; start: number; seat: string };
/** A ticket from My tickets (needs travelTickets) as a small shiny keepsake. The booking code never goes on it. */
export function LivingTicket({ navigation, route }: any) {
  const side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const { d, err, again } = useOnce<{ ahead: Tix[]; past: Tix[] }>(`/travel/tickets?side=${side}`); const name = useSession(s => s.accounts.find(a => a.id === s.activeId)?.name ?? ''); const [id, setId] = useState<string | null>(route?.params?.ticket ?? null);
  if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  const all = [...d.ahead, ...d.past].filter(x => x.frm || x.title), x = all.find(q => q.id === id) ?? all[0];
  if (!x) return <View style={{ gap: S.sm }}><Text style={T.small}>{$t(K + 'no_ticket', 'Save a ticket in My tickets first. It can shine here then.')}</Text><Btn title={$t(K + 'my_tickets', 'My tickets')} onPress={() => navigation.navigate('TripTickets', { side })} /></View>;
  return <View style={{ gap: S.md }}><LivePhoto key={x.id} engine="livingTicket" navigation={navigation} real={{ data: { ticket: { from: x.frm || x.title, to: x.to, day: date(x.start), seat: x.seat, name } } }} />
    {all.length > 1 ? <View><Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'which', 'Another ticket')}</Text>{all.filter(q => q.id !== x.id).slice(0, 5).map(q => <Row key={q.id} icon="bookmark" title={[q.frm || q.title, q.to].filter(Boolean).join(' · ')} sub={date(q.start)} onPress={() => setId(q.id)} />)}</View> : null}</View>;
}

/** The sound of a voice note as a shape that turns. `at`: where it is playing, 0 to 1; null = it isn't. */
export function VoiceSculpture({ levels, sec, at }: { levels: number[]; sec: number; at: number | null }) { return <LivePhoto engine="voiceSculpture" navigation={null} real={{ data: { wave: levels, sec }, look: true }} at={at} />; }

const fits = (s: string): string => { if (s.length >= 4e6) throw new Error(); return s; };   // the page takes no longer text (g_craft.js, photo1)
/** A picture as text for the page: `side` is how wide it is needed. The server may give the whole photo (mediaSizes OFF), so it is made small here on the phone. */
export const small = async (url: string, side = 130): Promise<string> => madeFrom(await smaller(url, side), url);
async function smaller(url: string, side: number): Promise<string> {
  const from = picture(url, side), most = Math.max(320, side * 2);
  if (Platform.OS === 'web') { const b = await (await fetch(from)).blob(), U = (globalThis as any).URL, o = U.createObjectURL(b);
    try { return fits((await bakeFrag(o, 0, 0, PLAIN, {}, most)).uri); } catch { /* as it came */ } finally { U.revokeObjectURL(o); }
    return new Promise<string>((ok, no) => { const r = new (globalThis as any).FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(b); }).then(fits); }
  const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}tunnel-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
  try { const r = await F.downloadAsync(from, to); if (r.status !== 200) throw new Error();
    try { const [w, h] = await new Promise<[number, number]>((ok, no) => Image.getSize(to, (a, b) => ok([a, b]), no));
      if (Math.max(w, h) > most) { const p = await bakeFrag(to, w, h, PLAIN, {}, most); try { return `data:image/jpeg;base64,${await F.readAsStringAsync(p.uri, { encoding: 'base64' })}`; } finally { F.deleteAsync(p.uri, { idempotent: true }).catch(() => {}); } } } catch { /* the file as it came */ }
    const kind = String(r.mimeType ?? r.headers?.['content-type'] ?? 'image/jpeg').split(';')[0]; return fits(`data:${/^image\/(jpeg|png|webp)$/.test(kind) ? kind : 'image/jpeg'};base64,${await F.readAsStringAsync(to, { encoding: 'base64' })}`); }
  finally { F.deleteAsync(to, { idempotent: true }).catch(() => {}); }
}
/** The newest photos of a chat, flown through month by month. It lives inside the chat's media page. */
export function PhotoTunnel({ photos }: { photos: Photo[] }) {
  const lang = useConfig(c => shownLang(c.cfg)); const [real, setReal] = useState<{ album: string[]; when: string[] } | null>(null), [bad, setBad] = useState(false), [n, setN] = useState(0); const first = useRef(photos.slice(0, 36)).current;
  useEffect(() => { let on = true; setBad(false); (async () => { const got: { p: Photo; s: string }[] = []; for (let i = 0; i < first.length && on; i += 4) { const four = first.slice(i, i + 4), r = await Promise.allSettled(four.map(p => small(p.url))); r.forEach((q, k) => { if (q.status === 'fulfilled') got.push({ p: four[k], s: q.value }); }); }
    if (!on) return; if (got.length < 2) setBad(true); else setReal({ album: got.map(g => g.s), when: monthsOf(got.map(g => g.p.at), lang) }); })(); return () => { on = false; }; }, [n]);
  if (bad) return <Failed text={$t(K + 'no_photos', 'The photos could not be opened. Check your connection.')} again={() => setN(x => x + 1)} />; if (!real) return <ListLoading />;
  return <LivePhoto engine="photoTunnel" navigation={null} real={{ data: { when: real.when }, album: real.album, look: true }} />;
}
