// R138 Emergency info (owner confirmed with the legal/store changes, R139; contract .coord/R138_CONTRACT_vibeloop4.md).
// Optional and the person's own: notice + consent before the first save, delete in one tap, 112 line always on top. No ID document.
// Strictly OFF: features.emergency_info === true (the server also answers 404 while off).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, LoadState, useToast, NotReady } from '../components/UI';
import { PhoneField, digitsOf } from '../components/PhoneField';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { t as $t } from '../lib/config';
import { useAppLock } from '../lib/appLock';
import { askPerson } from '../lib/askPerson';
import { thisPhone } from '../lib/thisPhone';
import { BLOOD, CALL_112, NOTICE, infoProblem, isInfo, openingLine, type Contact, type EmergencyInfo as Info, type Opening } from '../lib/emergencyInfo';
import { dateTime } from '../lib/locale';

const NOTICE_VERSION = '2026-12-03';
const blank: Contact = { name: '', relation: '', phone: '' };

/** Who opened it. Always there: no switch, also after the info is deleted. With the app lock on, it asks for the person first. */
function Openings({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  const account = useSession(s => s.activeId); const [items, setItems] = useState<Opening[] | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { setItems(null); }, [account]);
  const open = async () => { if (busy) return; setBusy(true);
    try { if (useAppLock.getState().on && !['yes', 'web'].includes(await askPerson(thisPhone, $t("app.screens.EmergencyInfo.confirm_its_you", "Confirm it’s you")))) return show($t("app.screens.EmergencyInfo.not_confirmed", "It wasn’t confirmed that it’s you."), 'err');
      const r = await call<{ items: Opening[] }>('GET', '/me/emergency-info/openings'); if (useSession.getState().activeId === account) setItems(r.items); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3} accessibilityRole="header">{$t("app.screens.EmergencyInfo.who_opened_this", "Who opened this")}</Text>
    {!items ? <Btn small kind="ghost" title={$t("app.screens.EmergencyInfo.show_the_list", "Show the list")} disabled={busy} onPress={open} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} />
      : !items.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.EmergencyInfo.nobody_has_opened_it", "Nobody has opened it.")}</Text>
      : items.map(o => <View key={o.id} style={{ marginTop: S.sm }}><Text style={{ fontWeight: '700', color: C.ink }}>{dateTime(new Date(o.at), { dateStyle: 'medium', timeStyle: 'short' })}</Text><Text style={T.small}>{openingLine(o)}</Text></View>)}
  </Card>;
}

