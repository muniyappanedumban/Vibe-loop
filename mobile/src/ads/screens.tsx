// Ads Manager app screens (read only in this version: nothing here saves, charges or sends).
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Card, Header, Screen, Tag } from '../components/UI';
import { ApiError } from '../lib/api';
import { Advertiser, Campaign, Invoice, loadAccount, loadCampaigns, loadInvoices } from './api';
import { Tone, rupees, statusLabel, summarize, toneOf } from './model';
import { CampaignDetail } from './readScreens';

const TONE_COLOR: Record<Tone, string> = { ok: C.violet, warn: C.pink, bad: C.pink, muted: C.inkSoft };
const TONE_BG: Record<Tone, string> = { ok: C.violetSoft, warn: C.pinkSoft, bad: C.pinkSoft, muted: '#ECE9F5' };

function StatusTag({ status }: { status: string }) {
  const t = toneOf(status);
  return <Tag label={statusLabel(status).toUpperCase()} color={TONE_COLOR[t]} bg={TONE_BG[t]} />;
}

function useLoad<T>(fn: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(true);
  const run = useCallback(() => { setBusy(true); setErr(null); fn().then(setData).catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')).finally(() => setBusy(false)); }, [fn]);
  useEffect(() => { run(); }, [run]);
  return { data, err, busy, run };
}

function Notice({ text }: { text: string }) {
  return <Card><Text style={T.body}>{text}</Text></Card>;
}

export function DashboardScreen() {
  const account = useLoad<Advertiser>(loadAccount);
  const campaigns = useLoad<Campaign[]>(loadCampaigns);
  const s = campaigns.data ? summarize(campaigns.data) : null;
  return (
    <Screen>
      <Header title="Ads Manager" sub={account.data?.businessName} back={false} />
      {account.err ? <Notice text={account.err} /> : null}
      {account.data ? <Card><Text style={T.tiny}>WALLET</Text><Text style={T.h2}>{rupees(account.data.wallet)}</Text></Card> : null}
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {s ? <View style={{ gap: S.sm }}>
        <Card><Text style={T.tiny}>RUNNING</Text><Text style={T.h2}>{s.active}</Text><Text style={T.small}>of {s.total} campaigns</Text></Card>
        <Card><Text style={T.tiny}>NEEDS A LOOK</Text><Text style={T.h2}>{s.needsAttention}</Text><Text style={T.small}>waiting for review or changes</Text></Card>
        <Card><Text style={T.tiny}>SPENT</Text><Text style={T.h2}>{rupees(s.spent)}</Text><Text style={T.small}>{rupees(s.remaining)} left in budgets</Text></Card>
      </View> : null}
    </Screen>
  );
}

export function CampaignsScreen() {
  const campaigns = useLoad<Campaign[]>(loadCampaigns);
  const [open, setOpen] = useState<string | null>(null);   // R176 row 3 (bg vibeloop4): a campaign opens its detail, read only
  const pick = open ? campaigns.data?.find(c => c.id === open) : null;
  if (pick) return <CampaignDetail campaign={pick} onBack={() => setOpen(null)} />;
  return (
    <Screen>
      <Header title="Campaigns" back={false} />
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {campaigns.data && campaigns.data.length === 0 ? <Notice text="No campaigns yet. Start one in the web Ads Manager." /> : null}
      {campaigns.data?.map(c => (
        <Pressable key={c.id} onPress={() => setOpen(c.id)} accessibilityRole="button" accessibilityLabel={`${c.name}, open`}><Card>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
            <Text style={[T.h3, { flex: 1 }]} numberOfLines={1}>{c.name}</Text>
            <StatusTag status={c.status} />
          </View>
          <Text style={T.small}>Budget {rupees(c.budget)} · Spent {rupees(c.spent)}</Text>
          {c.reviewNote ? <Text style={T.small}>{c.reviewNote}</Text> : null}
        </Card></Pressable>
      ))}
    </Screen>
  );
}

export function BillingScreen() {
  const account = useLoad<Advertiser>(loadAccount);
  const invoices = useLoad<Invoice[]>(loadInvoices);
  return (
    <Screen>
      <Header title="Billing" back={false} />
      {account.data ? <Card><Text style={T.tiny}>WALLET</Text><Text style={T.h2}>{rupees(account.data.wallet)}</Text><Text style={T.small}>Prepaid. It pays for ads only.</Text></Card> : null}
      {account.err ? <Notice text={account.err} /> : null}
      {invoices.err ? <Notice text={invoices.err} /> : null}
      {invoices.data && invoices.data.length === 0 ? <Notice text="No invoices yet." /> : null}
      {invoices.data?.map(i => (
        <Card key={i.id}>
          <Text style={T.h3}>{i.number}</Text>
          <Text style={T.small}>{i.month} · {rupees(i.gross)} (GST {rupees(i.tax)})</Text>
        </Card>
      ))}
    </Screen>
  );
}
