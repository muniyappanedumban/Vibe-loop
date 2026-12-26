// Vibe Desk app side (EM-07, vibeloop3's #337 /support/tickets): ask for help (Hush or Glow, topic, subject, details,
// screenshots/documents you uploaded), see the conversation, reply, reopen within 7 days, escalate after 48 h, rate.
// Reports about people or content stay in Speak Up; this is for help with your account, payments, bugs and feedback.
import { SkyStars } from '../components/SkyGlyph';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, View, Text, Image, Pressable, ActivityIndicator } from 'react-native';
import { Icon } from '../components/Icon';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadState, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { AvailabilityBadge } from './Hub';
import { useConfig } from '../lib/config';
import { AboutAnOrder } from './shop/bits';
import { useSkyline } from '../theme/skylineHooks';
import { MORE, suggestCategory, thingsFor, type Thing } from '../lib/ticketCategory';
import { plainState } from '../lib/plainState';
import { feature, useSwitch } from '../lib/config';
import { troubleshootBundle } from '../lib/recovery';
import { APP_VERSION, useSession } from '../lib/api';
import { dateTime } from '../lib/locale';
// L1776 (recovery, OFF): app facts (version, phone system, last sync; nothing personal) go under the details so support needn't ask.
const ABOUT_PAGE: Record<string, string> = { order: 'ShopOrder' };      // the page of the thing itself
const withAppDetails = (d: string) => (feature('recovery') ? `${d}\n\n— App details —\n${troubleshootBundle({ version: APP_VERSION, configVersion: useConfig.getState().cfg.version, lastSync: useSession.getState().lastSync, online: online() })}` : d);

const SHOTS_MAX = 3;
const TOPICS: [string, string][] = [['account', 'Account'], ['login', 'Signing in'], ['payment', 'Payments'], ['ads_billing', 'Ads billing'], ['technical', 'Something broken'], ['privacy_help', 'Privacy'], ['feature_request', 'Idea'], ['feedback', 'Feedback']];
// supportKinds (OFF): more topics, and the order, table or ride the request is about.
const MORE_WORDS = (): Record<typeof MORE[number], string> => ({ food: $t('app.support.kind_food', 'Food order'), takeaway: $t('app.support.kind_takeaway', 'Pickup order'), delivery: $t('app.support.kind_delivery', 'Delivery'), table: $t('app.support.kind_table', 'Table booking'),
  booking: $t('app.support.kind_booking', 'A visit I booked'), ride: $t('app.support.kind_ride', 'A ride'), driver: $t('app.support.kind_driver', 'My work as a driver'), restaurant: $t('app.support.kind_restaurant', 'My restaurant or store'), vendor: $t('app.support.kind_vendor', 'Selling here'),
  refund_help: $t('app.support.kind_refund', 'Money back'), subscription: $t('app.support.kind_plan', 'My plan') });
/** One of the person's own things, in one line a screen reader reads whole. */
const thingLine = (x: Thing) => [x.sub, plainState(x.state, $t), x.at ? dateTime(x.at) : ''].filter(Boolean).join(' · ');
const STATUS: Record<string, string> = { open: 'New', assigned: 'Assigned', reviewing: 'In progress', waiting: 'Waiting for you', internal: 'With our team', escalated: 'Escalated', actioned: 'Resolved', closed: 'Closed', reopened: 'Reopened' };

