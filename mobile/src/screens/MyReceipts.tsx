// R67: the person's own receipts (vibeloop5 73533dbe + e64467c9). Never called a "tax invoice" until the GST serial exists:
// the server's own words ("Receipt" / "Receipt with tax details") are shown. Credit notes show their RFND- reference.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, ActivityIndicator, Share } from 'react-native';
import { BillingDetails } from '../components/BillingDetails';
import { Screen, Header, Card, Row, Btn, Chip, useToast, LoadState } from '../components/UI';
import { useSwitch } from '../lib/config';
import { MoneyHead, moneyPage } from '../components/MoneyTabs';
import { TransactionsBody } from './Transactions';
import { downloadPdf } from '../lib/downloadPdf';   // R193: the server makes the PDF from the saved record
import { C, T, S } from '../theme/tokens';
import { call, online } from '../lib/api';
import { date } from '../lib/locale';

export type Receipt = { id: string; orderId: string; label: string; amount: number; currency: string; paidAt: number; status: string; taxDetails: boolean; document: string; testMode?: boolean;
  tax?: { supplier: { legalName: string; gstin: string; address?: string }; placeOfSupply: string; taxable: number; cgst: number; sgst: number; igst: number; total: number } | null;
  creditNotes?: { ref: string; refundId?: string; amount: number; taxable?: number; tax?: number }[] };
