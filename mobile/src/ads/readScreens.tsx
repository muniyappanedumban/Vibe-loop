// Ads Manager app (R176), the read screens (bg vibeloop4; the act screens are tab vibeloop4's). View only: nothing here saves,
// charges or sends. A page shows only while its switch and the person's role allow it (gates.ts, the website's rules).
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Header, Screen } from '../components/UI';
import { ApiError } from '../lib/api';
import { Advertiser, Campaign, Invoice, loadAccount, loadCampaigns, loadInvoices } from './api';
import { rupees, statusLabel } from './model';
import { shownPages } from './gates';
import { CampaignFull, GoalResults, InvoiceFull, Lead, Report, loadFeatures, loadInvoice, loadLeads, loadReport, loadResults } from './readApi';
import { countOrDash, ctrText, dayText, dayTotals, leadLine, rateText, taxRows } from './readModel';

function useLoad<X>(fn: () => Promise<X>, deps: unknown[] = []) {
  const [data, setData] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(() => { setErr(null); fn().then(setData).catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')); }, deps);
  useEffect(() => { run(); }, [run]);
  return { data, err, run };
}

const Note = ({ text }: { text: string }) => <Card><Text style={T.body}>{text}</Text></Card>;
const Row = ({ label, value }: { label: string; value: string }) => (
  <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: S.xs }}><Text style={T.small}>{label}</Text><Text style={T.body}>{value}</Text></View>
);

/** Campaign detail (row 3): what was set, what the goal achieved, and the numbers by day. */
export function CampaignDetail({ campaign, onBack }: { campaign: Campaign; onBack: () => void }) {
  // There is no GET for one campaign (only PUT and DELETE on /business/campaigns/{cid}): what was set comes from the list row,
  // and from the report when the role may read reports (it carries the whole campaign).
  const cid = campaign.id;
  const r = useLoad<GoalResults>(() => loadResults(cid), [cid]);
  const rep = useLoad<Report>(() => loadReport(cid), [cid]);
  const tot = rep.data ? dayTotals(rep.data.byDay ?? []) : null;
  const c = { data: (rep.data ?? campaign) as CampaignFull, err: null as string | null };
  return <Screen>
    <Header title={c.data?.name ?? 'Campaign'} sub={c.data ? statusLabel(c.data.status) : undefined} back={false} />
    <Btn small kind="ghost" title="Back" onPress={onBack} />
    {c.err ? <Note text={c.err} /> : null}
    {c.data ? <Card>
      <Row label="Goal" value={statusLabel(c.data.objective)} />
      <Row label="Budget" value={rupees(c.data.budget)} />
      {c.data.dailyCap ? <Row label="A day at most" value={rupees(c.data.dailyCap)} /> : null}
      <Row label="Spent" value={rupees(c.data.spent)} />
      <Row label="Runs" value={`${dayText(c.data.startAt)} to ${dayText(c.data.endAt)}`} />
      {c.data.reviewNote ? <Text style={[T.small, { marginTop: S.xs }]}>{c.data.reviewNote}</Text> : null}
    </Card> : null}
    {r.data ? <Card>
      <Text style={T.tiny}>{r.data.label.toUpperCase()}</Text>
      <Text style={T.h2}>{r.data.measured ? countOrDash(r.data.count) : '—'}</Text>
      {r.data.costPer != null ? <Text style={T.small}>{rupees(r.data.costPer)} each</Text> : null}
      {r.data.note ? <Text style={T.small}>{r.data.note}</Text> : null}
    </Card> : null}
    {rep.data && tot ? <Card>
      <Row label="Impressions" value={countOrDash(rep.data.impressions)} />
      <Row label="Clicks" value={countOrDash(rep.data.clicks)} />
      <Row label="Click rate" value={ctrText(rep.data.impressions, rep.data.clicks)} />
      <Row label="Reach" value={countOrDash(rep.data.reach)} />
      {rep.data.refunded ? <Row label="Refunded" value={rupees(rep.data.refunded)} /> : null}
      {rep.data.metricsNote ? <Text style={T.small}>{rep.data.metricsNote}</Text> : null}
      {(rep.data.byDay ?? []).slice(-14).reverse().map(d => <Row key={d.day} label={d.day} value={`${d.impressions.toLocaleString('en-IN')} seen · ${d.clicks} clicks · ${rupees(d.spend)}`} />)}
    </Card> : null}
  </Screen>;
}

function LeadsView({ onBack }: { onBack: () => void }) {
  const q = useLoad<{ leads: Lead[]; retentionDays: number }>(loadLeads);
  return <Screen>
    <Header title="Leads" sub={q.data ? `Kept for ${q.data.retentionDays} days` : undefined} back={false} />
    <Btn small kind="ghost" title="Back" onPress={onBack} />
    {q.err ? <Note text={q.err} /> : null}
    {q.data && !q.data.leads.length ? <Note text="No leads yet." /> : null}
    {q.data?.leads.map(l => <Card key={l.id}>
      <Text style={T.body}>{leadLine(l.fields)}</Text>
      <Text style={T.small}>{dayText(l.at)} · {statusLabel(l.stage ?? 'new')}</Text>
    </Card>)}
  </Screen>;
}

