// R167-02 VibeSphere, R167-05 VibeCircle and R167-19 VibeBridge (tab vibeloop7): app screens over GET /sphere, /vibe-circle and /bridge.
// Each has its own switch (strict OFF); the person's own off is asked by the server. Nothing is kept here: every row opens the module it comes from.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useConfig } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { vibeBridgeOn, vibeCircleOn, vibeSphereOn } from '../lib/vibeModules';
import { Btn, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { chat, useChat } from '../chat/useChat';
import { PartEnd } from '../chat/PartEnd';
import { dateTime } from '../lib/locale';
import { S, T } from '../theme/tokens';

/** One answer of the server for this account; nothing is asked while the switch is off. */
function useAnswer<D>(on: boolean, path: string) {
  const [d, setD] = useState<D | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = async () => { if (!on || !online()) return; setErr(null); const who = scope(); try { const r = await call<D>('GET', path); if (same(who)) setD(r); } catch (e: any) { if (same(who)) setErr(e?.message ?? $t("app.screens.VibeHubs.failed", "Could not load")); } };
  useEffect(() => { void load(); }, [on, path]);
  return { d, setD, err, load };
}
const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.lg, marginBottom: S.xs }]}>{children}</Text>;
const Off = () => <Text style={T.small}>{$t("app.screens.VibeHubs.off", "This isn't available right now.")}</Text>;

type Sphere = { friends: { sharingWithMe: number } | null; hoods: { id: string; name: string; members: number; postsToday: number }[] | null; places: { worldWindow: boolean; active?: { place: string; people: number }[] } };
export function VibeSphere({ navigation }: any) {
  const on = useConfig(s => vibeSphereOn(s.cfg.features)); const { d, err, load } = useAnswer<Sphere>(on, '/sphere');
  const n = d?.friends?.sharingWithMe ?? 0;
  return <Screen onRefresh={on ? load : undefined}>
    <Header title={$t("app.screens.VibeSphere.title", "Sphere")} sub={$t("app.screens.VibeSphere.sub", "Friends, Hoods and places around you")} />
    {!on ? <Off /> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <>
      {d.friends ? <Row icon="pin" title={$t("app.screens.VibeSphere.friends", "Friends on the map")} sub={n ? $t("app.screens.VibeSphere.sharing", "{n} sharing their place with you now").replace('{n}', String(n)) : $t("app.screens.VibeSphere.nobody", "Nobody is sharing their place with you now")} onPress={() => navigation.navigate('Orbit')} /> : null}
      {d.hoods ? <><Head>{$t("app.screens.VibeSphere.hoods", "Your Hoods")}</Head>
        {d.hoods.length ? d.hoods.map(h => <Row key={h.id} icon="users" title={h.name} sub={$t("app.screens.VibeSphere.hood_line", "Members: {m}. New posts today: {p}").replace('{m}', String(h.members)).replace('{p}', String(h.postsToday))} onPress={() => navigation.navigate('TownRoom', { id: h.id })} />)
          : <LoadState empty={$t("app.screens.VibeSphere.no_hoods", "You haven't joined a Hood yet.")} {...nextStep({ route: 'Towns', title: $t('app.next.hoods', 'Find a Hood') })} />}</> : null}
      {d.places.active ? <><Head>{$t("app.screens.VibeSphere.places", "Active places")}</Head>
        {d.places.active.length ? d.places.active.map(p => <Row key={p.place} icon="compass" title={p.place} sub={$t("app.screens.VibeSphere.people", "{n} people posted Blinks in the last day").replace('{n}', String(p.people))} onPress={() => navigation.navigate('PlaceBlinks', { name: p.place })} />)
          : <Text style={T.small}>{$t("app.screens.VibeSphere.quiet", "No place is busy enough to show today.")}</Text>}</> : null}
    </> : null}
  </Screen>;
}

