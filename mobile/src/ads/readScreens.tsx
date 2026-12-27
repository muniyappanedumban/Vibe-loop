// Ads Manager app (R176), the read screens (bg vibeloop4; the act screens are tab vibeloop4's). View only: nothing here saves,
// charges or sends. A page shows only while its switch and the person's role allow it (gates.ts, the website's rules).
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Header, LoadState, Screen } from '../components/UI';
import { Card } from '../components/CompactCard';
import { ApiError } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { Advertiser, Campaign, Invoice, loadAccount, loadCampaigns, loadInvoices } from './api';
import { rupees, statusLabel } from './model';
import { statusText, sayText } from './adExtras';
import { sayOf } from './adWords';
import { mayOpen, shownPages } from './gates';
import { samePages } from '../lib/adSame';
import { sameTitle } from './samePages';
import { OutreachLeads } from './outreachLeads';
import { LeadChatBtn, FormGroups } from './leadChat';
import { AdPicture } from './adPicture';
import { AdRun, useAdOptions } from './shopAd';
import { CampaignLevels } from './levels';
import { AdSizes } from './adSizes';   // adsPhonePreview (OFF): feed, story and reel sizes with what is missing
import { dayWord, reachWord, type FinalWord } from '../lib/finalLabel';   // finalLabels (OFF)
import { Fx, useMotion } from '../lib/motion';
import { Billing, BizNotice, NoticeCursor, CampaignFull, CreativeRow, GoalResults, Guide, InvoiceFull, Lead, LibraryAd, Report, Suggestion, archiveCampaign, campaignAction, changeBudget, loadOrg, loadNotices, markNoticeRead, setLeadStage, unarchiveCampaign, loadAdLibrary, loadBilling, loadCreatives, loadFeatures, loadGuide, loadGuides, loadSuggestions, loadInvoice, loadLeads, loadReport, loadResults } from './readApi';
import { ACTION_WORDS, CampaignAction, budgetOn, checkBudget, mayEditBudget, STAGES, STAGE_LABEL, campaignActions, canSetStage, stageError, stageOf } from './actModel';
import { countOrDash, ctrText, dayText, dayTotals, leadLine, paragraphs, rateText, taxRows } from './readModel';
import { num } from '../lib/locale';

function useLoad<X>(fn: () => Promise<X>, deps: unknown[] = []) {
  const [data, setData] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(() => { setErr(null); fn().then(setData).catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')); }, deps);
  useEffect(() => { run(); }, [run]);
  return { data, err, run };
}

const Note = ({ text, retry }: { text: string; retry?: () => void }) => <Card style={{ marginBottom: S.md }}><Text style={T.body} accessibilityRole={retry ? 'alert' : undefined}>{text}</Text>{retry ? <Btn small kind="ghost" icon="undo" title={$t('app.components.UI.try_again', 'Try again')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={retry} /> : null}</Card>;
/** One place for "still loading" and "could not load" of a page that reads one thing. */
const Wait = ({ q }: { q: { data: unknown; err: string | null; run: () => void } }) => q.err ? <Note text={q.err} retry={q.run} /> : q.data === null ? <LoadState loading /> : null;
/** No business account yet: say so with a way to make one (the same page Business shows). */
export const noAccount = (e?: string | null) => !!e && /no business account/i.test(e);
export const CreateAccount = ({ open }: { open: () => void }) => <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t('app.ads.no_account', 'No business account yet')}</Text>
  <Text style={[T.small, { marginTop: 4 }]}>{$t('app.ads.no_account_sub', 'Create one to make ads and see reports. LoopVib checks every business first.')}</Text>
  <Btn small title={$t('app.ads.create_account', 'Create a business account')} style={{ marginTop: 10, alignSelf: 'flex-start' }} onPress={open} /></Card>;
const Row = ({ label, value }: { label: string; value: string }) => (
  <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: S.xs }}><Text style={T.small}>{label}</Text><Text style={T.body}>{value}</Text></View>
);


/** The act rows bg vibeloop4 took: what this campaign may do now, each confirmed first; nothing is sent until the person confirms,
 *  and the server's own refusal is shown as it said it. */
