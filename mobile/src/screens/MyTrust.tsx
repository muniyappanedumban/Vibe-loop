// R123/R132 (approved screens R126 5-14): my seals, my checks, my documents; add a document; ask for a check. Contract: .coord/R123_DESIGN_vibeloop8.md §12.
// Strict OFF: features.trust === true (documents also trustVault, seals also realmark). Optional for everyone; paying never buys a seal.
import { plainState } from '../lib/plainState';
import { EmptyArt } from '../components/EmptyArt';
import React, { useEffect, useRef, useState } from 'react';
import { usePulled } from '../lib/usePulled';
import { Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Seal } from '../components/Seal';
import { Ev } from '../lib/motionEvent';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { pickMedia } from '../lib/media';
import { uploadTrustFile, TRUST_MIME } from '../lib/trustUpload';
import { BUSINESS, CHECKS, DOCS, SLABS, againDocs, checkBody, checkLine, decided, docBody, docLine, docProblem, usable, type Catalogue, type Check, type Doc, type Draft, type MySeal } from '../lib/trust';

const on = (k: string) => (x: any) => x.cfg.features.trust === true && x.cfg.features[k] === true;
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.MyTrust.this_isn_t_available_yet", "This isn’t available yet.")} of={of} /></Screen>;

export function MyTrust({ navigation }: any) {
  const vault = useConfig(on('trustVault')), seals = useConfig(on('realmark')), prof = useConfig(on('professionPlans')); const hist = useSwitch('trustHistory'); const account = useSession(s => s.activeId); const { toast, show } = useToast();
  const [d, setD] = useState<{ docs: Doc[]; checks: Check[]; seals: MySeal[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const asked = useRef(0);
  const load = () => { if (!vault && !seals) return; if (!online()) { setErr('Connect to the internet to see this.'); return; } const n = ++asked.current; setErr(null);
    Promise.all([vault ? call<Doc[]>('GET', '/me/trust/docs') : [], vault ? call<Check[]>('GET', '/me/trust/checks') : [], seals ? call<MySeal[]>('GET', '/me/trust/seals') : []])
      .then(([docs, checks, mine]) => { if (n === asked.current) setD({ docs, checks, seals: mine }); }).catch(e => { if (n === asked.current) setErr(e.message); }); };
  usePulled(load);
  useEffect(() => { setD(null); load(); const off = navigation?.addListener?.('focus', load); return () => { asked.current++; off?.(); }; }, [vault, seals, account]);
  if (!vault && !seals) return <Off title={$t("app.screens.MyTrust.trust_seals", "Trust & seals")} of={['trustVault', 'realmark']} />;
  const act = async (f: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); try { await f(); show(ok); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); setSure(null); } };
  const twice = (k: string, f: () => void) => (sure === k ? f() : setSure(k));
  const side = (s: MySeal, k: 'showGlow' | 'showHush', v: boolean) => act(() => call('PUT', `/me/trust/seals/${encodeURIComponent(s.type)}`, { [k]: v }), 'Saved');
  return <Screen><Header title={$t("app.screens.MyTrust.trust_seals", "Trust & seals")} sub={$t("app.screens.MyTrust.optional_paying_never_buys_a_seal_a_pers", "Optional. Paying never buys a seal: a person checks.")} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {seals ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.screens.MyTrust.my_seals", "My seals")}</Text>
        {!d.seals.length ? <Text style={T.small}>{$t("app.screens.MyTrust.none_yet", "None yet.")}</Text> : d.seals.map(s => <View key={s.type} style={{ marginTop: S.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Ev motionKey="glow.r132_seals_seal_appear" kind="pop"><Ev motionKey="glow.r132_seals_seal_tier_switch" kind="stamp" trigger={s.plan}><Ev motionKey="glow.r132_seals_seal_granted" kind="stamp" when={s.status === 'active'} trigger={s.status}><Seal kind={s.type} tier={s.plan} size={28} /></Ev></Ev></Ev><Ev motionKey="glow.r132_seals_seal_renew_due" kind="pop" when={s.status === 'lapsed'}><Ev motionKey="glow.r132_seals_seal_removed" kind="rise" when={s.status === 'revoked'} trigger={s.status}><Text style={T.small}>{plainState(s.status, $t)}</Text></Ev></Ev></View>
          <Row icon="eye" title={$t("app.screens.MyTrust.show_in_glow", "Show in Glow")} right={<Toggle value={s.showGlow} onChange={v => side(s, 'showGlow', v)} label={$t("app.screens.MyTrust.show_in_glow", "Show in Glow")} />} />
          <Row icon="eye" title={$t("app.screens.MyTrust.show_in_hush", "Show in Hush")} right={<Toggle value={s.showHush} onChange={v => side(s, 'showHush', v)} label={$t("app.screens.MyTrust.show_in_hush", "Show in Hush")} />} /></View>)}
      </Card> : null}
      {vault ? <><Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.screens.MyTrust.my_checks", "My checks")}</Text>
        {!d.checks.length ? <><EmptyArt k="both.r132_screen_other_checks_empty_art" icon="shield" /><Text style={T.small}>{$t("app.screens.MyTrust.none_yet", "None yet.")}</Text></> : d.checks.map(c => <React.Fragment key={c.id}><Ev motionKey="glow.r132_trust_check_approved" kind="stamp" when={c.status === 'approved'} trigger={c.status}><Ev motionKey="glow.r132_trust_check_rejected_refund" kind="wobble" when={c.status === 'refused'} trigger={c.status}><Ev motionKey="glow.r132_trust_check_progress" kind="rise" when={c.status === 'in_review'}><Row icon="shield" title={CHECKS.find(x => x.kind === c.kind)?.label ?? c.kind} sub={checkLine(c)}
          right={c.status === 'in_review' ? <Btn small kind="ghost" disabled={busy} title={sure === c.id ? 'Tap again' : 'Withdraw'} onPress={() => twice(c.id, () => act(() => call('POST', `/me/trust/checks/${c.id}/withdraw`), 'Withdrawn'))} /> : undefined} /></Ev></Ev></Ev></React.Fragment>)}
        {seals ? <Btn title={$t("app.screens.MyTrust.ask_for_a_seal", "Ask for a seal")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('MyTrustAsk')} /> : null}
        {prof ? <Row icon="shield" title={$t("app.screens.MyTrust.profession_documents", "Profession documents")} onPress={() => navigation.navigate('ProfessionDocs')} /> : null}</Card>
      {hist && decided(d.checks).length ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3} accessibilityRole="header">{$t("app.screens.MyTrust.decisions", "Decisions")}</Text>
        {decided(d.checks).map(c => <View key={c.id} style={{ marginTop: S.sm }} accessible={!c.again} accessibilityLabel={`${CHECKS.find(x => x.kind === c.kind)?.label ?? c.kind}, ${checkLine(c)}`}>
          <Text style={[T.body, { fontWeight: '700' }]}>{CHECKS.find(x => x.kind === c.kind)?.label ?? c.kind}</Text>
          <Text style={T.small}>{$t("app.screens.MyTrust.sent_on", "Sent {day}").replace('{day}', date(c.at))}{c.decidedAt ? ` · ${$t("app.screens.MyTrust.decided_on", "Decided {day}").replace('{day}', date(c.decidedAt))}` : ''}</Text>
          <Text style={[T.small, { color: c.again ? C.danger : C.inkSoft }]}>{checkLine(c)}</Text>
          {c.again && seals ? <Btn small kind="ghost" title={$t("app.screens.MyTrust.send_again", "Send again")} style={{ alignSelf: 'flex-start', marginTop: S.xs }} onPress={() => navigation.navigate('MyTrustAsk', { kind: c.kind, docs: c.docs })} /> : null}
        </View>)}</Card> : null}
      <Card><Text style={T.h3}>{$t("app.screens.MyTrust.my_documents", "My documents")}</Text><Text style={T.small}>{$t("app.screens.MyTrust.encrypted_and_used_only_for_a_check_you_", "Encrypted, and used only for a check you agree to.")}</Text>
        {d.docs.map(x => <React.Fragment key={x.id}><Ev motionKey="glow.r132_trust_vault_doc_verified" kind="pop" when={x.status === 'accepted'} trigger={x.status}><Ev motionKey="glow.r132_trust_vault_doc_again" kind="wobble" when={x.status === 'reupload'} trigger={x.status}><Ev motionKey="glow.r132_trust_vault_doc_review" kind="rise" when={x.status === 'in_review'} trigger={x.status}><Row icon="lock" title={`${DOCS[x.kind]?.label ?? x.kind}${x.last4 ? ` ending ${x.last4}` : ''}`} sub={sure === x.id ? 'Also stops a check that uses it' : docLine(x)}
          right={<Btn small kind="ghost" disabled={busy} title={sure === x.id ? 'Tap again' : 'Remove'} onPress={() => twice(x.id, () => act(() => call('DELETE', `/me/trust/docs/${x.id}`), 'Removed'))} />} /></Ev></Ev></Ev></React.Fragment>)}
        <Btn kind="ghost" title={$t("app.screens.MyTrust.add_a_document", "Add a document")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('MyTrustDoc')} /></Card></> : null}
    </>}{toast}</Screen>;
}

