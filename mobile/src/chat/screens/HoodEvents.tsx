// A Hood's events, its rules and what its members have earned (audit A HD2/HD4/HD5, features.hoodPlus, OFF). The server is backend/app/hood_plus.py.
import { t as $t } from '../../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S } from '../../theme/tokens';
import { CScreen, CHeader, CCard, CBtn, CChip, CInput, CRow, useCToast, ct } from '../ui';
import { OffNote } from '../../components/OffNote';
import { CC } from '../theme';
import { LoadState } from '../../components/UI';
import { call } from '../../lib/api';
import { useConfig } from '../../lib/config';
import { useGet } from '../../lib/useGet';
import { ist } from '../../lib/locale';
import { useChat } from '../useChat';
import { eventBody, EVENT_LIMITS, type EventForm } from '../hoodEvents';

type Answer = 'yes' | 'maybe' | 'no';
type HoodEvent = { id: string; title: string; at: number; endAt: number | null; place: string | null; about: string; mine: boolean; rsvp: Answer | null; going: number; maybe: number };
type Rules = { rules: string | null; accepted: boolean; acceptedAt: number | null };
const EMPTY: EventForm = { title: '', day: '', time: '', hours: '', place: '', about: '' };
export const useHoodPlus = () => useConfig(s => (s.cfg.features as Record<string, boolean>).hoodPlus === true);
const ANSWERS = (): [Answer, string][] => [['yes', $t("app.chat.screens.HoodEvents.going", "Going")], ['maybe', $t("app.chat.screens.HoodEvents.maybe", "Maybe")], ['no', $t("app.chat.screens.HoodEvents.not_going", "Not going")]];
const WRONG = (w: string) => ({ title: $t("app.chat.screens.HoodEvents.need_title", "Give the event a title of at least 3 letters"), time: $t("app.chat.screens.HoodEvents.bad_time", "Enter a date and time in the next year"),
  hours: $t("app.chat.screens.HoodEvents.bad_length", "The event can last 1 to 168 hours") } as Record<string, string>)[w];

/** The row in a Hood that opens this screen. */
export const HoodEventsRow = ({ id, navigation }: { id: string; navigation: any }) => useHoodPlus()
  ? <CCard style={{ marginBottom: S.md }}><CRow icon="board" title={$t("app.chat.screens.HoodEvents.events_rules", "Events and rules")} sub={$t("app.chat.screens.HoodEvents.row_sub", "See what’s coming up and say if you’re going")} onPress={() => navigation.navigate('HoodEvents', { id })} /></CCard> : null;