function CampaignActions({ campaign, can, hold, onChanged }: { hold?: boolean; campaign: Campaign; can?: string[]; onChanged: (c: Campaign) => void }) {
  const [ask, setAsk] = useState<CampaignAction | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const acts = campaignActions(campaign.status, can).filter(a => !hold || (a !== 'pause' && a !== 'resume'));      // Hold / Run again stand in their place
  if (!acts.length) return null;
  const go = async (a: CampaignAction) => {
    setBusy(true); setErr(null);
    try {
      const c = a === 'archive' ? await archiveCampaign(campaign.id) : a === 'unarchive' ? await unarchiveCampaign(campaign.id) : await campaignAction(campaign.id, a);
      setAsk(null); onChanged({ ...campaign, ...c });
    } catch (e: unknown) { setErr(e instanceof ApiError ? e.message : 'That didn’t go through. Check your connection and try again.'); }
    finally { setBusy(false); }
  };
  return <Card>
    {ask ? <>
      <Text style={T.body}>{ACTION_WORDS[ask].confirm}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        <Btn small title={ACTION_WORDS[ask].button} disabled={busy} onPress={() => go(ask)} />
        <Btn small kind="ghost" title={$t("app.ads.readScreens.keep_it_as_it_is", "Keep it as it is")} disabled={busy} onPress={() => { setAsk(null); setErr(null); }} />
      </View>
    </> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {acts.map(a => <Btn key={a} small kind={a === 'cancel' ? 'danger' : 'ghost'} title={ACTION_WORDS[a].button} onPress={() => { setErr(null); setAsk(a); }} />)}
    </View>}
    {err ? <Text style={[T.small, { marginTop: S.xs }]} accessibilityLiveRegion="polite">{err}</Text> : null}
  </Card>;
}


/** R177: change a running campaign's budget (behind adsBudgetChange). Writers may lower it; only the owner sees the raise. Checked
 *  here first, confirmed, then sent; the server checks again and its words are shown. A large raise waits for a second person. */
function BudgetChange({ campaign, can, owner, onChanged }: { campaign: Campaign; can?: string[]; owner: boolean; onChanged: (c: Campaign) => void }) {
  const [open, setOpen] = useState(false); const [text, setText] = useState(''); const [why, setWhy] = useState('');
  const [ask, setAsk] = useState<{ paise: number; raise: boolean } | null>(null); const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null); const moBudget = useMotion('glow.budget_slider');
  if (!mayEditBudget(campaign.status, can)) return null;
  const check = () => { const r = checkBudget(text, why, campaign, owner); if (r.ok) { setMsg(null); setAsk({ paise: r.paise, raise: r.raise }); } else setMsg(r.error); };
  const send = async () => {
    if (!ask) return; setBusy(true); setMsg(null);
    try {
      const r = await changeBudget(campaign.id, ask.paise, why.trim());
      if ('approvalRequired' in r && r.approvalRequired) setMsg('Waiting for approval: a raise this large needs a second person. The budget changes once they approve.');
      else { onChanged({ ...campaign, ...(r as Campaign) }); setMsg('Budget changed.'); setOpen(false); setText(''); setWhy(''); }
      setAsk(null);
    } catch (e: unknown) { setMsg(e instanceof ApiError ? e.message : 'That didn’t go through. Check your connection and try again.'); setAsk(null); }
    finally { setBusy(false); }
  };
  return <Card>
    <Text style={T.h3}>{$t("app.ads.readScreens.budget", "Budget")}</Text>
    <Fx on={moBudget} kind="slide" trigger={campaign.budget} changesOnly><Text style={T.small}>{rupees(campaign.budget)} · spent {rupees(campaign.spent)}{owner ? '' : ' · you can lower it; only the owner can raise it'}</Text></Fx>
    {!open ? <Btn small kind="ghost" title={$t("app.ads.readScreens.change_budget", "Change budget")} onPress={() => { setOpen(true); setMsg(null); }} /> : ask ? <>
      <Text style={[T.body, { marginTop: S.sm }]}>{(ask.raise ? $t("app.ads.readScreens.raise_budget", "Raise the budget from {from} to {to}? More can be spent from your wallet.") : $t("app.ads.readScreens.lower_budget", "Lower the budget from {from} to {to}?")).replace('{from}', () => rupees(campaign.budget)).replace('{to}', () => rupees(ask.paise))}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        <Btn small title={ask.raise ? 'Raise budget' : 'Lower budget'} disabled={busy} onPress={send} />
        <Btn small kind="ghost" title={$t("app.ads.readScreens.keep_it_as_it_is", "Keep it as it is")} disabled={busy} onPress={() => setAsk(null)} />
      </View>
    </> : <>
      <TextInput value={text} onChangeText={setText} keyboardType="decimal-pad" placeholder={$t("app.ads.readScreens.new_budget_in", "New budget in ₹")} accessibilityLabel={$t("app.ads.readScreens.new_budget_in_rupees", "New budget in rupees")} maxLength={12} style={[T.body, { paddingVertical: S.sm }]} />
      <TextInput value={why} onChangeText={setWhy} placeholder={$t("app.ads.readScreens.why_shown_in_your_notices", "Why (shown in your notices)")} accessibilityLabel={$t("app.ads.readScreens.reason_for_the_change", "Reason for the change")} maxLength={300} style={[T.body, { paddingVertical: S.sm }]} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <Btn small title={$t("app.ads.readScreens.next", "Next")} onPress={check} />
        <Btn small kind="ghost" title={$t("app.ads.readScreens.close", "Close")} onPress={() => { setOpen(false); setMsg(null); }} />
      </View>
    </>}
    {msg ? <Text style={[T.small, { marginTop: S.xs }]} accessibilityLiveRegion="polite">{msg}</Text> : null}
  </Card>;
}