export function EmergencyInfo() {
  const on = useConfig(x => (x.cfg.features as any).emergency_info === true);
  const account = useSession(s => s.activeId); const [info, setInfo] = useState<Info | null | undefined>(undefined); const [err, setErr] = useState<string | null>(null);
  const [contacts, setContacts] = useState<Contact[]>([blank]); const [blood, setBlood] = useState<string | null>(null); const [notes, setNotes] = useState(''); const [city, setCity] = useState('');
  const [agreed, setAgreed] = useState(false); const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false); const { toast, show } = useToast();
  const fill = (i: Info | null) => { setInfo(i); setContacts(i?.contacts.length ? i.contacts.map(c => ({ ...c, phone: digitsOf(c.phone).slice(-10) })) : [blank]); setBlood(i?.bloodGroup ?? null); setNotes(i?.medicalNotes ?? ''); setCity(i?.city ?? ''); setAgreed(!!i); };
  const load = () => { if (!online()) { setErr('Sign in and connect to see your emergency info.'); return; } setErr(null);
    call<any>('GET', '/me/emergency-info').then(r => { if (r && !isInfo(r)) throw new Error('Your emergency info couldn’t be read. Try again.'); fill(r ?? null); })
      .catch(e => (e?.status === 404 ? fill(null) : setErr(e.message))); };
  useEffect(() => { fill(null); setInfo(undefined); setSure(false); load(); }, [on, account]);   // one person's details are never shown to, or saved by, the next account
  const body: Info = { contacts: contacts.filter(c => c.name.trim() || c.phone.trim()).map(c => ({ ...c, phone: '+91' + digitsOf(c.phone).slice(-10) })), bloodGroup: blood, medicalNotes: notes.trim() || null, city: city.trim() || null };
  const save = async () => { const p = infoProblem(body); if (p) return show(p, 'err'); if (!agreed) return show('Please read the notice and agree first.', 'err'); if (busy) return; setBusy(true);
    try { const r = await call<any>('PUT', '/me/emergency-info', { ...body, consent: true, noticeVersion: NOTICE_VERSION }); fill(isInfo(r) ? r : body); show('Saved'); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const remove = async () => { if (!sure) return setSure(true); if (busy) return; setBusy(true);
    try { await call('DELETE', '/me/emergency-info'); fill(null); setSure(false); show('Deleted. Nothing is kept.'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  // Turned off by LoopVib: nothing can be added, but what someone saved can always be deleted.
  if (!on) return <Screen><Header title={$t("app.screens.EmergencyInfo.emergency_info", "Emergency info")} />{info === undefined ? <LoadState loading={!err} err={err} onRetry={load} /> : info ? <><Text style={T.body}>{$t("app.screens.EmergencyInfo.this_is_turned_off_now_what_you_saved_is", "This is turned off now. What you saved is still kept, encrypted. You can delete it.")}</Text>
    <Btn title={sure ? 'Tap again to delete it for good' : 'Delete my emergency info'} disabled={busy} onPress={remove} style={{ marginTop: S.sm }} /></> : <NotReady always feature={"Emergency info is turned off."} why="LoopVib turned this off for now." />}<Openings show={show} />{toast}</Screen>;
  const setC = (i: number, k: keyof Contact, v: string) => setContacts(l => l.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  return <Screen><Header title={$t("app.screens.EmergencyInfo.emergency_info", "Emergency info")} sub={$t("app.screens.EmergencyInfo.optional_only_for_a_real_emergency", "Optional · only for a real emergency")} />
    <Card style={{ marginBottom: S.sm, borderColor: C.danger }}><Text style={{ fontWeight: '700', color: C.danger }} accessibilityRole="alert">{CALL_112}</Text></Card>
    {info === undefined ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{NOTICE}</Text>
        {!info ? <View style={{ marginTop: S.sm }}><Chip label={agreed ? 'I agree' : 'Tap to agree'} icon="check" active={agreed} onPress={() => setAgreed(a => !a)} /></View> : null}</Card>
      <Card style={{ marginBottom: S.sm }}>
        <Text style={T.h3}>{$t("app.screens.EmergencyInfo.emergency_contacts_up_to_2", "Emergency contacts (up to 2)")}</Text>
        {contacts.map((c, i) => <View key={i} style={{ marginTop: S.sm }}>
          <Field label={`Contact ${i + 1} name`} value={c.name} onChangeText={v => setC(i, 'name', v)} maxLength={60} />
          <Field label={$t("app.screens.EmergencyInfo.relation_for_example_father_friend", "Relation (for example father, friend)")} value={c.relation} onChangeText={v => setC(i, 'relation', v)} maxLength={30} />
          <PhoneField label={$t("app.screens.EmergencyInfo.mobile_number", "Mobile number")} value={c.phone} onChange={v => setC(i, 'phone', v)} />
        </View>)}
        {contacts.length < 2 ? <Btn small kind="ghost" title={$t("app.screens.EmergencyInfo.add_a_second_contact", "Add a second contact")} onPress={() => setContacts(l => [...l, blank])} style={{ marginTop: S.sm }} /> : null}
      </Card>
      <Card style={{ marginBottom: S.sm }}>
        <Text style={T.h3}>{$t("app.screens.EmergencyInfo.blood_group_optional", "Blood group (optional)")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>{BLOOD.map(b => <Chip key={b} label={b} active={blood === b} onPress={() => setBlood(x => (x === b ? null : b))} />)}</View>
        <Field label={$t("app.screens.EmergencyInfo.medical_notes_optional_for_example_aller", "Medical notes (optional, for example allergies)")} value={notes} onChangeText={setNotes} maxLength={300} multiline />
        <Field label={$t("app.screens.EmergencyInfo.city_optional", "City (optional)")} value={city} onChangeText={setCity} maxLength={60} />
      </Card>
      <Btn title={busy ? 'Saving…' : 'Save'} disabled={busy} onPress={save} />
      {info ? <Btn kind="ghost" title={sure ? 'Tap again to delete it for good' : 'Delete my emergency info'} disabled={busy} onPress={remove} style={{ marginTop: S.sm }} /> : null}
    </>}
    <Openings show={show} />
    {toast}
  </Screen>;
}
