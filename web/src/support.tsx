// R67 part 2: support tickets inside the Ads Manager (the same desk the app uses; nothing new on the server).
import { Grievance } from './grievance';
import { Icon } from './icons';
import { useState } from 'react';
import { api, ApiError, when } from './api';
import { CopyButton, Empty, ErrorBox, Field, FormError, Loading, useAction, useLoad } from './ui';
import { go } from './router';
import { useKept } from './kept';
import { CATS, canReopen, canReply, statusLabel, ticketProblem, timeline, type Ticket } from './supportModel';

const off = (e: unknown) => e instanceof ApiError && e.status === 403;
export function Tickets() {
  const q = useLoad(() => api<Ticket[]>('/speakup/mine'), []);
  const [f, setF] = useState({ category: 'ads_billing', subject: '', details: '' }); const a = useAction();
  const [kept, sent] = useKept('ticket', f, setF);
  if (q.error && off(q.error)) return <p className="muted">Support tickets are turned off right now. Email us instead.</p>;
  const mine = (q.data ?? []).filter(t => ['ads_billing', 'payment', 'technical', 'account', 'feedback'].includes(t.category));
  return (
    <>
      <Grievance full />
      <form data-mscreen="Tickets" className="card" onSubmit={e => { e.preventDefault(); a.run(async () => { const p = ticketProblem(f.subject, f.details); if (p) throw new Error(p);
        const t = await api<Ticket>('/support/tickets', { method: 'POST', body: { module: 'glow', category: f.category, subject: f.subject.trim(), details: f.details.trim() } }); sent(); go(`/support/${t.id}`); }); }}>
        <h2>Contact support</h2>{kept}
        <Field label="About"><select value={f.category} onChange={e => setF({ ...f, category: e.target.value })}>{CATS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
        <Field label="Subject"><input value={f.subject} onChange={e => setF({ ...f, subject: e.target.value })} maxLength={120} /></Field>
        <Field label="What happened" hint="Add the campaign name, invoice number or order reference if it's about one."><textarea rows={5} value={f.details} onChange={e => setF({ ...f, details: e.target.value })} maxLength={2000} /></Field>
        <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy}>{a.busy ? 'Sending…' : 'Send to support'}</button>
      </form>
      <h2>Your tickets</h2>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : q.loading ? <Loading rows={3} label="Loading your tickets" />
        : mine.length ? <ul className="list">{mine.map(t => <li key={t.id}><a href={`#/support/${t.id}`}><b>{t.ticket}</b> {t.subject ?? t.category}</a> <span className="muted">· {statusLabel(t.status)} · {when(t.updatedAt)}</span></li>)}</ul>
        : <Empty title="No tickets yet">When you contact support, the conversation shows here.</Empty>}
    </>
  );
}

export function TicketView({ id }: { id: string }) {
  const q = useLoad(() => api<Ticket>(`/support/tickets/${encodeURIComponent(id)}`), [id]);
  const [text, setText] = useState(''); const a = useAction();
  const [kept, sent] = useKept(`reply.${id}`, { text }, d => setText(d.text));
  const save = (t: () => Promise<Ticket>) => a.run(async () => { q.setData(await t()); sent(); setText(''); });      // one literal path per action (backend test_app_api_map reads them)
  const tid = encodeURIComponent(id);
  const post = (path: 'reply' | 'reopen', body?: unknown) => save(() => path === 'reply'
    ? api<Ticket>(`/support/tickets/${tid}/reply`, { method: 'POST', body })
    : api<Ticket>(`/support/tickets/${tid}/reopen`, { method: 'POST' }));
  return (
    <section data-mscreen="TicketView" className="page narrow">
      <p><a href="#/support" className="back-link"><Icon name="back" size={14} /> Helpdesk</a></p>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : !q.data ? <Loading rows={4} label="Loading ticket" /> : <>
        <h1>{q.data.ticket} · {q.data.subject}</h1><CopyButton text={q.data.ticket} label="Copy ticket number" /><p className="muted">{statusLabel(q.data.status)}</p>{q.data.campaign ? <p>About your ad <a href={`#/campaigns/${q.data.campaign.id}`}>{q.data.campaign.name}</a></p> : null}
        <ol className="list">{timeline(q.data).map((m, i) => <li key={i}><b>{m.who}</b> <span className="muted small">{when(m.at)}</span><br />{m.text}</li>)}</ol>
        {canReply(q.data) && <form className="card" onSubmit={e => { e.preventDefault(); if (text.trim()) post('reply', { text: text.trim() }); }}>
          {kept}<Field label="Reply"><textarea rows={3} value={text} onChange={e => setText(e.target.value)} maxLength={2000} /></Field>
          <button className="btn btn--primary" disabled={a.busy || !text.trim()}>Send reply</button></form>}
        {canReopen(q.data) && <button className="btn" disabled={a.busy} onClick={() => post('reopen')}>Reopen</button>}
        <FormError err={a.err} />
      </>}
    </section>
  );
}