/** Campaign detail (row 3): what was set, what the goal achieved, and the numbers by day. */
export function CampaignDetail({ campaign, onBack }: { campaign: Campaign; onBack: () => void }) {
  // There is no GET for one campaign (only PUT and DELETE on /business/campaigns/{cid}): what was set comes from the list row,
  // and from the report when the role may read reports (it carries the whole campaign).
  const cid = campaign.id; const opts = useAdOptions();
  const [now, setNow] = useState<Campaign>(campaign); const acct = useLoad<Advertiser>(loadAccount);
  const feats = useLoad<Record<string, unknown>>(loadFeatures); const org = useLoad<{ myRole?: string } | 'none'>(loadOrg);
  const r = useLoad<GoalResults>(() => loadResults(cid), [cid]);
  const rep = useLoad<Report>(() => loadReport(cid), [cid]); const moLive = useMotion('glow.campaign_live');
  const hold = opts?.on.hold === true && !!now.state;
  const tot = rep.data ? dayTotals(rep.data.byDay ?? []) : null;
  const c = { data: ({ ...(rep.data ?? campaign), status: now.status }) as CampaignFull, err: null as string | null };
  const fl = useSwitch('finalLabels'); const shut = fl ? (rep.data as { closedBefore?: string } | null)?.closedBefore : null;      // finalLabels (OFF): days the server closed are final
  const fw = (w: FinalWord | null) => (w ? ` · ${w === 'final' ? $t("app.ads.final", "Final") : $t("app.ads.estimated", "Estimated")}` : '');
  return <Screen>
    <Fx on={moLive && now.status === 'active'} kind="stamp" trigger={now.status}><Header title={c.data?.name ?? 'Campaign'} sub={c.data ? sayText(sayOf(c.data)) : undefined} onBack={onBack} /></Fx>
    {c.err ? <Note text={c.err} /> : null}
    {hold ? <AdRun c={now} can={!acct.data?.can || acct.data.can.includes('campaigns.write')} onChanged={x => setNow(v => ({ ...v, ...x }))} /> : null}
    <CampaignActions campaign={now} can={acct.data?.can} hold={hold} onChanged={setNow} />
    {budgetOn(feats.data) && acct.data ? <BudgetChange campaign={now} can={acct.data.can} owner={org.data ? canSetStage(org.data) : false} onChanged={setNow} /> : null}
    {c.data ? <Card>
      <Row label={$t("app.ads.readScreens.goal", "Goal")} value={statusLabel(c.data.objective)} />
      <Row label={$t("app.ads.readScreens.budget", "Budget")} value={rupees(c.data.budget)} />
      {c.data.dailyCap ? <Row label={$t("app.ads.readScreens.a_day_at_most", "A day at most")} value={rupees(c.data.dailyCap)} /> : null}
      <Row label={$t("app.ads.readScreens.spent", "Spent")} value={rupees(c.data.spent)} />
      <Row label={$t("app.ads.readScreens.runs", "Runs")} value={`${dayText(c.data.startAt)} to ${dayText(c.data.endAt)}`} />
      {c.data.reviewNote ? <Text style={[T.small, { marginTop: S.xs }]}>{c.data.reviewNote}</Text> : null}
    </Card> : null}
    {r.data ? <Card>
      <Text style={T.tiny}>{r.data.label.toUpperCase()}</Text>
      <Text style={T.h2}>{r.data.measured ? countOrDash(r.data.count) : '—'}</Text>
      {r.data.costPer != null ? <Text style={T.small}>{$t("app.ads.readScreens.n_each", "{amount} each").replace('{amount}', () => rupees(r.data!.costPer!))}</Text> : null}
      {r.data.valuePaise && r.data.returnOnSpend != null ? <Text style={T.small}>{$t("app.ads.readScreens.return_on_spend", "Return on ad spend {n}× · {amount} in results you reported").replace('{n}', () => String(r.data!.returnOnSpend)).replace('{amount}', () => rupees(r.data!.valuePaise!))}</Text> : null}
      {r.data.note ? <Text style={T.small}>{r.data.note}</Text> : null}
    </Card> : null}
    {rep.data && tot ? <Card>
      <Row label={$t("app.ads.readScreens.impressions", "Impressions")} value={countOrDash(rep.data.impressions)} />
      <Row label={$t("app.ads.readScreens.clicks", "Clicks")} value={countOrDash(rep.data.clicks)} />
      <Row label={$t("app.ads.readScreens.click_rate", "Click rate")} value={ctrText(rep.data.impressions, rep.data.clicks)} />
      <Row label={$t("app.ads.readScreens.reach", "Reach")} value={countOrDash(rep.data.reach) + fw(reachWord(now.status, shut))} />
      {rep.data.refunded ? <Row label={$t("app.ads.readScreens.refunded", "Refunded")} value={rupees(rep.data.refunded)} /> : null}
      {rep.data.metricsNote ? <Text style={T.small}>{rep.data.metricsNote}</Text> : null}
      {(rep.data.byDay ?? []).slice(-14).reverse().map(d => <Row key={d.day} label={d.day + fw(dayWord(d.day, shut))} value={`${num(d.impressions)} seen · ${d.clicks} clicks · ${rupees(d.spend)}`} />)}
    </Card> : null}
    <AdSizes c={{ ...(rep.data ?? campaign), id: cid }} />
    <CampaignLevels id={cid} budget={now.budget} ended={['cancelled', 'completed', 'rejected', 'archived'].includes(now.status)} />
  </Screen>;
}