export const money = (paise: number, cur = 'INR') => `${cur === 'INR' ? '₹' : cur + ' '}${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
/** Never "Tax invoice": the server decides the document name (vibeloop2 legal read). */
export const isTaxInvoice = (r: Partial<Receipt> & { taxInvoice?: boolean }) => r.taxInvoice === true && !!(r.tax as any)?.number;   // only once the GST series is on (vibeloop5 c8ef4d47)
export const docName = (r: Pick<Receipt, 'document'> & { taxInvoice?: boolean; tax?: any }) => (isTaxInvoice(r) ? r.document : /invoice/i.test(r.document ?? '') ? 'Receipt' : r.document || 'Receipt');

export const MyReceipts = moneyPage('receipts', ReceiptsBody);
export const Transactions = MyReceipts;      // the same page under the name the messages and the menu use
function ReceiptsBody(p: any) { return useSwitch('transactions') ? <TransactionsBody {...p} /> : <ReceiptList {...p} />; }      // REST_23 Z3: one page, the older list while the switch is off
function ReceiptList({ navigation }: any) {
  const [rows, setRows] = useState<Receipt[] | null>(null); const [next, setNext] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [f, setF] = useState<'all' | 'paid' | 'refunded'>('all');
  const load = (before?: string) => { if (!online()) { setErr('Sign in and connect to see your receipts.'); return; } setBusy(true);
    call<{ items: Receipt[]; next: string | null }>('GET', `/me/invoices${before ? `?before=${encodeURIComponent(before)}` : ''}`).then(r => { setRows(x => [...(before ? x ?? [] : []), ...(r.items ?? [])]); setNext(r.next ?? null); setErr(null); }).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  return <Screen><MoneyHead sub={$t("app.screens.MyReceipts.every_payment_that_went_through_newest_f", "Every payment that went through, newest first")} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : rows === null ? <ListLoading style={{ marginTop: S.lg }} />
      : !rows.length ? <LoadState empty={$t("app.screens.MyReceipts.no_receipts_yet_they_appear_here_once_a_", "No receipts yet. They appear here once a payment goes through.")} />
      : <><View style={{ flexDirection: 'row', gap: 6, marginBottom: S.sm }}>{(['all', 'paid', 'refunded'] as const).map(k => <Chip key={k} label={k === 'all' ? 'All' : k === 'paid' ? 'Paid' : 'Refunded'} active={f === k} onPress={() => setF(k)} />)}</View>
      <Card>{rows.filter(r => f === 'all' || (f === 'refunded') === (r.status === 'refunded')).map(r => <Row key={r.id} icon="book" title={`${r.label} · ${money(r.amount, r.currency)}`} sub={`${(r as any).taxInvoice === true ? r.document : docName(r)} · ${date(r.paidAt)}${r.status === 'refunded' ? ' · refunded' : ''}${r.testMode ? ' · test' : ''}`} onPress={() => navigation.navigate('MyReceipt', { oid: r.orderId })} />)}</Card></>}
    {next ? <Btn kind="ghost" title={busy ? $t('app.MyReceipts.loading', 'Loading…') : $t('app.MyReceipts.older_receipts', 'Older receipts')} disabled={busy} onPress={() => load(next)} style={{ marginTop: S.sm }} /> : null}
    <BillingDetails />
  </Screen>;
}

export function MyReceipt({ route }: any) {
  const pdfOn = useSwitch('invoicePdf'); const { toast, show } = useToast(); const [dl, setDl] = useState(false);
  const oid = String(route?.params?.oid ?? ''); const [r, setR] = useState<Receipt | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { call<Receipt>('GET', `/me/invoices/${encodeURIComponent(oid)}`).then(setR).catch(e => setErr(e.message)); }, [oid]);
  const badgeOn = useSwitch('trustBadge'); const [badge, setBadge] = useState<string | null>(null);      // vl5 next phase: how this payment was checked
  useEffect(() => { if (badgeOn && r?.orderId) call<{ text?: string }>('GET', `/me/orders/${encodeURIComponent(r.orderId)}/badge`).then(b => setBadge(b.text ?? null)).catch(() => {}); }, [badgeOn, r?.orderId]);
  const line = (k: string, v: string) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(4) }}><Text style={T.small}>{k}</Text><Text style={{ fontWeight: '700', color: C.ink }}>{v}</Text></View>;
  return <Screen><Header title={r ? docName(r) : 'Receipt'} sub={r?.id ?? ''} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : !r ? <ListLoading /> : <>
      <Card style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}><Text style={T.h3}>LoopVib</Text><Chip label={r.status === 'refunded' ? $t('app.screens.MyReceipts.refunded', 'Money back') : $t('app.screens.MyReceipts.paid', 'Paid')} active /></View>{line('For', r.label)}{line('Paid', money(r.amount, r.currency))}{line('Date', date(r.paidAt))}{line('Status', r.status)}{r.testMode ? line('Mode', 'Test (not a real payment)') : null}</Card>
      {badge ? <Chip label={badge} icon="check" /> : null}
      {r.tax ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t("app.screens.MyReceipts.tax_details", "Tax details")}</Text>
        {line('Seller', r.tax.supplier.legalName)}{line('GSTIN', r.tax.supplier.gstin)}{line('Place of supply', r.tax.placeOfSupply)}{line('Taxable value', money(r.tax.taxable))}
        {r.tax.igst ? line('IGST', money(r.tax.igst)) : <>{line('CGST', money(r.tax.cgst))}{line('SGST', money(r.tax.sgst))}</>}{line('Total', money(r.tax.total))}
        {isTaxInvoice(r as any) ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.MyReceipts.tax_invoice_number", "Tax invoice number")} {(r.tax as any).number}</Text> : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.MyReceipts.this_is_a_receipt_with_tax_details_not_a", "This is a receipt with tax details, not a tax invoice.")}</Text>}</Card> : null}
      {(r.creditNotes ?? []).length ? <Card><Text style={T.h3}>{$t("app.screens.MyReceipts.refunds", "Refunds")}</Text>{r.creditNotes!.map(n => <React.Fragment key={n.ref}>{line(n.ref, `− ${money(n.amount, r.currency)}`)}{pdfOn && n.refundId ? <Btn small kind="ghost" disabled={dl} title={$t("app.screens.MyReceipts.refund_pdf", "Refund PDF")} style={{ alignSelf: 'flex-start' }} onPress={async () => { setDl(true); try { show(await downloadPdf(`/me/refunds/${encodeURIComponent(n.refundId!)}/pdf`, n.refundId!)); } catch (e: any) { show(e.message, 'err'); } finally { setDl(false); } }} /> : null}</React.Fragment>)}</Card> : null}
       <Btn small kind="ghost" title={$t("app.screens.MyReceipts.share", "Share receipt")} style={{ marginTop: S.sm, alignSelf: 'flex-start' }}
        onPress={() => Share.share({ message: [docName(r), r.id, `${r.label} · ${money(r.amount, r.currency)}`, date(r.paidAt), r.tax ? `GSTIN ${r.tax.supplier.gstin}` : ''].filter(Boolean).join('\n') }).catch(() => {})} />
      {pdfOn ? <Btn small kind="ink" disabled={dl} title={$t("app.screens.MyReceipts.pdf", "Download PDF")} style={{ marginTop: S.sm, alignSelf: 'flex-start' }}
        onPress={async () => { setDl(true); try { show(await downloadPdf(`/me/invoices/${encodeURIComponent(oid)}/pdf`, r.id)); } catch (e: any) { show(e.message, 'err'); } finally { setDl(false); } }} /> : null}
    </>}{toast}
  </Screen>;
}
