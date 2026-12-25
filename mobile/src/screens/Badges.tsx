// Verification badges (vlq #348): see which badge types are open, apply (18+), withdraw before review, and see results.
// Paid reviews go through the price book quote → PaySheet; payment never buys approval — staff decide.
import { usePayShown } from '../lib/payShown';
import { t as $t, useFeature } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T, C } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { PaySheet, PayOrder } from '../components/PaySheet';

type BType = { type: string; label: string; paid: boolean; sku: string };
type Mine = { badges: string[]; verified: boolean; requests: { type: string; status: string; reason?: string }[] };
const STATUS: Record<string, string> = { pending: 'In review', approved: 'Approved', rejected: 'Not approved', withdrawn: 'Withdrawn', closed_unreviewed: 'Closed — refunded', revoked: 'Removed' };

export function Badges({ navigation }: any) {
  const { toast, show } = useToast(); const shown = usePayShown('service');
  const [types, setTypes] = useState<BType[] | null>(null); const [mine, setMine] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null);
  const [note, setNote] = useState<Record<string, string>>({}); const [busy, setBusy] = useState(false); const [pay, setPay] = useState<PayOrder | null>(null);
  const load = () => Promise.all([call<BType[]>('GET', '/badges/types'), call<Mine>('GET', '/me/badges')]).then(([t, m]) => { setTypes(t); setMine(m); setErr(null); }).catch(e => setErr(e.message));
  const sealsOn = useFeature('trust');   // one badge system: badges are seals then, the server refuses here
  usePulled(load);
  useEffect(() => { if (online() && !sealsOn) load(); }, [sealsOn]);
  if (!online()) return <Screen><Header title={$t("app.screens.Badges.badges", "Badges")} /><Text style={T.small}>{$t("app.screens.Badges.sign_in_to_request_a_badge", "Sign in to request a badge.")}</Text></Screen>;
  if (sealsOn) return <Screen><Header title={$t("app.screens.Badges.badges", "Badges")} /><Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.Badges.now_seals", "Badges are now seals. Ask for one in Trust & seals.")}</Text><Btn title={$t("app.screens.Badges.open_seals", "Open Trust & seals")} onPress={() => navigation.navigate('MyTrust')} /></Screen>;
  const req = (t: string) => mine?.requests.find(r => r.type === t);
  const apply = async (b: BType, orderId?: string) => { setBusy(true);
    try { await call('POST', `/me/badges/${b.type}/apply`, { note: note[b.type] ?? '', orderId }); show('Request sent — staff will review it'); load(); }
    catch (e: any) {
      if (e.status === 402 && b.paid) { try { const q = await call<any>('POST', '/pricing/quote', { items: [{ code: b.sku }] }); const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {}); setPay({ ...r, amount: q.total }); show('Pay for the review, then tap Apply again with the confirmed payment'); } catch (e2: any) { show(e2.message, 'err'); } }
      else show(e.message, 'err');
    } finally { setBusy(false); } };
  const withdraw = async (t: string) => { setBusy(true); try { await call('POST', `/me/badges/${t}/withdraw`); show('Withdrawn — any review fee is refunded'); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <Screen>
      <Header title={$t("app.screens.Badges.badges", "Badges")} sub={$t("app.screens.Badges.show_people_your_account_is_who_it_says_", "Show people your account is who it says it is")} />
      {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      {mine?.badges.length ? <Card><Text style={T.h3}>{$t("app.screens.Badges.your_badges", "Your badges")}</Text><Text style={T.body}>{mine.badges.map(b => types?.find(t => t.type === b)?.label ?? b).join(' · ')}</Text></Card> : null}
      {types && !types.length ? <Card><Text style={T.small}>{$t("app.screens.Badges.no_badges_are_open_for_requests_right_no", "No badges are open for requests right now.")}</Text></Card> : null}
      {(types ?? []).filter(b => shown || !b.paid || req(b.type) || mine?.badges.includes(b.type)).map(b => { const r = req(b.type); const has = mine?.badges.includes(b.type); return (
        <Card key={b.type} style={{ marginTop: S.md }}>
          <Text style={T.h3}>{b.label}</Text>
          <Text style={T.small}>{b.paid ? 'A review fee applies. Paying doesn’t guarantee approval; if no review happens, it’s refunded.' : 'Free to request. Staff review every request.'}</Text>
          {has ? <Text style={[T.body, { marginTop: 6 }]}>{$t("app.screens.Badges.you_have_this_badge", "You have this badge.")}</Text>
            : r?.status === 'pending' ? <View style={{ marginTop: 8, gap: 6 }}><Text style={T.body}>{$t("app.screens.Badges.in_review", "In review")}</Text><Btn small kind="ghost" title={$t("app.screens.Badges.withdraw", "Withdraw")} disabled={busy} onPress={() => withdraw(b.type)} /></View>
            : <View style={{ marginTop: 8, gap: 6 }}>
                {r ? <Text style={T.small}>{$t("app.screens.Badges.last_request", "Last request:")} {STATUS[r.status] ?? r.status}{r.reason ? ` — ${r.reason}` : ''}</Text> : null}
                <Field placeholder={$t("app.screens.Badges.tell_staff_why_links_to_your_work_busine", "Tell staff why (links to your work, business name…)")} value={note[b.type] ?? ''} onChangeText={(v: string) => setNote(n => ({ ...n, [b.type]: v }))} maxLength={500} />
                <Btn small title={$t("app.screens.Badges.apply", "Apply")} disabled={busy || (b.paid && !shown)} onPress={() => apply(b)} />
              </View>}
        </Card>); })}
      <PaySheet order={pay} title={$t("app.screens.Badges.badge_review_fee", "Badge review fee")} onClose={() => setPay(null)} />
      {toast}
    </Screen>
  );
}