type Person = { id: string; name: string; handle: string };
type Circle = { members: Person[]; max: number; usedIn: string[] };
export function VibeCircle({ navigation }: any) {
  const on = useConfig(s => vibeCircleOn(s.cfg.features)); const { d, setD, err, load } = useAnswer<Circle>(on, '/vibe-circle');
  const friends = useChat(s => s.friends); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on && online()) chat.loadFriends().catch(() => {}); }, [on]);
  const inIt = new Set((d?.members ?? []).map(m => m.id));
  const put = async (id: string, to: boolean) => { if (busy) return; setBusy(true); const who = scope(); try { const r = await call<Circle>('PUT', `/vibe-circle/${encodeURIComponent(id)}`, { in: to }); if (same(who)) setD(r); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const open = async () => { if (busy) return; setBusy(true); const who = scope(); try { const c = await call<{ id: string }>('POST', '/vibe-circle/chat', {}); if (!same(who)) return; await chat.loadAll?.(); navigation.navigate('ChatRoom', { id: c.id }); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={on ? load : undefined}>
    <Header title={$t("app.screens.VibeCircle.title", "My Circle")} sub={d ? $t("app.screens.VibeCircle.count", "{n} of {max} people").replace('{n}', String(d.members.length)).replace('{max}', String(d.max)) : $t("app.screens.VibeCircle.sub", "The friends you trust most")} />
    {!on ? <Off /> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <>
      <Text style={T.small}>{$t("app.screens.VibeCircle.used", "Your Circle is who sees:")} {d.usedIn.join(', ')}. {$t("app.screens.VibeCircle.private", "Nobody is told when you add or remove them.")}</Text>
      <Btn small style={{ marginTop: S.md, alignSelf: 'flex-start' }} icon="chat" title={$t("app.screens.VibeCircle.chat", "Start a group chat with my Circle")} disabled={busy || !d.members.length} onPress={open} />
      <Head>{$t("app.screens.VibeCircle.friends", "Your friends")}</Head>
      {friends.length ? [...friends].sort((a, b) => Number(inIt.has(b.id)) - Number(inIt.has(a.id)) || a.name.localeCompare(b.name)).map(f => <Row key={f.id} icon="user" title={f.name} sub={f.handle} right={<Toggle label={$t("app.screens.VibeCircle.in", "{name} is in my Circle").replace('{name}', f.name)} value={inIt.has(f.id)} onChange={v => { void put(f.id, v); }} />} />)
        : <PartEnd part="friends" none={<Text style={T.small}>{$t("app.screens.VibeCircle.none", "Add friends first, then choose who is in your Circle.")}</Text>} />}
    </> : null}
  </Screen>{toast}</View>;
}

type Session = { id: string; title: string; startsAt: number; seats: number; taken: number };
type Bridge = { jobs: { id: string; title: string; location?: string | null; employer?: { name: string | null } }[] | null; shifts: Session[] | null; skills: Session[] | null;
  collab: { waiting: number; items: { postId: string; text: string; from: { name: string } }[] } | null; leads: { newThisWeek: number } | null };
export function VibeBridge({ navigation }: any) {
  const on = useConfig(s => vibeBridgeOn(s.cfg.features)); const { d, err, load } = useAnswer<Bridge>(on, '/bridge');
  const sessions = (title: string, xs: Session[] | null) => xs ? <><Head>{title}</Head>{xs.length ? xs.map(s => <Row key={s.id} icon="clock" title={s.title} sub={`${dateTime(s.startsAt)} · ${s.taken}/${s.seats}`} onPress={() => navigation.navigate('LoopSession', { id: s.id })} />) : <Text style={T.small}>{$t("app.screens.VibeBridge.none", "Nothing open right now.")}</Text>}</> : null;
  return <Screen onRefresh={on ? load : undefined}>
    <Header title={$t("app.screens.VibeBridge.title", "Bridge")} sub={$t("app.screens.VibeBridge.sub", "Jobs, shifts, skills and collabs in one place")} />
    {!on ? <Off /> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <>
      {d.collab ? <Row icon="users" title={$t("app.screens.VibeBridge.collab", "Collab requests")} sub={$t("app.screens.VibeBridge.waiting", "{n} waiting for your answer").replace('{n}', String(d.collab.waiting))} onPress={() => navigation.navigate('CollabRequests')} /> : null}
      {d.leads ? <Row icon="chart" title={$t("app.screens.VibeBridge.leads", "New leads this week")} sub={$t("app.screens.VibeBridge.leads_sub", "Open Leads in the Ads Manager to see them")} right={<Text style={T.h3}>{d.leads.newThisWeek}</Text>} /> : null}
      {d.jobs ? <><Head>{$t("app.screens.VibeBridge.jobs", "New jobs")}</Head>
        {d.jobs.length ? d.jobs.map(j => <Row key={j.id} icon="user" title={j.title} sub={[j.employer?.name, j.location].filter(Boolean).join(' · ') || undefined} onPress={() => navigation.navigate('JobDetail', { id: j.id })} />) : <Text style={T.small}>{$t("app.screens.VibeBridge.none", "Nothing open right now.")}</Text>}
        <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.xs }} title={$t("app.screens.VibeBridge.all_jobs", "See all jobs")} onPress={() => navigation.navigate('Jobs')} /></> : null}
      {sessions($t("app.screens.VibeBridge.shifts", "Shifts"), d.shifts)}
      {sessions($t("app.screens.VibeBridge.skills", "Skill swaps"), d.skills)}
      {!d.collab && !d.leads && !d.jobs && !d.shifts && !d.skills ? <Text style={T.small}>{$t("app.screens.VibeBridge.empty", "No opportunities are open to you yet.")}</Text> : null}
    </> : null}
  </Screen>;
}