export function HoodEvents({ route }: any) {
  const id = encodeURIComponent(String(route?.params?.id ?? '')); const t = useChat(s => s.towns.find(x => x.id === route?.params?.id));
  const on = useHoodPlus(); const { toast, show } = useCToast(); const [busy, setBusy] = useState(false); const [f, setF] = useState<EventForm | null>(null); const [sure, setSure] = useState<string | null>(null);
  const ev = useGet<{ items: HoodEvent[] }>(on ? `/towns/${id}/events` : null); const ru = useGet<Rules>(on ? `/towns/${id}/rules` : null);
  const member = !!t?.role, mod = member && t!.role !== 'member'; const put = (x: Partial<EventForm>) => setF(o => ({ ...(o ?? EMPTY), ...x }));
  const run = async (fn: () => Promise<unknown>, done?: string) => { if (busy) return; setBusy(true); try { await fn(); if (done) show(done); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const save = () => { const r = eventBody(f!, Date.now()); if (typeof r === 'string') return show(WRONG(r), true);
    run(async () => { await call('POST', `/towns/${id}/events`, r); setF(null); await ev.load(); }, $t("app.chat.screens.HoodEvents.added", "Event added")); };
  const answer = (e: HoodEvent, a: Answer) => run(async () => { const r = await call<HoodEvent>('POST', `/towns/${id}/events/${e.id}/rsvp`, { answer: e.rsvp === a ? 'clear' : a }); ev.setD(d => d && { items: d.items.map(x => x.id === r.id ? r : x) }); });
  const remove = (e: HoodEvent) => sure !== e.id ? setSure(e.id) : run(async () => { await call('DELETE', `/towns/${id}/events/${e.id}`); setSure(null); await ev.load(); }, $t("app.chat.screens.HoodEvents.removed", "Event removed"));
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.HoodEvents.events", "Events")} /><OffNote text={$t("app.chat.screens.HoodEvents.off", "Hood events aren’t available.")} /></CScreen>;
  return <View style={{ flex: 1 }}><CScreen onRefresh={() => Promise.all([ev.load(), ru.load()])}>
    <CHeader title={$t("app.chat.screens.HoodEvents.events", "Events")} sub={t?.name} />
    {ru.err ? <LoadState err={ru.err} onRetry={ru.load} /> : ru.d?.rules ? <CCard style={{ marginBottom: S.md }}>
      <Text style={ct.h3}>{$t("app.chat.screens.HoodEvents.rules", "Hood rules")}</Text><Text style={[ct.small, { marginVertical: 6 }]}>{ru.d.rules}</Text>
      {!member ? null : ru.d.accepted ? <Text style={ct.small}>{$t("app.chat.screens.HoodEvents.accepted", "You accepted these rules.")}</Text>
        : <CBtn small title={$t("app.chat.screens.HoodEvents.accept", "Accept the rules")} disabled={busy} onPress={() => run(async () => { await call('POST', `/towns/${id}/rules/accept`); await ru.load(); })} />}
    </CCard> : null}
    {mod && !f ? <CBtn title={$t("app.chat.screens.HoodEvents.add", "Add an event")} icon="plus" onPress={() => setF(EMPTY)} style={{ marginBottom: S.md }} /> : null}
    {mod && f ? <CCard style={{ marginBottom: S.md }}>
      <CInput label={$t("app.chat.screens.HoodEvents.title", "Title")} value={f.title} maxLength={EVENT_LIMITS.title} onChangeText={title => put({ title })} />
      <CInput label={$t("app.chat.screens.HoodEvents.date", "Date")} placeholder={$t("app.chat.screens.HoodEvents.date_example", "Day-month-year, like 25-12-2026")} value={f.day} onChangeText={day => put({ day })} />
      <CInput label={$t("app.chat.screens.HoodEvents.time", "Start time (India time, 24-hour)")} placeholder="18:30" value={f.time} onChangeText={time => put({ time })} />
      <CInput label={$t("app.chat.screens.HoodEvents.length", "Length in hours (optional)")} value={f.hours} keyboardType="number-pad" onChangeText={hours => put({ hours })} />
      <CInput label={$t("app.chat.screens.HoodEvents.place", "Place (optional)")} value={f.place} maxLength={EVENT_LIMITS.place} onChangeText={place => put({ place })} />
      <CInput label={$t("app.chat.screens.HoodEvents.about", "Details (optional)")} value={f.about} maxLength={EVENT_LIMITS.about} multiline onChangeText={about => put({ about })} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t("app.chat.screens.HoodEvents.save", "Save event")} disabled={busy} onPress={save} /><CBtn small kind="ghost" title={$t("app.chat.screens.HoodEvents.cancel", "Cancel")} onPress={() => setF(null)} /></View>
    </CCard> : null}
    <LoadState loading={!ev.d && !ev.err} err={ev.err} onRetry={ev.load} empty={ev.d && !ev.d.items.length ? $t("app.chat.screens.HoodEvents.none", "No events coming up.") : null} />
    {(ev.d?.items ?? []).map(e => <CCard key={e.id} style={{ marginBottom: S.sm }}>
      <Text style={ct.h3}>{e.title}</Text>
      <Text style={ct.small}>{[e.endAt ? `${ist(e.at)} – ${ist(e.endAt)}` : ist(e.at), e.place].filter(Boolean).join(' · ')}</Text>
      {e.about ? <Text style={{ marginTop: 6, color: CC.ink }}>{e.about}</Text> : null}
      <Text style={[ct.small, { marginTop: 6 }]}>{$t("app.chat.screens.HoodEvents.count", "{going} going · {maybe} maybe").replace('{going}', String(e.going)).replace('{maybe}', String(e.maybe))}</Text>
      {member ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{ANSWERS().map(([k, l]) => <CChip key={k} label={l} active={e.rsvp === k} onPress={() => answer(e, k)} />)}</View> : null}
      {e.mine || mod ? <CBtn small kind={sure === e.id ? 'coral' : 'ghost'} disabled={busy} style={{ marginTop: S.sm }} title={sure === e.id ? $t("app.chat.screens.HoodEvents.remove_sure", "Tap again to remove") : $t("app.chat.screens.HoodEvents.remove", "Remove event")} onPress={() => remove(e)} /> : null}
    </CCard>)}
  </CScreen>{toast}</View>;
}

const BADGE = (b: string) => ({ founder: $t("app.chat.screens.HoodEvents.founder", "Founder"), moderator: $t("app.chat.screens.HoodEvents.moderator", "Moderator"), regular: $t("app.chat.screens.HoodEvents.regular", "Regular"),
  oldTimer: $t("app.chat.screens.HoodEvents.old_timer", "Long-time member"), eventGoer: $t("app.chat.screens.HoodEvents.event_goer", "Event-goer") } as Record<string, string>)[b];
/** A member's badges in the Hood's member list, asked for when somebody taps. */
export function HoodBadges({ tid, uid }: { tid: string; uid: string }) {
  const on = useHoodPlus(); const [open, setOpen] = useState(false); const { d, err } = useGet<{ badges: string[]; memberDays: number }>(on && open ? `/towns/${tid}/reputation/${uid}` : null);
  if (!on) return null;
  if (!open) return <CChip label={$t("app.chat.screens.HoodEvents.badges", "Badges")} onPress={() => setOpen(true)} />;
  return <Text style={ct.small}>{err ?? (d ? d.badges.map(BADGE).filter(Boolean).join(' · ') || $t("app.chat.screens.HoodEvents.no_badges", "No badges yet") : $t("app.chat.screens.HoodEvents.loading", "Loading…"))}</Text>;
}