export function MyTrustDoc({ navigation, route }: any) {
  const vault = useConfig(on('trustVault')); const account = useSession(s => s.activeId); const { toast, show } = useToast(); const [busy, setBusy] = useState('');
  const empty: Draft = { kind: '', number: '', last4: '', fields: {}, files: [] }; const [d, setD] = useState<Draft>(empty); const [note, setNote] = useState('');
  useEffect(() => { setD(empty); if (vault) call<Catalogue>('GET', '/trust/seals/catalogue').then(c => setNote(c.aadhaarNote ?? '')).catch(() => {}); }, [account, vault]);   // what one account typed or uploaded is never saved by another
  const ends = route?.params?.ends === true, replace: string | undefined = route?.params?.replace;      // a driver's papers: the last day is asked, and a new paper takes the old one's place
  const only: string[] | undefined = route?.params?.kinds;      // sign-up: only the papers that can open the account
  const pick = (key: string) => setD({ ...empty, kind: key, ...(DOCS[key].ends && (ends || DOCS[key].ends === 'must') ? { ends: '' } : {}) });
  useEffect(() => { if (vault && only?.length === 1 && DOCS[only[0]]) pick(only[0]); }, [vault, only?.[0], account]);
  if (!vault) return <Off title={$t("app.screens.MyTrust.add_a_document", "Add a document")} of={['trustVault']} />;
  const k = DOCS[d.kind], most = k?.pics?.length ?? 2;
  const add = async (from: 'camera' | 'gallery' | 'pdf') => { if (busy || d.files.length >= most) return; setBusy('Uploading…'); const who = account;
    try { let f: any; if (from === 'pdf') { const r = await DocumentPicker.getDocumentAsync({ type: TRUST_MIME, copyToCacheDirectory: true }); const a = r.assets?.[0]; f = a && { uri: a.uri, name: a.name, mime: a.mimeType ?? '', size: a.size }; } else f = await pickMedia(from, 'images');
      if (!f) return; const id = await uploadTrustFile(f); if (useSession.getState().activeId === who) setD(x => ({ ...x, files: [...x.files, id].slice(0, most) })); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); } };
  const save = async () => { const p = docProblem(d); if (p) return show(p, 'err'); if (busy) return; setBusy('Saving…'); const who = account;
    try { await call('POST', '/me/trust/docs', { ...docBody(d), ...(replace ? { replaces: replace } : {}) }); if (useSession.getState().activeId !== who) return; setD(empty); navigation.goBack(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); } };
  return <Screen><Ev motionKey="both.r132_screen_doc_upload_enter" kind="rise"><Header title={$t("app.screens.MyTrust.add_a_document", "Add a document")} sub={$t("app.screens.MyTrust.encrypted_never_shown_on_your_profile", "Encrypted. Never shown on your profile.")} /></Ev>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>{Object.entries(DOCS).filter(([key, x]) => (only?.length ? only.includes(key) : !x.named)).map(([key, x]) => <Chip key={key} label={x.label} active={d.kind === key} onPress={() => pick(key)} />)}</View>
    {k ? <Card>
      {d.kind === 'aadhaar' ? <><Text style={T.small}>{note || 'Use only the masked Aadhaar, with just the last 4 digits showing. Never type the full number.'}</Text>
        <Field label={$t("app.screens.MyTrust.last_4_digits", "Last 4 digits")} value={d.last4} onChangeText={v => setD(x => ({ ...x, last4: v.replace(/\D/g, '').slice(0, 4) }))} keyboardType="number-pad" maxLength={4} /></>
        : !k.num ? null : <Field label={k.num} placeholder={k.eg} value={d.number} onChangeText={v => setD(x => ({ ...x, number: v }))} autoCapitalize="characters" autoCorrect={false} maxLength={30} />}
      {k.fields.map(([f, label]) => <Field key={f} label={label} value={d.fields[f] ?? ''} onChangeText={v => setD(x => ({ ...x, fields: { ...x.fields, [f]: v } }))} maxLength={120} autoCorrect={false} />)}
      {d.ends !== undefined ? <Field label={$t("app.screens.MyTrust.last_day_of_the_paper", "Last day of the paper")} placeholder="31/12/2027" value={d.ends} onChangeText={v => setD(x => ({ ...x, ends: v }))} keyboardType="numbers-and-punctuation" maxLength={10} /> : null}
      <Ev motionKey="glow.r132_trust_vault_doc_add" kind="rise" when={d.files.length > 0} trigger={d.files.length}><Text style={T.small}>{k.pics ? (d.files.length >= most ? `All ${most} photos added` : `Now add ${k.pics[d.files.length]}`) : k.both ? (d.files.length === 2 ? 'Both added' : `Now add ${k.both[d.files.length]}`) : d.files.length ? `${d.files.length} of 2 files added` : 'Add a photo or PDF (up to 2 files, 10 MB each)'}</Text></Ev>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginVertical: S.sm }}><Chip icon="camera" label={$t("app.screens.MyTrust.take_a_photo", "Take a photo")} onPress={() => add('camera')} /><Chip icon="image" label={$t("app.screens.MyTrust.photos", "Photos")} onPress={() => add('gallery')} />{k.pics ? null : <Chip icon="book" label={$t("app.screens.MyTrust.pdf", "PDF")} onPress={() => add('pdf')} />}</View>
      <Btn title={busy || 'Save document'} disabled={!!busy} onPress={save} /></Card> : null}{toast}</Screen>;
}