function InvoiceView({ iid, onBack }: { iid: string; onBack: () => void }) {
  const q = useLoad<InvoiceFull>(() => loadInvoice(iid), [iid]);
  const i = q.data;
  return <Screen>
    <Header title={i ? i.number : 'Invoice'} sub={i ? `${i.taxInvoice ? 'Tax invoice' : 'Invoice'} · ${i.month}` : undefined} back={false} />
    <Btn small kind="ghost" title="Back" onPress={onBack} />
    {q.err ? <Note text={q.err} /> : null}
    {i ? <Card>
      {i.seller ? <Text style={T.small}>{i.seller.legalName} · GSTIN {i.seller.gstin}</Text> : null}
      {i.buyer ? <Text style={T.small}>To {i.buyer.name}{i.buyer.gstin ? ` · GSTIN ${i.buyer.gstin}` : ''}</Text> : null}
      {i.placeOfSupply ? <Text style={T.small}>Place of supply {i.placeOfSupply}{i.sac ? ` · SAC ${i.sac}` : ''}</Text> : null}
      {(i.lines ?? []).map((ln, k) => <Row key={k} label={`${ln.description} ${rateText(ln.rateBps)}`} value={rupees(ln.taxable)} />)}
      <Row label="Taxable" value={rupees(i.taxable)} />
      {taxRows(i).map(t => <Row key={t.label} label={t.label} value={rupees(t.amount)} />)}
      <Row label="Total" value={rupees(i.gross)} />
    </Card> : null}
  </Screen>;
}

function InvoicesView({ onBack }: { onBack: () => void }) {
  const q = useLoad<Invoice[]>(loadInvoices); const [open, setOpen] = useState<string | null>(null);
  if (open) return <InvoiceView iid={open} onBack={() => setOpen(null)} />;
  return <Screen>
    <Header title="Invoices" back={false} />
    <Btn small kind="ghost" title="Back" onPress={onBack} />
    {q.err ? <Note text={q.err} /> : null}
    {q.data && !q.data.length ? <Note text="No invoices yet." /> : null}
    {q.data?.map(i => <Pressable key={i.id} onPress={() => setOpen(i.id)} accessibilityRole="button" accessibilityLabel={`Invoice ${i.number}, ${rupees(i.gross)}`}>
      <Card><Text style={T.h3}>{i.number}</Text><Text style={T.small}>{i.month} · {rupees(i.gross)} (GST {rupees(i.tax)})</Text></Card>
    </Pressable>)}
  </Screen>;
}

function ReportsView({ onBack }: { onBack: () => void }) {
  const q = useLoad<Campaign[]>(loadCampaigns); const [open, setOpen] = useState<string | null>(null);
  const pick = open ? q.data?.find(c => c.id === open) : null;
  if (pick) return <CampaignDetail campaign={pick} onBack={() => setOpen(null)} />;
  return <Screen>
    <Header title="Reports" sub="Pick a campaign to see its numbers" back={false} />
    <Btn small kind="ghost" title="Back" onPress={onBack} />
    {q.err ? <Note text={q.err} /> : null}
    {q.data && !q.data.length ? <Note text="No campaigns yet." /> : null}
    {q.data?.map(c => <Pressable key={c.id} onPress={() => setOpen(c.id)} accessibilityRole="button" accessibilityLabel={`${c.name}, report`}>
      <Card><Text style={T.h3}>{c.name}</Text><Text style={T.small}>{countOrDash(c.impressions)} seen · {countOrDash(c.clicks)} clicks · {rupees(c.spent)}</Text></Card>
    </Pressable>)}
  </Screen>;
}

/** The More tab: the read pages this person may open, as the website's menu shows them. */
export function MoreScreen() {
  const f = useLoad<Record<string, unknown>>(loadFeatures); const a = useLoad<Advertiser>(loadAccount);
  const [page, setPage] = useState<string | null>(null);
  const back = () => setPage(null);
  const pages = f.data && a.data ? shownPages(f.data, a.data.can) : [];
  const may = (p: string) => page === p && pages.some(x => x.page === p);      // the gate holds for the open page too, not only for the list (tab vibeloop6)
  if (may('leads')) return <LeadsView onBack={back} />;
  if (may('analytics')) return <ReportsView onBack={back} />;
  if (may('invoices')) return <InvoicesView onBack={back} />;
  return <Screen>
    <Header title="More" back={false} />
    {f.err || a.err ? <Note text={(f.err || a.err)!} /> : null}
    {f.data && a.data && !pages.length ? <Note text="Nothing more here for your role." /> : null}
    {pages.map(p => <Pressable key={p.page} onPress={() => setPage(p.page)} accessibilityRole="button" accessibilityLabel={p.title}>
      <Card><Text style={T.h3}>{p.title}</Text></Card>
    </Pressable>)}
  </Screen>;
}