function LeadsView({ onBack }: { onBack: () => void }) {
  const q = useLoad<{ leads: Lead[]; retentionDays: number }>(loadLeads); const moLead = useMotion('glow.lead_arrives');
  const org = useLoad<{ myRole?: string } | 'none'>(loadOrg); const owner = org.data ? canSetStage(org.data) : false;
  const [ask, setAsk] = useState<{ id: string; stage: string } | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<{ id: string; text: string } | null>(null);
  const [stages, setStages] = useState<Record<string, string>>({});
  const save = async (lid: string, stage: string) => {
    setBusy(true); setErr(null);
    try { const r = await setLeadStage(lid, stage); setStages(x => ({ ...x, [lid]: r.stage })); setAsk(null); }
    catch (e: unknown) { setErr({ id: lid, text: e instanceof ApiError ? (e.message?.trim() || stageError(e.status)) : 'The stage could not be saved. Try again.' }); }      // the server's own words first (bg vibeloop8)
    finally { setBusy(false); }
  };
  return <Screen>
    <Fx on={moLead && !!q.data?.leads.length} kind="pop" trigger={q.data?.leads.length}><Header title={$t("app.ads.readScreens.leads", "Leads")} sub={q.data ? `Kept for ${q.data.retentionDays} days` : undefined} onBack={onBack} /></Fx>
    <OutreachLeads />
    <Wait q={q} />
    {q.data && !q.data.leads.length ? <Note text="No leads yet." /> : null}
    {q.data?.leads.map(l => <Card key={l.id}>
      <Text style={T.body}>{leadLine(l.fields)}</Text>
      <Text style={T.small}>{dayText(l.at)} · {STAGE_LABEL[stageOf({ stage: stages[l.id] ?? l.stage })]}</Text>
      {owner && l.stage !== undefined ? (ask?.id === l.id ? <View style={{ marginTop: S.xs }}>
        <Text style={T.small}>{$t("app.ads.readScreens.mark_lead", "Mark this lead as {stage}?").replace('{stage}', () => STAGE_LABEL[stageOf({ stage: ask.stage })])}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>
          <Btn small title={$t("app.ads.readScreens.yes_change_it", "Yes, change it")} disabled={busy} onPress={() => save(l.id, ask.stage)} />
          <Btn small kind="ghost" title={$t("app.ads.readScreens.no", "No")} disabled={busy} onPress={() => setAsk(null)} />
        </View>
      </View> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>
        {STAGES.filter(st => st !== stageOf({ stage: stages[l.id] ?? l.stage })).map(st => <Btn key={st} small kind="ghost" title={STAGE_LABEL[st]} onPress={() => setAsk({ id: l.id, stage: st })} />)}
      </View>) : null}
      {err?.id === l.id ? <Text style={T.small} accessibilityLiveRegion="polite">{err.text}</Text> : null}
      <LeadChatBtn lid={l.id} />
    </Card>)}
    <FormGroups />
  </Screen>;
}

