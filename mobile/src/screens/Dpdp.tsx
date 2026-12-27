// DPDP Act screens (#106, API by server lane in #80): guardian consent for under-18 accounts (s9), a nominee who can use
// your data rights if you can't (s14), and the Grievance Officer card (IT Rules 2021, Rule 3(2)).
import { t as $t } from '../lib/config';
import { plainState } from '../lib/plainState';
import React, { useEffect, useState } from 'react';
import { View, Text, Linking } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Row, Segmented, Tag, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { confirm } from '../lib/dialog';

type GC = { teen: boolean; required: boolean; status: 'none' | 'requested' | 'granted' | 'revoked'; guardianName?: string; guardianEmail?: string; relationship?: string; requestedAt?: number; grantedAt?: number; demoCode?: string; expiresIn?: number; studies?: { status?: GC['status'] | null; guardianName?: string | null; grantedAt?: number | null } };

/** purpose studies: the parent's yes to being on the list of a college or training place. It stands beside the one for the account. */
export function GuardianConsent({ route }: any) {
  const studies = route?.params?.purpose === 'studies', purpose = studies ? 'studies' as const : 'account' as const;
  const [all, setG] = useState<GC | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [name, setName] = useState(''); const [email, setEmail] = useState(''); const [rel, setRel] = useState<'parent' | 'guardian'>('parent'); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [demo, setDemo] = useState<string | null>(null);
  const load = () => { if (!online()) { setErr('Sign in to manage guardian consent.'); return; } setErr(null); call<GC>('GET', '/me/guardian-consent').then(setG).catch(e => setErr(e.status === 404 ? 'Guardian consent isn’t available right now.' : e.message)); };
  useEffect(load, []);
  const g: GC | null = all && studies ? { ...all, required: false, status: all.studies?.status ?? 'none', guardianName: all.studies?.guardianName ?? undefined, guardianEmail: undefined } : all;
  const back = async () => { if (!await confirm({ title: $t('app.dpdp.back_q', 'Take back this approval?'), message: studies ? $t('app.dpdp.back_studies', 'You leave the list of every college and training place. A new code to your parent is needed to come back.') : $t('app.dpdp.back_account', 'You also leave the list of every college and training place. A new code to your parent is needed.'), ok: $t('app.dpdp.back', 'Take it back'), destructive: true })) return; setBusy(true); try { setG(await call<GC>('POST', '/me/guardian-consent/take-back', { purpose })); setCode(''); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const send = async () => { setBusy(true); try { const r = await call<GC>('POST', '/me/guardian-consent', { purpose, name: name.trim(), email: email.trim(), relationship: rel }); setG(r); setDemo(r.demoCode ?? null); show('Code sent to your ' + rel); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const verify = async () => { setBusy(true); try { const r = await call<GC>('POST', '/me/guardian-consent/verify', { code, purpose }); setG(r); show(studies ? $t('app.dpdp.ok_studies', 'Approved. You can join your college now') : 'Approved — your account is fully unlocked'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Dpdp.guardian_consent", "Guardian consent")} sub={$t("app.screens.Dpdp.for_accounts_under_18", "For accounts under 18")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !g ? <SkeletonCard media={false} /> : !g.teen ? <Card><Text style={T.small}>{$t("app.screens.Dpdp.your_account_is_18_so_guardian_consent_i", "Your account is 18+, so guardian consent isn't needed.")}</Text></Card> : (<>
        <Card>
          <Row icon="shield" title={g.status === 'granted' ? 'Approved by your ' + (g.relationship ?? 'guardian') : g.status === 'requested' ? 'Waiting for the code' : g.status === 'revoked' ? 'Approval was withdrawn' : 'Not approved yet'}
            sub={g.status === 'granted' ? [g.guardianName, g.guardianEmail].filter(Boolean).join(' · ') : g.required ? 'Posting, messaging and uploads are paused until a parent or guardian approves. Reports always work.' : studies ? $t('app.dpdp.why_studies', 'For being on the list of your college or training place.') : 'Optional right now — you can still ask a parent to approve.'}
            right={<Tag label={plainState(g.status, $t).toUpperCase()} color={g.status === 'granted' ? C.money : C.warn} bg={g.status === 'granted' ? C.moneySoft : C.warnSoft} />} />
        </Card>
        {g.status === 'granted' ? <View style={{ marginTop: S.md }}><Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.dpdp.back_note', 'Your parent or guardian can take this back here at any time.')}</Text><Btn small kind="ghost" title={$t('app.dpdp.back', 'Take it back')} disabled={busy} onPress={back} /></View> : (<>
          <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>1 · YOUR PARENT OR GUARDIAN</Text>
          <Segmented options={[{ key: 'parent', label: 'Parent' }, { key: 'guardian', label: 'Guardian' }]} value={rel} onChange={setRel} style={{ marginBottom: 12 }} />
          <Field label={$t("app.screens.Dpdp.their_name", "Their name")} value={name} onChangeText={setName} maxLength={80} />
          <Field label={$t("app.screens.Dpdp.their_email_not_yours", "Their email (not yours)")} value={email} onChangeText={v => setEmail(v.trim())} autoCapitalize="none" keyboardType="email-address" />
          <Btn title={busy ? 'Sending…' : g.status === 'requested' ? 'Send a new code' : 'Send code to them'} icon="send" disabled={busy || name.trim().length < 2 || !email.includes('@')} onPress={send} />
          {g.status === 'requested' ? (<>
            <Text style={[T.tiny, { marginTop: S.lg, marginBottom: 8 }]}>2 · ENTER THE 6-DIGIT CODE THEY GOT</Text>
            {demo ? <Card style={{ marginBottom: 8 }}><Text style={T.small}>{$t("app.screens.Dpdp.staging_demo_code", "Staging demo code:")} <Text style={{ fontWeight: '700', letterSpacing: 2 }}>{demo}</Text></Text></Card> : null}
            <Field label={$t("app.screens.Dpdp.code", "Code")} value={code} onChangeText={v => setCode(v.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad" maxLength={6} />
            <Btn title={busy ? 'Checking…' : 'Approve'} icon="check" disabled={busy || code.length !== 6} onPress={verify} />
          </>) : null}
        </>)}
        <Text style={[T.small, { marginTop: S.lg }]}>{$t("app.screens.Dpdp.we_ask_for_this_under_india_s_digital_pe", "We ask for this under India's Digital Personal Data Protection Act. Your parent's email is only used for this approval.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}

export function Nominee() {
  const [d, setD] = useState<{ enabled: boolean; nominee: any } | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [f, setF] = useState({ name: '', relationship: '', contact: '' }); const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false);
  const load = () => { if (!online()) { setErr('Sign in to manage your nominee.'); return; } setErr(null); call<any>('GET', '/me/nominee').then(r => { setD(r); if (r.nominee) setF({ name: r.nominee.name, relationship: r.nominee.relationship, contact: r.nominee.contact }); setEdit(!r.nominee); }).catch(e => setErr(e.status === 404 ? 'Your nominee isn’t available right now.' : e.message)); };
  useEffect(load, []);
  const save = async () => { setBusy(true); try { const r = await call<any>('PUT', '/me/nominee', f); setD(r); setEdit(false); show('Nominee saved'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const remove = async () => { setBusy(true); try { await call('DELETE', '/me/nominee'); setD(x => x ? { ...x, nominee: null } : x); setF({ name: '', relationship: '', contact: '' }); setEdit(true); show('Nominee removed'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Dpdp.nominee", "Nominee")} sub={$t("app.screens.Dpdp.someone_who_can_act_on_your_data_if_you_", "Someone who can act on your data if you can't")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : !d.enabled ? <Card><Text style={T.small}>{$t("app.screens.Dpdp.nominee_isn_t_switched_on_yet", "Nominee isn't switched on yet.")}</Text></Card> : (<>
        {d.nominee && !edit ? <Card>
          <Row icon="user" title={d.nominee.name} sub={`${d.nominee.relationship} · ${d.nominee.contact}`} />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="ghost" title={$t("app.screens.Dpdp.change", "Change")} icon="wand" onPress={() => setEdit(true)} /><Btn small kind="ghost" title={$t("app.screens.Dpdp.remove", "Remove")} icon="trash" disabled={busy} onPress={remove} /></View>
        </Card> : (<>
          <Field label={$t("app.screens.Dpdp.name", "Name")} value={f.name} onChangeText={v => setF({ ...f, name: v })} maxLength={80} />
          <Field label={$t("app.screens.Dpdp.relationship", "Relationship")} value={f.relationship} onChangeText={v => setF({ ...f, relationship: v })} maxLength={40} placeholder={$t("app.screens.Dpdp.sister_spouse_friend", "Sister, spouse, friend…")} />
          <Field label={$t("app.screens.Dpdp.email_or_phone", "Email or phone")} value={f.contact} onChangeText={v => setF({ ...f, contact: v })} maxLength={120} autoCapitalize="none" />
          <Btn title={busy ? 'Saving…' : 'Save nominee'} icon="check" disabled={busy || f.name.trim().length < 2 || f.relationship.trim().length < 2 || f.contact.trim().length < 5} onPress={save} />
        </>)}
        <Text style={[T.small, { marginTop: S.lg }]}>{$t("app.screens.Dpdp.under_india_s_dpdp_act_s14_your_nominee_", "Under India's DPDP Act (s14) your nominee can ask us to access, correct or erase your data if you die or can't act yourself. Only you and our privacy team see this.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}

/** Grievance Officer (public): who handles complaints and the times we commit to. Shown in the Help hub. */
export function GrievanceOfficerCard() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { call<any>('GET', '/speakup/grievance-officer').then(setD).catch(() => setD(null)); }, []);
  if (!d) return null;
  return (
    <Card style={{ marginTop: S.lg }}>
      <Row icon="flag" title={d.title || 'Grievance Officer'} sub={`We acknowledge within ${d.ackHours} h and resolve within ${d.resolveDays} days · private or morphed images: removed within ${d.intimateImageryHours} h`} />
      {d.body ? <Text style={[T.small, { marginTop: 6 }]}>{d.body}</Text> : null}
      {(d.contacts ?? []).map((c: any, i: number) => <Row key={i} icon={c.type === 'email' ? 'send' : c.type === 'phone' ? 'chat' : 'link'} title={c.label ?? c.value} sub={c.value} onPress={() => Linking.openURL(c.type === 'email' ? `mailto:${c.value}` : c.type === 'phone' ? `tel:${c.value}` : c.value).catch(() => {})} />)}
      <Text style={[T.small, { marginTop: 6 }]}>{d.configured ? `File a grievance: ${d.fileVia}.` : `File a grievance in Speak Up → Grievance. Contact details are being published.`}</Text>
    </Card>
  );
}
