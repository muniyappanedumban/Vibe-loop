import { plainState } from '../lib/plainState';
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { keepTyped } from '../lib/smallRules';
import { date } from '../lib/locale';
// Brand enquiry forms (EM-13-112): "Work with me" on a creator's profile. Brands send a structured enquiry that lands in
// the creator's Enquiries inbox, not their DMs. The creator switches it on/off here and marks each one replied / declined / spam.
import React, { useEffect, useState } from 'react';
import { View, Text, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, ToggleRow, Chip, LoadError, useToast, LoadState } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { useSwitch } from '../lib/config';
import { RatesShown } from './BrandDeals';   // M5 rate card and quotations (rateCard, brandQuotes, OFF)

const BUDGET: Record<string, string> = { under_10k: 'Under ₹10k', '10k_50k': '₹10k–50k', '50k_2l': '₹50k–2L', '2l_plus': '₹2L+', not_sure: 'Not sure yet' };

/** Brand side: params { userId } */
export function WorkWithMe({ route, navigation }: any) {
  const uid = route?.params?.userId; const { toast, show } = useToast();
  const [f, setF] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const [brand, setBrand] = useState(''); const [email, setEmail] = useState(''); const [budget, setBudget] = useState('not_sure'); const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<any>('GET', `/users/${uid}/enquiry-form`).then(setF).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(load, [uid]);
  const send = () => { setBusy(true); call('POST', `/users/${uid}/enquiries`, { brand, email, budget, message: msg })
    .then(() => { show('Enquiry sent'); setTimeout(() => navigation.goBack(), 800); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.BrandEnquiry.work_with_me", "Work with me")} sub={f ? `Brand enquiry to ${f.name}` : 'Brand enquiry'} />
      {err ? <LoadError msg={err} onRetry={load} /> : !f ? <SkeletonCard media={false} /> : !f.open ? <Text style={T.small}>{$t("app.screens.BrandEnquiry.this_creator_isn_t_taking_brand_enquirie", "This creator isn't taking brand enquiries right now.")}</Text> : <>
        {f.note ? <Card style={{ marginBottom: 10 }}><Text style={T.small}>{f.note}</Text></Card> : null}
        <RatesShown rates={f.rates} />
        <Field label={$t("app.screens.BrandEnquiry.brand_or_company", "Brand or company")} value={brand} onChangeText={setBrand} maxLength={80} />
        <Field label={$t("app.screens.BrandEnquiry.contact_email_only_the_creator_sees_it", "Contact email (only the creator sees it)")} value={email} onChangeText={setEmail} keyboardType="email-address" autoCapitalize="none" maxLength={254} />
        <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.BrandEnquiry.budget", "Budget")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{f.budgets.map((b: string) => <Chip key={b} label={f.budgetLabels?.[b] ?? BUDGET[b] ?? b} active={budget === b} onPress={() => setBudget(b)} />)}</View>
        <Field label={$t("app.screens.BrandEnquiry.what_do_you_have_in_mind", "What do you have in mind?")} value={msg} onChangeText={setMsg} multiline maxLength={1500} />
        <Btn style={{ marginTop: 12 }} title={$t("app.screens.BrandEnquiry.send_enquiry", "Send enquiry")} disabled={busy || brand.trim().length < 2 || msg.trim().length < 10 || !email.includes('@')} onPress={send} />
      </>}
    </Screen>{toast}</View>
  );
}

/** Creator side: inbox + on/off. */
export function BrandEnquiries({ navigation }: any) {
  const quotes = useSwitch('brandQuotes'), card = useSwitch('rateCard');
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const given = React.useRef<string | undefined>(undefined); const [on, setOn] = useState<boolean | null>(null); const [note, setNote] = useState('');   // null: not known yet, so nothing is shown or saved
  const load = () => {
    if (!online()) return setErr('Sign in to see brand enquiries.'); setErr(null);
    call<any>('GET', '/me').then(m => { return call<any>('GET', `/users/${m.id}/enquiry-form`); }).then(f => { setOn(f.open); const was = given.current; given.current = f.note; setNote(n => keepTyped(n, was, f.note)); }).catch(e => setErr(e.message));
    call<any[]>('GET', '/me/enquiries').then(setRows).catch(e => setErr(e.message));
  };
  usePulled(load);
  useEffect(load, []);
  const save = (v: boolean, n = note) => call('PUT', '/me/enquiry-form', { on: v, note: n }).then(() => { setOn(v); show(v ? 'Brands can now send enquiries' : 'Enquiries switched off'); }).catch(e => show(e.message, 'err'));
  const mark = (id: string, status: string) => call('POST', `/me/enquiries/${id}`, { status })
    .then(() => setRows(r => status === 'spam' ? (r ?? []).filter(x => x.id !== id) : (r ?? []).map(x => x.id === id ? { ...x, status } : x))).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.BrandEnquiry.brand_enquiries", "Brand enquiries")} sub={$t("app.screens.BrandEnquiry.work_with_me_requests_kept_out_of_your_d", "Work-with-me requests, kept out of your DMs")} />
      <Card style={{ marginBottom: 10 }}>
        {on === null ? <Text style={T.small}>{err ? 'Not loaded' : 'Loading…'}</Text> : <>
        <ToggleRow label={$t("app.screens.BrandEnquiry.show_work_with_me_on_my_profile", "Show “Work with me” on my profile")} value={on} onChange={v => save(v)} />
        <Field label={$t("app.screens.BrandEnquiry.note_for_brands_optional", "Note for brands (optional)")} value={note} onChangeText={setNote} onEndEditing={() => on && save(true, note)} maxLength={300} /></>}
      </Card>
      {card || quotes ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>{card ? <Chip label={$t('app.screens.BrandDeals.my_card', 'My rate card')} onPress={() => navigation.navigate('RateCard')} /> : null}
        {quotes ? <Chip label={$t('app.screens.BrandDeals.title', 'Quotations')} onPress={() => navigation.navigate('BrandDeals')} /> : null}</View> : null}
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={$t("app.screens.BrandEnquiry.no_enquiries_yet", "No enquiries yet.")} /> :
        rows.map(r => <Card key={r.id} style={{ marginBottom: 8 }}>
          <Text style={T.h3}>{r.brand} · {r.budgetLabel ?? BUDGET[r.budget] ?? r.budget}</Text>
          <Text style={T.small}>{sayWith($t('app.screens.BrandEnquiry.from', "from {x}"), r.from.name)} (@{String(r.from.handle).replace(/^@/, '')}) · {date(r.at)} · {plainState(r.status, $t)}</Text>
          <Text style={[T.body, { marginVertical: 6 }]}>{r.message}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            <Btn small title={$t("app.screens.BrandEnquiry.reply_by_email", "Reply by email")} onPress={() => { Linking.openURL(`mailto:${r.email}?subject=${encodeURIComponent('Re: ' + r.brand)}`); mark(r.id, 'replied'); }} />
            {quotes && r.status !== 'declined' ? <Btn small kind="ghost" title={$t('app.screens.BrandDeals.write', 'Write a quotation')} onPress={() => navigation.navigate('BrandDeals', { enquiryId: r.id, brand: r.brand })} /> : null}
            {r.status === 'new' ? <Btn small kind="ghost" title={$t("app.screens.BrandEnquiry.decline", "Decline")} onPress={() => mark(r.id, 'declined')} /> : null}
            <Btn small kind="ghost" title={$t("app.screens.BrandEnquiry.spam", "Spam")} onPress={() => mark(r.id, 'spam')} />
          </View>
        </Card>)}
    </Screen>{toast}</View>
  );
}