function InvoiceView({ iid, onBack }: { iid: string; onBack: () => void }) {
  const q = useLoad<InvoiceFull>(() => loadInvoice(iid), [iid]);
  const i = q.data;
  return <Screen>
    <Header title={i ? i.number : 'Invoice'} sub={i ? `${i.taxInvoice ? 'Tax invoice' : 'Invoice'} · ${i.month}` : undefined} onBack={onBack} />
    <Wait q={q} />
    {i ? <Card>
      {i.seller ? <Text style={T.small}>{i.seller.legalName} · GSTIN {i.seller.gstin}</Text> : null}
      {i.buyer ? <Text style={T.small}>{$t("app.ads.readScreens.to_buyer", "To {name}").replace('{name}', () => i.buyer!.name)}{i.buyer.gstin ? ` · GSTIN ${i.buyer.gstin}` : ''}</Text> : null}
      {i.placeOfSupply ? <Text style={T.small}>{$t("app.ads.readScreens.place_of_supply", "Place of supply {place}").replace('{place}', () => i.placeOfSupply!)}{i.sac ? ` · SAC ${i.sac}` : ''}</Text> : null}
      {(i.lines ?? []).map((ln, k) => <Row key={k} label={`${ln.description} ${rateText(ln.rateBps)}`} value={rupees(ln.taxable)} />)}
      <Row label={$t("app.ads.readScreens.taxable", "Taxable")} value={rupees(i.taxable)} />
      {taxRows(i).map(t => <Row key={t.label} label={t.label} value={rupees(t.amount)} />)}
      <Row label={$t("app.ads.readScreens.total", "Total")} value={rupees(i.gross)} />
    </Card> : null}
  </Screen>;
}

function InvoicesView({ onBack }: { onBack: () => void }) {
  const q = useLoad<Invoice[]>(loadInvoices); const [open, setOpen] = useState<string | null>(null);
  if (open) return <InvoiceView iid={open} onBack={() => setOpen(null)} />;
  return <Screen>
    <Header title={$t("app.ads.readScreens.invoices", "Invoices")} onBack={onBack} />
    <Wait q={q} />
    {q.data && !q.data.length ? <Note text="No invoices yet." /> : null}
    {q.data?.map(i => <Pressable key={i.id} onPress={() => setOpen(i.id)} accessibilityRole="button" accessibilityLabel={`Invoice ${i.number}, ${rupees(i.gross)}`}>
      <Card><Text style={T.h3}>{i.number}</Text><Text style={T.small}>{i.month} · {rupees(i.gross)} (GST {rupees(i.tax)})</Text></Card>
    </Pressable>)}
  </Screen>;
}

export function ReportsView({ onBack }: { onBack: () => void }) {
  const q = useLoad<Campaign[]>(loadCampaigns); const [open, setOpen] = useState<string | null>(null);
  const pick = open ? q.data?.find(c => c.id === open) : null;
  if (pick) return <CampaignDetail campaign={pick} onBack={() => setOpen(null)} />;
  return <Screen>
    <Header title={$t("app.ads.readScreens.reports", "Reports")} sub={$t("app.ads.readScreens.pick_a_campaign_to_see_its_numbers", "Pick a campaign to see its numbers")} onBack={onBack} />
    <Wait q={q} />
    {q.data && !q.data.length ? <LoadState empty="No campaigns yet." {...nextStep({ route: 'BusinessCampaignNew', title: $t('app.next.ad', 'Make an ad') })} /> : null}
    {q.data?.map(c => <Pressable key={c.id} onPress={() => setOpen(c.id)} accessibilityRole="button" accessibilityLabel={`${c.name}, report`}>
      <Card><Text style={T.h3}>{c.name}</Text><Text style={T.small}>{$t("app.ads.readScreens.seen_clicks", "{seen} seen · {clicks} clicks").replace('{seen}', () => countOrDash(c.impressions)).replace('{clicks}', () => countOrDash(c.clicks))} · {rupees(c.spent)}</Text></Card>
    </Pressable>)}
  </Screen>;
}


