import { useCompany } from '../lib/businessName';
import { useBusinessName } from '../lib/businessName';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { Crumbs, Notice } from '../components/ui';
import { isContactConnected } from '../config';
import { ApiError, sendContact } from '../lib/api';
import { track } from '../lib/analytics';
import { TOPICS, isTopic, validateContact, type ContactInput, type Errors } from '../lib/validation';

type State = { kind: 'idle' } | { kind: 'sending' } | { kind: 'sent' } | { kind: 'mailto'; href: string } | { kind: 'error'; message: string };
const COOLDOWN_MS = 30_000;

export function FieldError({ id, msg }: { id: string; msg?: string }) {
  return msg ? <p id={id} className="field-error"><Icon name="alert" size={16} />{msg}</p> : null;
}

export default function Contact() {
  const { supportEmail } = useCompany();
  const COMPANY_LEGAL = useBusinessName();
  const [params] = useSearchParams();
  const initialTopic = params.get('topic') ?? '';
  const [v, setV] = useState<ContactInput>({ name: '', email: '', topic: '', message: '' });
  // Apply ?topic= after mount so the prerendered HTML and first client render match.
  useEffect(() => { if (isTopic(initialTopic)) setV(s => (s.topic ? s : { ...s, topic: initialTopic })); }, [initialTopic]);
  const [company, setCompany] = useState(''); // honeypot
  const [errors, setErrors] = useState<Errors<keyof ContactInput>>({});
  const [state, setState] = useState<State>({ kind: 'idle' });
  const lastSent = useRef(0);
  const formRef = useRef<HTMLFormElement>(null);
  const connected = isContactConnected();

  const check = (k: keyof ContactInput) => () => { if (v[k].trim()) setErrors(x => ({ ...x, [k]: validateContact(v)[k] })); };      // on leaving a field that has words in it
  const set = (k: keyof ContactInput) => (e: { target: { value: string } }) => { setV(s => ({ ...s, [k]: e.target.value })); if (errors[k]) setErrors(x => ({ ...x, [k]: undefined })); };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs = validateContact(v);
    setErrors(errs);
    const first = Object.keys(errs)[0];
    if (first) { formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus(); track({ name: 'form_result', form: 'contact', outcome: 'invalid' }); return; }
    if (company) { setState({ kind: 'error', message: 'Your message could not be sent.' }); return; }
    if (Date.now() - lastSent.current < COOLDOWN_MS) { setState({ kind: 'error', message: 'Please wait a few seconds before sending another message.' }); return; }
    if (!connected) {
      // No form backend: hand the message to the visitor's email app, addressed to LoopVib support. Nothing is sent by us.
      const topic = TOPICS.find(t => t.value === v.topic)?.label ?? 'LoopVib';
      const href = `mailto:${supportEmail}?subject=${encodeURIComponent(`LoopVib: ${topic}`)}&body=${encodeURIComponent(`${v.message.trim()}\n\n— ${v.name.trim()} (${v.email.trim()})`)}`;
      setState({ kind: 'mailto', href });
      track({ name: 'form_result', form: 'contact', outcome: 'not_configured' });
      window.location.href = href;
      return;
    }
    setState({ kind: 'sending' });
    try {
      await sendContact({ ...v, name: v.name.trim(), email: v.email.trim(), message: v.message.trim(), company: '', page: '/contact' });
      lastSent.current = Date.now();
      setState({ kind: 'sent' });
      track({ name: 'form_result', form: 'contact', outcome: 'success' });
    } catch (err) {
      const ae = err as ApiError;
      setState({ kind: 'error', message: ae.message || 'Your message could not be sent.' });
      track({ name: 'form_result', form: 'contact', outcome: ae.kind === 'not-configured' ? 'not_configured' : 'error' });
    }
  }

  return (
    <>
      <Crumbs trail={[{ label: 'Contact' }]} />
      <section className="container auth-wrap">
        <div className="stack">
          <span className="eyebrow"><Icon name="mail" size={16} /> Contact</span>
          <h1 style={{ fontSize: 'clamp(2rem,1.4rem + 2.8vw,3.25rem)', letterSpacing: '-0.04em', lineHeight: 1.08 }}>Talk to the LoopVib team.</h1>
          <p className="lead">Questions, feedback, partnership ideas or a safety concern — send us a message.</p>
          <dl className="kv">
            <div><dt>Email</dt><dd><a href={`mailto:${supportEmail}`}>{supportEmail}</a></dd></div>
            <div><dt>Business name</dt><dd>{COMPANY_LEGAL}</dd></div>
          </dl>
          <Notice tone="error" title="In danger right now?">Call <a href="tel:112">112</a>. For cyber crime, call <a href="tel:1930">1930</a>.</Notice>
        </div>
        <div className="form-card">
          {state.kind === 'mailto' ? (
            <div className="stack" role="status" aria-live="polite">
              <Notice tone="info" title="Finish sending in your email app.">Your email app should have opened with your message to {supportEmail}. Press send there to deliver it. If it didn't open, <a href={state.href}>open it here</a> or email us directly.</Notice>
              <button type="button" className="btn" onClick={() => setState({ kind: 'idle' })}>Back to the form</button>
            </div>
          ) : state.kind === 'sent' ? (
            <div className="stack" role="status" aria-live="polite">
              <Notice tone="success" title="Message sent.">Thanks — our team received your message and will reply to {v.email}.</Notice>
              <button type="button" className="btn" onClick={() => { setV({ name: '', email: '', topic: '', message: '' }); setState({ kind: 'idle' }); }}>Send another message</button>
            </div>
          ) : (
            <form ref={formRef} className="form" noValidate onSubmit={submit} aria-describedby="contact-privacy">
              <p className="hint">Please fill in every field.</p>
              <div className="field">
                <label htmlFor="c-name">Your name</label>
                <input id="c-name" name="name" className="input" autoComplete="name" maxLength={80} value={v.name} onChange={set('name')} onBlur={check('name')} aria-required aria-invalid={!!errors.name} aria-describedby={errors.name ? 'c-name-err' : undefined} />
                <FieldError id="c-name-err" msg={errors.name} />
              </div>
              <div className="field">
                <label htmlFor="c-email">Email</label>
                <input id="c-email" name="email" type="email" inputMode="email" className="input" autoComplete="email" maxLength={200} value={v.email} onChange={set('email')} onBlur={check('email')} aria-required aria-invalid={!!errors.email} aria-describedby={`c-email-hint${errors.email ? ' c-email-err' : ''}`} />
                <p id="c-email-hint" className="hint">We'll only use this to reply to you.</p>
                <FieldError id="c-email-err" msg={errors.email} />
              </div>
              <div className="field">
                <label htmlFor="c-topic">What's it about?</label>
                <select id="c-topic" name="topic" className="select" value={v.topic} onChange={set('topic')} onBlur={check('topic')} aria-required aria-invalid={!!errors.topic} aria-describedby={errors.topic ? 'c-topic-err' : undefined}>
                  <option value="">Choose a topic</option>
                  {TOPICS.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
                </select>
                <FieldError id="c-topic-err" msg={errors.topic} />
              </div>
              <div className="field">
                <label htmlFor="c-msg">Message</label>
                <textarea id="c-msg" name="message" className="textarea" maxLength={2000} value={v.message} onChange={set('message')} onBlur={check('message')} aria-required aria-invalid={!!errors.message} aria-describedby={`c-msg-hint${errors.message ? ' c-msg-err' : ''}`} />
                <p id="c-msg-hint" className="hint">Please don't include passwords, card numbers or other sensitive details. {v.message.length}/2000</p>
                <FieldError id="c-msg-err" msg={errors.message} />
              </div>
              <div className="hp" aria-hidden="true">
                <label htmlFor="c-company">Company (leave empty)</label>
                <input id="c-company" name="company" tabIndex={-1} autoComplete="off" value={company} onChange={e => setCompany(e.target.value)} />
              </div>
              <div aria-live="assertive">{state.kind === 'error' && <Notice tone="error" title="Not sent.">{state.message}</Notice>}</div>
              <button type="submit" className="btn btn--primary btn--block" disabled={state.kind === 'sending'} aria-busy={state.kind === 'sending'}>
                {state.kind === 'sending' ? <><span className="spinner" aria-hidden="true" /> Sending…</> : connected ? 'Send message' : 'Write email'}
              </button>
              <p id="contact-privacy" className="caption">We use your details only to answer your message. See <Link to="/privacy">Privacy</Link>.</p>
            </form>
          )}
        </div>
      </section>
    </>
  );
}