export function MyTrustAsk({ navigation, route }: any) {
  const teach = useConfig(on('teacherCheck'));      // the tutor's check has its own switch, also for one person or place
  const seals = useConfig(on('realmark')), vault = useConfig(on('trustVault')); const ready = seals && vault; const business = useConfig(on('trustcheck')); const [slab, setSlab] = useState(''); const account = useSession(s => s.activeId); const { toast, show } = useToast();
  const [c, setC] = useState<Catalogue | null>(null); const [docs, setDocs] = useState<Doc[]>([]); const [needs, setNeeds] = useState<{ item: string; level: string; have: boolean }[]>([]); const [err, setErr] = useState<string | null>(null);
  const [kind, setKind] = useState<string>(route?.params?.kind ?? ''); const [scope, setScope] = useState<'glow' | 'hush' | 'both'>('both'); const [pick, setPick] = useState<string[]>([]); const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false); const asked = useRef(0);
  const load = () => { if (!ready) return; const n = ++asked.current; setErr(null); setOk(false); Promise.all([call<Catalogue>('GET', '/trust/seals/catalogue'), call<Doc[]>('GET', '/me/trust/docs')]).then(([a, b]) => { if (n === asked.current) { setC(a); setDocs(b.filter(usable)); const again = againDocs(route?.params?.docs, b); if (again.length) setPick(p => (p.length ? p : again)); } }).catch(e => { if (n === asked.current) setErr(e.message); }); };
  useEffect(() => { setC(null); setPick([]); setKind(route?.params?.kind ?? ''); setSlab(''); load(); const off = navigation?.addListener?.('focus', load); return () => { asked.current++; off?.(); }; }, [ready, account]);      // back from adding a document: it is in the list
  const purpose = CHECKS.find(x => x.kind === kind)?.purpose;
  useEffect(() => { setNeeds([]); if (!ready || !purpose) return; let live = true; call<any>('GET', `/trust/needs?purpose=${purpose}&side=${scope === 'hush' ? 'hush' : 'glow'}`).then(r => { if (live) setNeeds((r.items ?? []).filter((i: any) => i.level !== 'off')); }).catch(() => {}); return () => { live = false; }; }, [purpose, scope, ready]);
  if (!ready) return <Off title={$t("app.screens.MyTrust.ask_for_a_seal", "Ask for a seal")} of={['trustVault', 'realmark']} />;
  const offered = CHECKS.filter(x => x.kind === 'teacher' ? teach : c?.seals.some(s => s.type === x.kind) && (x.kind !== BUSINESS || business));
  const send = async () => { if (busy || !c?.noticeText) return; if (!kind || !pick.length) return show('Choose a seal and at least one document.', 'err'); if (kind === BUSINESS && !slab) return show('Choose where your business works.', 'err'); if (!ok) return show('Please read the notice and agree first.', 'err'); setBusy(true); const who = account;
    try { await call('POST', '/me/trust/checks', checkBody({ kind, slab, scope, docs: pick, notice: c.notice })); if (useSession.getState().activeId === who) navigation.goBack(); }
    catch (e: any) { if (e?.status === 402) show('This check has a fee, and payments aren’t open yet. Nothing was sent.', 'err'); else { show(e.message, 'err'); if (e?.status === 409) load(); } } finally { setBusy(false); } };
  return <Screen><Ev motionKey="both.r132_screen_choose_seal_enter" kind="rise"><Header title={$t("app.screens.MyTrust.ask_for_a_seal", "Ask for a seal")} sub={$t("app.screens.MyTrust.a_person_on_our_team_checks_it", "A person on our team checks it")} /></Ev>
    {!c ? <LoadState loading={!err} err={err} onRetry={load} /> : !offered.length ? <><EmptyArt k="both.r132_screen_choose_seal_empty_art" icon="shield" /><Text style={T.body}>{$t("app.screens.MyTrust.no_seals_are_open_right_now", "No seals are open right now.")}</Text></> : <>
      {offered.map(x => <Row key={x.kind} icon={kind === x.kind ? 'check' : 'shield'} title={x.label} onPress={() => { setKind(x.kind); setOk(false); }} right={<Ev motionKey="glow.r132_seals_seal_choose" kind="pop" when={kind === x.kind} trigger={kind === x.kind}><Seal kind={x.kind} size={28} /></Ev>} />)}
      {kind === BUSINESS ? <Ev motionKey="both.r132_screen_business_verify_enter" kind="rise"><Card style={{ marginTop: S.sm }}><Text style={T.small}>{$t("app.screens.MyTrust.one_pan_of_the_business_or_its_owner_is_", "One PAN, of the business or its owner, is enough. A small shop can use a shop photo and a bill instead. GSTIN, Udyam and company papers are never needed. Small and home businesses are welcome.")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{SLABS.map(([k, l]) => <React.Fragment key={k}><Ev motionKey="glow.r132_trust_trustcheck_step" kind="pop" when={slab === k} trigger={slab === k}><Chip label={l} active={slab === k} onPress={() => { setSlab(k); setOk(false); }} /></Ev></React.Fragment>)}</View></Card></Ev> : null}
      <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.MyTrust.show_it_in", "Show it in")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginVertical: S.sm }}>{([['glow', 'Glow'], ['hush', 'Hush'], ['both', 'Both']] as const).map(([k, l]) => <React.Fragment key={k}><Ev motionKey="glow.r132_seals_seal_where_shows" kind="pop" when={scope === k} trigger={scope === k}><Chip label={l} active={scope === k} onPress={() => setScope(k)} /></Ev></React.Fragment>)}</View>
      {needs.length ? <Ev motionKey="glow.r132_trust_eligibility_pass" kind="pop" when={needs.every(n => n.have)}><Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.screens.MyTrust.what_it_takes", "What it takes")}</Text>{needs.map(n => <Text key={n.item} style={T.small}>{DOCS[n.item]?.label ?? n.item.replace(/_/g, ' ')}: {n.have ? 'you have it' : n.level}</Text>)}</Card></Ev> : null}
      <Text style={T.h3}>{$t("app.screens.MyTrust.use_these_documents", "Use these documents")}</Text>
      {docs.length ? docs.map(x => <Row key={x.id} icon={pick.includes(x.id) ? 'check' : 'lock'} title={`${DOCS[x.kind]?.label ?? x.kind}${x.last4 ? ` ending ${x.last4}` : ''}`} sub={docLine(x)} onPress={() => { setOk(false); setPick(p => (p.includes(x.id) ? p.filter(i => i !== x.id) : [...p, x.id].slice(0, 6))); }} />) : <><EmptyArt k="both.r132_screen_doc_upload_empty_art" icon="lock" /><Text style={T.small}>{$t("app.screens.MyTrust.you_have_no_documents_yet", "You have no documents yet.")}</Text></>}
      {kind === 'teacher' ? <Text style={T.small}>{$t("app.screens.MyTrust.add_a_teaching_paper_a_degree_a_certific", "Add a teaching paper: a degree, a certificate or a school card. Only our team sees it, and it is deleted when you leave.")}</Text> : null}
      <Btn small kind="ghost" title={kind === 'teacher' ? 'Add a teaching paper' : 'Add a document'} onPress={() => navigation.navigate('MyTrustDoc', kind === 'teacher' ? { kinds: ['teaching_paper'] } : undefined)} />
      <Card style={{ marginVertical: S.sm }}><Text style={T.small}>{c.noticeText || 'The notice couldn’t be read, so nothing can be sent yet.'}</Text>{c.noticeText ? <View style={{ marginTop: S.sm }}><Ev motionKey="glow.r132_trust_vault_consent" kind="pop" when={ok} trigger={ok}><Chip icon="check" label={ok ? 'I agree' : 'Tap to agree'} active={ok} onPress={() => setOk(v => !v)} /></Ev></View> : null}</Card>
      <Btn title={busy ? 'Sending…' : 'Send for checking'} disabled={busy || !ok || !c.noticeText} onPress={send} /></>}{toast}</Screen>;
}