/** Row 10: the advertiser's own creatives, newest first, 50 at a time. */
export function CreativesView({ onBack }: { onBack: () => void }) {
  const [rows, setRows] = useState<CreativeRow[]>([]); const [next, setNext] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [done, setDone] = useState(false);
  const more = useCallback((before: string | null) => { setErr(null); loadCreatives(before).then(r => { setRows(x => before ? [...x, ...r.items] : r.items); setNext(r.next); setDone(true); })
    .catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')); }, []);
  useEffect(() => { more(null); }, [more]);
  return <Screen>
    <Header title={$t("app.ads.readScreens.creatives", "Creatives")} onBack={onBack} />
    <AdPicture />
    {err ? <Note text={err} retry={() => more(rows.length ? next : null)} /> : !done ? <LoadState loading /> : null}
    {done && !rows.length ? <LoadState empty="No creatives yet." {...nextStep({ route: 'BusinessCampaignNew', title: $t('app.next.ad', 'Make an ad') })} /> : null}
    {rows.map(c => <Card key={c.id}><Text style={T.h3}>{c.headline || c.title || c.format || c.kind || c.id}</Text><Text style={T.small}>{statusText(c.status)} · {dayText(c.at)}</Text></Card>)}
    {next ? <Btn small kind="ghost" title={$t("app.ads.readScreens.show_more", "Show more")} onPress={() => more(next)} /> : null}
  </Screen>;
}

/** Row 17: where the money stands after a payment (the same /business/billing the website's result page reads). */
function BillingView({ onBack }: { onBack: () => void }) {
  const q = useLoad<Billing>(loadBilling); const b = q.data;
  return <Screen>
    <Header title={$t("app.ads.readScreens.billing_summary", "Billing summary")} onBack={onBack} />
    <Wait q={q} />
    {b ? <Card>
      <Row label={$t("app.ads.readScreens.wallet", "Wallet")} value={rupees(b.wallet)} />
      <Row label={$t("app.ads.readScreens.can_spend_now", "Can spend now")} value={rupees(b.spendable)} />
      {b.setAside != null ? <><Row label={$t("app.ads.readScreens.set_aside_for_your_campaigns", "Set aside for your campaigns")} value={rupees(b.setAside)} /><Row label={$t("app.ads.readScreens.free_for_a_new_campaign", "Free for a new campaign")} value={rupees(b.freeForNew ?? 0)} /></> : null}
      {b.spentThisMonth != null ? <Row label={$t("app.ads.readScreens.spent_this_month", "Spent this month")} value={rupees(b.spentThisMonth)} /> : null}
      {b.spendLimitMonth ? <Row label={$t("app.ads.readScreens.month_limit", "Month limit")} value={rupees(b.spendLimitMonth)} /> : null}
      {b.limitLeft != null && b.spendLimitMonth ? <Row label={$t("app.ads.readScreens.left_this_month", "Left this month")} value={rupees(b.limitLeft)} /> : null}
      {b.creditLimit ? <Row label={$t("app.ads.readScreens.credit", "Credit")} value={rupees(b.creditLimit)} /> : null}
      <Text style={T.small}>{b.gstOn ? (b.gstin ? `GST invoices to GSTIN ${b.gstin}` : 'GST is added to invoices') : 'GST is not added'}</Text>
    </Card> : null}
  </Screen>;
}

/** Row 27: the ads shown on LoopVib in the last 90 days, with ranges, not exact figures (the server's own note). */
export function AdLibraryView({ onBack }: { onBack: () => void }) {
  const [find, setFind] = useState(''); const [got, setGot] = useState<{ ads: LibraryAd[]; next: string | null; note?: string } | null>(null); const [err, setErr] = useState<string | null>(null);
  const go = useCallback((before: string | null) => { setErr(null); loadAdLibrary(find.trim(), before).then(r => setGot(x => before && x ? { ...r, ads: [...x.ads, ...r.ads] } : r))
    .catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')); }, [find]);
  useEffect(() => { go(null); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  return <Screen>
    <Header title={$t("app.ads.readScreens.ad_library", "Ad library")} sub={got?.note} onBack={onBack} />
    <TextInput value={find} onChangeText={setFind} onSubmitEditing={() => go(null)} placeholder={$t("app.ads.readScreens.find_a_business", "Find a business")} accessibilityLabel={$t("app.ads.readScreens.find_a_business", "Find a business")} maxLength={80} returnKeyType="search" style={[T.body, { paddingVertical: S.sm }]} />
    {err ? <Note text={err} retry={() => go(null)} /> : !got ? <LoadState loading /> : null}
    {got && !got.ads.length ? <Note text="No ads found." /> : null}
    {got?.ads.map(a => <Card key={a.campaignId}>
      <Text style={T.h3}>{a.sponsor}{a.verified ? ' · verified' : ''}</Text>
      <Text style={T.small}>{a.running ? $t("app.ads.readScreens.running", "Running") : $t("app.ads.readScreens.ended", "Ended")} · {$t("app.ads.readScreens.from_to", "{from} to {to}").replace('{from}', () => dayText(a.startAt)).replace('{to}', () => dayText(a.endAt))}</Text>
      {a.creatives.slice(0, 1).map((c, k) => <Text key={k} style={T.body}>{c.headline || c.title || c.body || ''}</Text>)}
      <Text style={T.small}>{[a.impressionsRange && `${a.impressionsRange} seen`, a.spendRange && `${a.spendRange} spent`].filter(Boolean).join(' · ')}</Text>
    </Card>)}
    {got?.next ? <Btn small kind="ghost" title={$t("app.ads.readScreens.show_more", "Show more")} onPress={() => go(got.next)} /> : null}
  </Screen>;
}

/** Row 33: what the campaign's numbers suggest, per campaign (empty while the admin's AI switch is off). */
export function AiView({ onBack }: { onBack: () => void }) {
  const list = useLoad<Campaign[]>(loadCampaigns); const [open, setOpen] = useState<string | null>(null);
  const tips = useLoad<{ enabled: boolean; items: Suggestion[] } | null>(() => (open ? loadSuggestions(open) : Promise.resolve(null)), [open]);
  if (open) return <Screen>
    <Header title={$t("app.ads.readScreens.raji_insights", "RAJI insights")} sub={list.data?.find(c => c.id === open)?.name} onBack={() => setOpen(null)} />
    <Wait q={tips} />
    {tips.data && (!tips.data.enabled || !tips.data.items.length) ? <Note text="No suggestions for this campaign right now." /> : null}
    {tips.data?.items.map((t, k) => <Card key={k}><Text style={T.h3}>{t.title}</Text><Text style={T.small}>{t.explain}</Text></Card>)}
  </Screen>;
  return <Screen>
    <Header title={$t("app.ads.readScreens.raji_insights", "RAJI insights")} sub={$t("app.ads.readScreens.pick_a_campaign", "Pick a campaign")} onBack={onBack} />
    <Wait q={list} />
    {list.data?.map(c => <Pressable key={c.id} onPress={() => setOpen(c.id)} accessibilityRole="button" accessibilityLabel={`${c.name}, insights`}><Card><Text style={T.h3}>{c.name}</Text></Card></Pressable>)}
  </Screen>;
}

/** Row 32: the Ads Manager guides, text only (never HTML). */
export function LearnView({ onBack }: { onBack: () => void }) {
  const a = useLoad<{ items: Guide[] }>(() => loadGuides('ads-learn')); const b = useLoad<{ items: Guide[] }>(() => loadGuides('ads-guide'));
  const [open, setOpen] = useState<string | null>(null);
  const one = useLoad<Guide | null>(() => (open ? loadGuide(open) : Promise.resolve(null)), [open]);
  if (open) return <Screen>
    <Header title={one.data?.title ?? 'Guide'} sub={one.data?.minutes ? `${one.data.minutes} min read` : undefined} onBack={() => setOpen(null)} />
    <Wait q={one} />
    {one.data ? <Card>{paragraphs(one.data.body).map((p, k) => <Text key={k} style={[T.body, { marginBottom: S.xs }]}>{p.kind === 'li' ? '•  ' : ''}{p.text}</Text>)}</Card> : null}
  </Screen>;
  const items = [...(a.data?.items ?? []), ...(b.data?.items ?? [])];
  return <Screen>
    <Header title={$t("app.ads.readScreens.learn", "Learn")} onBack={onBack} />
    {a.err && b.err ? <Note text={a.err} retry={() => { a.run(); b.run(); }} /> : !a.data && !b.data ? <LoadState loading /> : null}
    {a.data && b.data && !items.length ? <Note text="No guides yet." /> : null}
    {items.map(g => <Pressable key={g.slug} onPress={() => setOpen(g.slug)} accessibilityRole="button" accessibilityLabel={g.title}><Card><Text style={T.h3}>{g.title}</Text>{g.summary ? <Text style={T.small}>{g.summary}</Text> : null}</Card></Pressable>)}
  </Screen>;
}


/** Row 35: the business's notices, newest first; opening one marks it read (for everybody in the business, as the server keeps it). */
export function NoticesView({ onBack }: { onBack: () => void }) {
  const [rows, setRows] = useState<BizNotice[]>([]); const [next, setNext] = useState<NoticeCursor | null>(null); const [err, setErr] = useState<string | null>(null); const [done, setDone] = useState(false);
  const more = useCallback((cur: NoticeCursor | null) => { setErr(null); loadNotices(cur).then(r => { setRows(x => cur ? [...x, ...r.items.filter(n => !x.some(y => y.id === n.id))] : r.items);
    setNext(r.nextBefore != null ? { before: r.nextBefore, beforeId: r.nextBeforeId ?? null } : null); setDone(true); })
    .catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')); }, []);
  useEffect(() => { more(null); }, [more]);
  const open = (n: BizNotice) => { if (n.read) return; setRows(x => x.map(y => (y.id === n.id ? { ...y, read: true } : y)));
    markNoticeRead(n.id).catch(() => setRows(x => x.map(y => (y.id === n.id ? { ...y, read: false } : y)))); };   // a failed mark shows it unread again
  return <Screen>
    <Header title={$t("app.ads.readScreens.notifications", "Notifications")} onBack={onBack} />
    {err ? <Note text={err} retry={() => more(rows.length ? next : null)} /> : !done ? <LoadState loading /> : null}
    {done && !rows.length ? <Note text="No notifications yet." /> : null}
    {rows.map(n => <Pressable key={n.id} onPress={() => open(n)} accessibilityRole="button" accessibilityLabel={`${n.read ? '' : 'Unread. '}${n.title}`}>
      <Card><Text style={[T.h3, { opacity: n.read ? 0.7 : 1 }]}>{n.title}</Text>{n.body ? <Text style={T.small}>{n.body}</Text> : null}<Text style={T.small}>{dayText(n.at)}</Text></Card>
    </Pressable>)}
    {next != null ? <Btn small kind="ghost" title={$t("app.ads.readScreens.show_more", "Show more")} onPress={() => more(next)} /> : null}
  </Screen>;
}

/** The More tab: the read pages this person may open, as the website's menu shows them. */
/** The More list. Inside its own tab (the old variant) it opens pages in place; inside the main app (R180) `open` is given and each
 *  page is its own stack screen, and `only` limits the list to the pages that are mounted there. */
export function MoreScreen({ open, only, openSame }: { open?: (page: string) => void; only?: readonly string[]; /** the pages the website had alone (adsSamePages) */ openSame?: (page: string) => void } = {}) {
  const f = useLoad<Record<string, unknown>>(loadFeatures); const a = useLoad<Advertiser>(loadAccount);
  const [page, setPage] = useState<string | null>(null);
  const back = () => setPage(null);
  const pages = f.data && a.data ? shownPages(f.data, a.data.can).filter(p => !only || only.includes(p.page)) : [];
  const may = (p: string) => page === p && pages.some(x => x.page === p);      // the gate holds for the open page too, not only for the list (tab vibeloop6)
  if (may('leads')) return <LeadsView onBack={back} />;
  if (may('analytics')) return <ReportsView onBack={back} />;
  if (may('invoices')) return <InvoicesView onBack={back} />;
  if (may('library')) return <CreativesView onBack={back} />;
  if (may('billing')) return <BillingView onBack={back} />;
  if (may('ad-library')) return <AdLibraryView onBack={back} />;
  if (may('ai')) return <AiView onBack={back} />;
  if (may('learn')) return <LearnView onBack={back} />;
  if (may('notifications')) return <NoticesView onBack={back} />;
  return <Screen>
    <Header title={open ? 'Ads Manager' : 'More'} back={!!open} />
    {open && noAccount(a.err) ? <CreateAccount open={() => open('business')} /> : f.err || a.err ? <Note text={(f.err || a.err)!} retry={() => { f.run(); a.run(); }} /> : !f.data || !a.data ? <LoadState loading /> : null}
    {f.data && a.data && !pages.length ? <Note text="Nothing more here for your role." /> : null}
    {[...(open && !noAccount(a.err) ? [{ page: 'business', title: 'Your ads and wallet' }] : []), ...pages].map(p => <Pressable key={p.page} onPress={() => (open ? open(p.page) : setPage(p.page))} accessibilityRole="button" accessibilityLabel={p.title} style={{ marginBottom: 10 }}>
      <Card><Text style={T.h3}>{p.title}</Text></Card>
    </Pressable>)}
    {openSame && f.data && a.data ? samePages(f.data, x => mayOpen(a.data!.can, x)).map(p => <Pressable key={p} onPress={() => openSame(p)} accessibilityRole="button" accessibilityLabel={sameTitle(p)} style={{ marginBottom: S.md }}><Card><Text style={T.h3}>{sameTitle(p)}</Text></Card></Pressable>) : null}
  </Screen>;
}