export function ContactSupport({ navigation, route }: any) {
  const { toast, show } = useToast(); const [module, setModule] = useState<'glow' | 'hush'>(route?.params?.module === 'hush' ? 'hush' : 'glow');
  const autoOn = useConfig(x => x.cfg.features.ticketAutoCategory === true);   // R71 #47 (OFF)
  const given = TOPICS.some(([k]) => k === route?.params?.category) || (feature('supportKinds') && (MORE as readonly string[]).includes(route?.params?.category)) ? String(route.params.category) : '';      // a page that knows the topic picks it
  const [cat, setCat] = useState(given); const [picked, setPicked] = useState(!!given); const [subject, setSubject] = useState(String(route?.params?.subject ?? route?.params?.about ?? '').slice(0, 120)); const [details, setDetails] = useState(String(route?.params?.details ?? '').slice(0, 1500)); const [busy, setBusy] = useState(false);
  const guess = autoOn && !picked ? suggestCategory(`${subject} ${details}`) : null;
  // UX gap 12 (ticketPhotos, OFF): up to 3 screenshots or photos from the phone, uploaded as the person's own files (the route always took them).
  const shotsOn = useSwitch('ticketPhotos'); const [shots, setShots] = useState<{ uri: string; url: string }[]>([]); const [upping, setUpping] = useState(false);
  const addShot = async () => {
    if (upping || shots.length >= SHOTS_MAX) return;
    let f; try { f = await pickMedia('gallery', 'images'); } catch (e: any) { return show(e?.message ?? $t('app.screens.SupportTickets.shot_failed', 'Could not open your photos'), 'err'); }
    if (!f) return; setUpping(true);
    try { const up = await uploadMedia(f.uri, f.mime, f.mime.includes('png') ? 'screenshot.png' : 'screenshot.jpg'); setShots(x => [...x, { uri: f!.uri, url: up.url }].slice(0, SHOTS_MAX)); }
    catch (e: any) { show(e?.message ?? $t('app.screens.SupportTickets.shot_failed_up', 'The picture did not upload. Try again'), 'err'); }
    finally { setUpping(false); }
  };
  const kindsOn = useSwitch('supportKinds'); const [things, setThings] = useState<Thing[] | null>(null); const [thingsErr, setThingsErr] = useState<string | null>(null); const [thing, setThing] = useState<Pick<Thing, 'type' | 'id'> | null>(route?.params?.thing ?? null);
  const loadThings = () => { setThingsErr(null); call<{ things: Thing[] }>('GET', '/support/kinds').then(r => setThings(r.things)).catch(e => setThingsErr(e?.message ?? $t('app.support.things_failed', 'Your orders and rides could not be read'))); };
  useEffect(() => { if (kindsOn && online()) loadThings(); }, [kindsOn]);
  const topics: [string, string][] = kindsOn ? [...Object.entries(MORE_WORDS()), ...TOPICS] : TOPICS; const fit = kindsOn ? thingsFor(cat, things ?? []) : [];
  useEffect(() => { if (guess) setCat(guess); }, [guess]);
  const sending = useRef(false);      // one ticket for two quick taps
  const send = async () => {
    if (!online()) return show('Sign in to contact support', 'err');
    if (sending.current) return; sending.current = true; setBusy(true);
    try { const t = await call<any>('POST', '/support/tickets', { module, category: cat, subject: subject.trim(), details: withAppDetails(details.trim()), ...(shotsOn && shots.length ? { attachments: shots.map(x => x.url) } : {}), ...(kindsOn && thing && (route?.params?.thing === thing || fit.some(x => x.id === thing.id)) ? { about: { type: thing.type, id: thing.id } } : {}) });
      if (t.possibleDuplicateOf) show(`Sent. You may already have ticket ${t.possibleDuplicateOf} about this.`); else show(`Ticket ${t.ticket} sent`);
      navigation.replace('SupportTicket', { id: t.id }); }
    catch (e: any) { show(e.message, 'err'); } finally { sending.current = false; setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.SupportTickets.contact_support", "Contact support")} sub={$t("app.screens.SupportTickets.a_person_on_our_team_replies_here", "A person on our team replies here")} />
      <AvailabilityBadge />
      {route?.params?.about ? null : <AboutAnOrder navigation={navigation} />}
      <Field label={$t("app.screens.SupportTickets.subject", "Subject")} value={subject} onChangeText={setSubject} maxLength={120} placeholder={$t("app.screens.SupportTickets.e_g_can_t_upload_a_video", "e.g. Can't upload a video")} />
      <Field label={$t("app.screens.SupportTickets.what_happened", "What happened?")} value={details} onChangeText={setDetails} multiline maxLength={2000} placeholder={$t("app.screens.SupportTickets.steps_what_you_expected_what_you_saw", "Steps, what you expected, what you saw")} />
      <Text style={[T.small, { marginBottom: 8 }]} accessibilityRole="header">{$t("app.screens.SupportTickets.what_is_it_about", "What is it about?")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{topics.map(([k, l]) => <Chip key={k} label={l} active={cat === k} onPress={() => { setCat(k); setPicked(true); }} />)}</View>
      {guess && cat === guess ? <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.SupportTickets.topic_suggested_from_what_you_wrote_tap_", "Topic suggested from what you wrote. Tap another to change it.")}</Text> : null}
      {kindsOn && thingsErr ? <LoadState err={thingsErr} onRetry={loadThings} /> : null}
      {fit.length ? <View style={{ marginBottom: 12 }}><Text style={[T.small, { marginBottom: 8 }]} accessibilityRole="header">{$t('app.support.which_one', 'Which one is it about? (you can leave this out)')}</Text>
        {fit.map(x => { const sel = thing?.id === x.id; return <Pressable key={x.type + x.id} onPress={() => setThing(sel ? null : x)} accessibilityRole="radio" accessibilityState={{ selected: sel, checked: sel }} accessibilityLabel={`${x.title}. ${thingLine(x)}`}
          style={{ minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8, paddingHorizontal: 12, borderRadius: 12, borderWidth: sel ? 2 : 1, borderColor: sel ? C.violet : C.line, marginBottom: 6 }}>
          <View style={{ flex: 1 }}><Text style={T.body}>{x.title}</Text><Text style={T.small}>{thingLine(x)}</Text></View>{sel ? <Icon name="check" size={18} color={C.violet} /> : null}</Pressable>; })}</View> : null}
      <Text style={[T.small, { marginBottom: 8 }]} accessibilityRole="header">{$t("app.screens.SupportTickets.where_did_it_happen", "Where did it happen?")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{(['glow', 'hush'] as const).map(m => <Chip key={m} label={m === 'glow' ? 'Glow' : 'Hush'} active={module === m} onPress={() => setModule(m)} />)}</View>
      {shotsOn ? <View style={{ marginBottom: 12 }}>
        <Text style={[T.small, { marginBottom: 8 }]} accessibilityRole="header">{$t('app.screens.SupportTickets.shots', 'Screenshots (up to 3)')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {shots.map((x, i) => <View key={x.url} style={{ width: 72, height: 96, borderRadius: 10, overflow: 'hidden', backgroundColor: C.line }}>
            <Image source={{ uri: x.uri }} style={{ width: '100%', height: '100%' }} accessibilityLabel={$t('app.screens.SupportTickets.shot_n', 'Screenshot {n}').replace('{n}', String(i + 1))} />
            <Pressable onPress={() => setShots(v => v.filter(y => y.url !== x.url))} disabled={busy} accessibilityRole="button" accessibilityLabel={$t('app.screens.SupportTickets.shot_remove', 'Remove screenshot {n}').replace('{n}', String(i + 1))}
              style={{ position: 'absolute', top: 0, right: 0, width: 44, height: 44, alignItems: 'flex-end', justifyContent: 'flex-start', padding: 4 }}><View style={{ backgroundColor: 'rgba(0,0,0,.6)', borderRadius: 12, padding: 3 }}><Icon name="close" size={14} color="#fff" /></View></Pressable>
          </View>)}
          {shots.length < SHOTS_MAX ? <Pressable onPress={addShot} disabled={upping || busy} accessibilityRole="button" accessibilityLabel={$t('app.screens.SupportTickets.shot_add', 'Add a screenshot')}
            style={{ width: 72, height: 96, borderRadius: 10, borderWidth: 1.5, borderStyle: 'dashed', borderColor: C.inkSoft, alignItems: 'center', justifyContent: 'center', gap: 4 }}>
            {upping ? <ActivityIndicator color={C.inkSoft} /> : <Icon name="image" size={20} color={C.violet} />}<Text style={[T.tiny, { color: C.inkSoft, textAlign: 'center' }]}>{upping ? $t('app.screens.SupportTickets.shot_uploading', 'Uploading') : $t('app.screens.SupportTickets.shot_add_short', 'Add')}</Text></Pressable> : null}
        </View>
        <Text style={[T.tiny, { color: C.inkSoft, marginTop: 6 }]}>{$t('app.screens.SupportTickets.shot_hide', 'Cover passwords, codes and card numbers before you add a picture.')}</Text>
      </View> : null}
      <Btn title={busy ? 'Sending…' : upping ? $t('app.screens.SupportTickets.shot_wait', 'Wait for the picture…') : 'Send to support'} disabled={busy || upping || !cat || subject.trim().length < 4 || details.trim().length < 10} onPress={send} />
      <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.SupportTickets.never_share_your_password_or_otp_our_tea", "Never share your password or OTP — our team will never ask for them. To report a person or a post, use Speak Up.")}</Text>
    </Screen>{toast}</View>
  );
}

export function SupportTicket({ navigation, route }: any) {
  const id = route?.params?.id; const { toast, show } = useToast(); const [t, setT] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const sky = useSkyline('glow');      // R190 Skyline: the conversation as chat bubbles (staff left, you right); null (switch OFF) = today's cards
  const load = () => call<any>('GET', `/support/tickets/${id}`).then(x => { setT(x); setErr(null); }).catch(e => setErr(e.message));
  usePulled(() => load());
  useEffect(() => { load(); }, [id]);
  // EM-06-025 live chat (features.liveSupport, OFF): while support is there, answers appear by themselves. Only with this screen in front.
  const live = t?.live === true;
  useEffect(() => { if (!live || busy) return; let on = true; const timer = setInterval(() => { if (AppState.currentState === 'active' && navigation.isFocused()) call<any>('GET', `/support/tickets/${id}`).then(x => on && setT(x)).catch(() => {}); }, 8000);
    return () => { on = false; clearInterval(timer); }; }, [live, busy, id]);
  const act = async (path: string, body?: any, ok?: string) => { setBusy(true); try { setT(await call<any>('POST', `/support/tickets/${id}/${path}`, body)); if (ok) show(ok); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const rate = (n: number) => call<any>('POST', `/speakup/${id}/rate`, { stars: n }).then(() => { show('Thanks for rating'); load(); }).catch(e => show(e.message, 'err'));
  if (!t) return <Screen><Header title={$t("app.screens.SupportTickets.support", "Support")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const done = ['actioned', 'closed'].includes(t.status);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={t.subject ?? t.ticket} sub={`${t.ticket} · ${STATUS[t.status] ?? t.status}${t.module ? ` · ${t.module === 'hush' ? 'Hush' : 'Glow'}` : ''}`} />
      {live ? <Card style={{ marginBottom: 8, borderColor: C.mint }}><Text style={T.body} accessibilityLiveRegion="polite">{$t("app.screens.SupportTickets.live_now", "Support is here now. Stay on this page and the answers appear by themselves.")}</Text></Card> : null}
      {t.possibleDuplicateOf ? <Card style={{ marginBottom: 8 }}><Text style={T.small}>{$t("app.screens.SupportTickets.this_looks_like_ticket", "This looks like ticket")} {t.possibleDuplicateOf}. Our team may merge them.</Text></Card> : null}
      {t.mergedInto ? <Card style={{ marginBottom: 8 }}><Text style={T.small}>{$t("app.screens.SupportTickets.merged_into_another_ticket_replies_conti", "Merged into another ticket — replies continue there.")}</Text></Card> : null}
      {t.about ? <Card style={{ marginBottom: 8 }} onPress={t.about.at && ABOUT_PAGE[t.about.type] ? () => navigation.navigate(ABOUT_PAGE[t.about.type], { id: t.about.id }) : undefined}><Text style={T.tiny}>{$t('app.support.about', 'This is about')}</Text><Text style={T.body}>{t.about.title}</Text><Text style={T.small}>{thingLine(t.about)}</Text></Card> : null}
      <Card style={{ marginBottom: 8 }}><Text style={T.body}>{t.details}</Text></Card>
      {(t.conversation ?? []).map((m: any, i: number) => <Card key={i} style={sky ? { marginBottom: 6, maxWidth: '85%', alignSelf: m.from !== 'user' ? 'flex-start' : 'flex-end', borderRadius: 18, borderWidth: 0, backgroundColor: m.from !== 'user' ? sky.c.surface2 : sky.c.surface } : { marginBottom: 6, backgroundColor: m.from !== 'user' ? C.violetSoft : C.surface }}>
        <Text style={[T.tiny, { marginBottom: 4 }]}>{m.from === 'staff' ? 'LOOPVIB SUPPORT' : m.from === 'raji' ? $t('app.screens.SupportTickets.raji_auto', 'RAJI · AUTOMATIC') : 'YOU'} · {dateTime(new Date(m.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</Text>
        <Text style={T.body}>{m.text}</Text></Card>)}
      {!done && !t.mergedInto ? <><Field value={msg} onChangeText={setMsg} multiline maxLength={2000} placeholder={$t("app.screens.SupportTickets.reply_to_support", "Reply to support")} />
        <Btn title={busy ? 'Sending…' : 'Send reply'} disabled={busy || !msg.trim()} onPress={() => act('reply', { text: msg.trim() }, 'Sent').then(() => setMsg(''))} />
        {t.status !== 'escalated' ? <Btn small kind="ghost" title={$t("app.screens.SupportTickets.escalate_no_reply_after_48_h", "Escalate (no reply after 48 h)")} style={{ marginTop: 8 }} disabled={busy} onPress={() => act('escalate', undefined, 'Escalated')} /> : null}</> : null}
      {done ? <Card style={{ marginTop: 8 }}>
        {t.rating ? <Text style={T.small}>{$t("app.screens.SupportTickets.you_rated_this", "You rated this")} <SkyStars n={t.rating.stars} /></Text>
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}><Text style={T.small}>{$t("app.screens.SupportTickets.how_did_we_do", "How did we do?")}</Text>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={'★'.repeat(n)} onPress={() => rate(n)} />)}</View>}
        <Btn small kind="ghost" title={$t("app.screens.SupportTickets.not_fixed_reopen", "Not fixed? Reopen")} style={{ marginTop: 8 }} disabled={busy} onPress={() => act('reopen', undefined, 'Reopened')} />
      </Card> : null}
    </Screen>{toast}</View>
  );
}
