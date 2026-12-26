import { promoSignup } from '../components/WebPromo';
import { pathHidden, sectionOff, useSiteLook, useSiteOpen } from '../lib/siteLook';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Icon } from '../components/Icon';
import { Notice, SiteLink } from '../components/ui';
import { webAppLink, isAuthConnected } from '../config';
import { ApiError, auth, isMfa } from '../lib/api';
import { track } from '../lib/analytics';
import { normaliseHandle, validateLogin, validateSignup, type Errors, type LoginInput, type SignupInput } from '../lib/validation';
import { FieldError } from './Contact';

type State = { kind: 'idle' } | { kind: 'busy' } | { kind: 'done'; handle?: string } | { kind: 'error'; message: string };

function AuthAside({ mode }: { mode: 'login' | 'signup' }) {
  return (
    <div className="stack">
      <span className="eyebrow"><Icon name="user" size={16} /> {mode === 'login' ? 'Log in' : 'Join the loop'}</span>
      <h1 style={{ fontSize: 'clamp(2rem,1.4rem + 2.8vw,3.25rem)', letterSpacing: '-0.04em', lineHeight: 1.08 }}>
        {mode === 'login' ? 'Welcome back.' : 'Join the loop.'}
      </h1>
      <p className="lead">{mode === 'login' ? 'Log in with your LoopVib email or @ID.' : 'One account for Glow, Hush, videos and local groups.'}</p>
      <p className="muted small">Your LoopVib account lives in the LoopVib app. This website has no signed-in area, so it never keeps you signed in here.</p>
    </div>
  );
}

function NotConnected({ mode }: { mode: 'login' | 'signup' }) {
  return (
    <div className="stack">
      <Notice tone="info" title={mode === 'signup' ? 'Create your account in the LoopVib app.' : 'Log in from the LoopVib app.'}>
        Accounts are created and used in the LoopVib mobile app, not on this website. Need access or help? Contact our team.
      </Notice>
      <div className="btn-row">
        <SiteLink to="/features" className="btn btn--primary">Explore features</SiteLink>
        <SiteLink to="/contact?topic=support" className="btn">Contact us</SiteLink>
      </div>
    </div>
  );
}

/** HGV2-30: separate Hush and Glow entry points into the one signed-in web app (same account, no second login system). */
export function WebSpaces({ only }: { only?: 'hush' | 'glow' }) {
  const look = useSiteLook(); const open = useSiteOpen('webapp'); const spaces = ((only ? [only] : ['glow', 'hush']) as ('hush' | 'glow')[]).filter(s => !sectionOff(look, s));
  if (!open || !webAppLink('glow') || !spaces.length) return null;
  return (
    <div className="stack" aria-label="Use LoopVib on the web">
      <p className="caption">Use LoopVib in your browser with the same account:</p>
      <div className="btn-row">
        {spaces.map(sp => <a key={sp} className={`btn${only ? ' btn--primary' : ''}`} href={webAppLink(sp)} rel="noopener">{sp === 'hush' ? 'Open Hush on the web' : 'Open Glow on the web'}</a>)}
      </div>
    </div>
  );
}

export function SpaceLogin({ space }: { space: 'hush' | 'glow' }) {
  const open = useSiteOpen('webapp');      // the web app closed in admin: no button into it
  const name = space === 'hush' ? 'Hush' : 'Glow';
  return (
    <section className="container auth-wrap">
      <div className="form-card stack">
        <h1>Log in to {name}</h1>
        <p className="lead">{space === 'hush' ? 'Your private chats, calls and local groups.' : 'Your public posts, videos and stories.'} One LoopVib account works for both.</p>
        {open && webAppLink(space) ? <WebSpaces only={space} /> : <NotConnected mode="login" />}
        {pathHidden(useSiteLook(), space === 'hush' ? '/login/glow' : '/login/hush') ? null : <p className="caption">Using the other side? <SiteLink to={space === 'hush' ? '/login/glow' : '/login/hush'}>Log in to {space === 'hush' ? 'Glow' : 'Hush'}</SiteLink>.</p>}
      </div>
    </section>
  );
}

export function Login() {
  const [v, setV] = useState<LoginInput>({ identifier: '', password: '' });
  const [code, setCode] = useState('');
  const [ticket, setTicket] = useState<string | null>(null);
  const [errors, setErrors] = useState<Errors<keyof LoginInput>>({});
  const [state, setState] = useState<State>({ kind: 'idle' });
  const formRef = useRef<HTMLFormElement>(null);
  const connected = isAuthConnected();

  async function finish(token: string, handle?: string) {
    await auth.logout(token); // the public site has nowhere to keep a session, so close it straight away
    setV({ identifier: '', password: '' });
    setState({ kind: 'done', handle });
    track({ name: 'form_result', form: 'login', outcome: 'success' });
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (ticket) {
      if (!/^\d{6,8}$/.test(code.trim())) { setState({ kind: 'error', message: 'Enter the 6-digit code from your authenticator app.' }); return; }
      setState({ kind: 'busy' });
      try { const r = await auth.verifyMfa({ ticket, code: code.trim() }); setTicket(null); setCode(''); await finish(r.token, r.user?.handle); }
      catch (err) { const e = err as ApiError; setState({ kind: 'error', message: e.status === 404 ? 'Signing in on the website is turned off right now. Please use the LoopVib app.' : e.message }); }
      return;
    }
    const errs = validateLogin(v); setErrors(errs);
    const first = Object.keys(errs)[0];
    if (first) { formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus(); track({ name: 'form_result', form: 'login', outcome: 'invalid' }); return; }
    setState({ kind: 'busy' });
    try {
      const r = await auth.login({ email: v.identifier.trim(), password: v.password });
      if (isMfa(r)) { setV(s => ({ ...s, password: '' })); setTicket(r.mfaTicket); setState({ kind: 'idle' }); return; }
      await finish(r.token, r.user?.handle);
    } catch (err) {
      const e = err as ApiError;      // 404: sign-in on the website is switched off (landingLogin), also halfway through the second step
      setState({ kind: 'error', message: e.status === 404 ? 'Signing in on the website is turned off right now. Please use the LoopVib app.' : e.message });
      track({ name: 'form_result', form: 'login', outcome: 'error' });
    }
  }
  const busy = state.kind === 'busy';
  return (
    <section className="container auth-wrap">
      <AuthAside mode="login" />
      <div className="form-card">
        {!connected ? <NotConnected mode="login" /> : state.kind === 'done' ? (
          <div role="status" className="stack">
            <Notice tone="success" title={`Your details are correct${state.handle ? `, ${state.handle}` : ''}.`}>Open the LoopVib app to continue. This website doesn't keep you signed in, so we've closed the session it opened.</Notice>
            <SiteLink to="/" className="btn">Back to home</SiteLink>
          </div>
        ) : (
          <form ref={formRef} className="form" noValidate onSubmit={submit}>
            {ticket ? (
              <div className="field">
                <label htmlFor="l-code">Two-step verification code</label>
                <input id="l-code" name="code" className="input" inputMode="numeric" autoComplete="one-time-code" maxLength={8} value={code} onChange={e => setCode(e.target.value)} autoFocus />
                <p className="hint">Two-step sign-in is on for this account. Enter the code from your authenticator app.</p>
              </div>
            ) : (
              <>
                <div className="field">
                  <label htmlFor="l-id">Email or @ID</label>
                  <input id="l-id" name="identifier" className="input" autoComplete="username" maxLength={200} value={v.identifier} onChange={e => setV(s => ({ ...s, identifier: e.target.value }))} aria-required aria-invalid={!!errors.identifier} aria-describedby={errors.identifier ? 'l-id-err' : undefined} />
                  <FieldError id="l-id-err" msg={errors.identifier} />
                </div>
                <div className="field">
                  <label htmlFor="l-pw">Password</label>
                  <input id="l-pw" name="password" type="password" className="input" autoComplete="current-password" maxLength={200} value={v.password} onChange={e => setV(s => ({ ...s, password: e.target.value }))} aria-required aria-invalid={!!errors.password} aria-describedby={errors.password ? 'l-pw-err' : undefined} />
                  <FieldError id="l-pw-err" msg={errors.password} />
                </div>
              </>
            )}
            <div aria-live="assertive">{state.kind === 'error' && <Notice tone="error" title="Couldn't log in.">{state.message}</Notice>}</div>
            <button type="submit" className="btn btn--primary btn--block" disabled={busy} aria-busy={busy}>{busy ? <><span className="spinner" aria-hidden="true" /> Checking…</> : 'Log in'}</button>
            <p className="caption">New here? <SiteLink to="/signup">Create an account</SiteLink>. Forgot your password? Reset it in the app.</p>
            <WebSpaces />
          </form>
        )}
      </div>
    </section>
  );
}

export function Signup() {
  const [params] = useSearchParams();
  // Read the query after mount so server-rendered HTML (no query) and the first client render match.
  const [role, setRole] = useState<string | null>(null);
  useEffect(() => setRole(params.get('role') === 'creator' ? 'creator' : null), [params]);
  const [v, setV] = useState<SignupInput>({ name: '', handle: '', email: '', password: '', agree: false });
  const [errors, setErrors] = useState<Errors<keyof SignupInput>>({});
  const [state, setState] = useState<State>({ kind: 'idle' });
  const formRef = useRef<HTMLFormElement>(null);
  const connected = isAuthConnected();
  const [birth, setBirth] = useState('');   // the server decides who is old enough; it refuses in its own words when the date is needed
  const check = (k: 'name' | 'handle' | 'email' | 'password') => () => { if (v[k].trim()) setErrors(x => ({ ...x, [k]: validateSignup(v)[k] })); };      // on leaving a field that has words in it
  const set = (k: 'name' | 'handle' | 'email' | 'password') => (e: { target: { value: string } }) => { setV(s => ({ ...s, [k]: e.target.value })); if (errors[k]) setErrors(x => ({ ...x, [k]: undefined })); };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const errs = validateSignup(v); setErrors(errs);
    const first = Object.keys(errs)[0];
    if (first) { formRef.current?.querySelector<HTMLElement>(`[name="${first}"]`)?.focus(); track({ name: 'form_result', form: 'signup', outcome: 'invalid' }); return; }
    setState({ kind: 'busy' });
    try {
      const r = await auth.signup({ name: v.name.trim(), handle: '@' + normaliseHandle(v.handle), email: v.email.trim().toLowerCase(), password: v.password, ...(birth ? { birthDate: birth } : {}) });
      await auth.logout(r.token);
      setV(s => ({ ...s, password: '' }));
      setState({ kind: 'done', handle: r.user?.handle ?? '@' + normaliseHandle(v.handle) });
      track({ name: 'form_result', form: 'signup', outcome: 'success' }); promoSignup();
    } catch (err) {
      const e = err as ApiError;      // 404: joining on the website is switched off (landingSignup)
      setState({ kind: 'error', message: e.status === 404 ? 'Joining on the website is turned off right now. Please get the LoopVib app.' : e.message });
      track({ name: 'form_result', form: 'signup', outcome: 'error' });
    }
  }
  const busy = state.kind === 'busy';
  return (
    <section className="container auth-wrap">
      <AuthAside mode="signup" />
      <div className="form-card">
        {role && <p className="eyebrow" style={{ marginBottom: 'var(--s-4)' }}><Icon name="creator" size={16} /> Creator sign-up</p>}
        {!connected ? <NotConnected mode="signup" /> : state.kind === 'done' ? (
          <div role="status" className="stack">
            <Notice tone="success" title={`Account created: ${state.handle}`}>Now log in with the LoopVib app.</Notice>
            <SiteLink to="/features" className="btn">Explore features</SiteLink>
          </div>
        ) : (
          <form ref={formRef} className="form" noValidate onSubmit={submit}>
            <p className="hint">Please fill in every field.</p>
            <div className="field">
              <label htmlFor="s-name">Your name</label>
              <input id="s-name" name="name" className="input" autoComplete="name" maxLength={60} value={v.name} onChange={set('name')} onBlur={check('name')} aria-required aria-invalid={!!errors.name} aria-describedby={errors.name ? 's-name-err' : undefined} />
              <FieldError id="s-name-err" msg={errors.name} />
            </div>
            <div className="field">
              <label htmlFor="s-handle">Choose your @ID</label>
              <input id="s-handle" name="handle" className="input" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={21} placeholder="@yourname" value={v.handle} onChange={set('handle')} onBlur={check('handle')} aria-required aria-invalid={!!errors.handle} aria-describedby={`s-handle-hint${errors.handle ? ' s-handle-err' : ''}`} />
              <p id="s-handle-hint" className="hint">3–20 letters, numbers, dots or underscores. People can find you by it.</p>
              <FieldError id="s-handle-err" msg={errors.handle} />
            </div>
            <div className="field">
              <label htmlFor="s-email">Email</label>
              <input id="s-email" name="email" type="email" inputMode="email" className="input" autoComplete="email" maxLength={200} value={v.email} onChange={set('email')} onBlur={check('email')} aria-required aria-invalid={!!errors.email} aria-describedby={errors.email ? 's-email-err' : undefined} />
              <FieldError id="s-email-err" msg={errors.email} />
            </div>
            <div className="field">
              <label htmlFor="s-pw">Password</label>
              <input id="s-pw" name="password" type="password" className="input" autoComplete="new-password" maxLength={200} value={v.password} onChange={set('password')} onBlur={check('password')} aria-required aria-invalid={!!errors.password} aria-describedby={`s-pw-hint${errors.password ? ' s-pw-err' : ''}`} />
              <p id="s-pw-hint" className="hint">At least 8 characters, with upper- and lower-case letters and a number.</p>
              <FieldError id="s-pw-err" msg={errors.password} />
            </div>
            <div className="field">
              <label htmlFor="s-birth">Date of birth</label>
              <input id="s-birth" name="birthDate" type="date" className="input" autoComplete="bday" value={birth} onChange={e => setBirth(e.target.value)} />
            </div>
            <div className="field">
              <label className="check" htmlFor="s-agree">
                <input id="s-agree" name="agree" type="checkbox" aria-required checked={v.agree} onChange={e => { setV(s => ({ ...s, agree: e.target.checked })); if (errors.agree) setErrors(x => ({ ...x, agree: undefined })); }} aria-invalid={!!errors.agree} aria-describedby={errors.agree ? 's-agree-err' : undefined} />
                <span>I'm at least 18 years old.</span>
              </label>
              <FieldError id="s-agree-err" msg={errors.agree} />
            </div>
            <div aria-live="assertive">{state.kind === 'error' && <Notice tone="error" title="Account not created.">{state.message}</Notice>}</div>
            <button type="submit" className="btn btn--prism btn--block" disabled={busy} aria-busy={busy}>{busy ? <><span className="spinner" aria-hidden="true" /> Creating account…</> : 'Create account'}</button>
            <p className="caption">See how we handle your data in <SiteLink to="/privacy">Privacy</SiteLink>. Already have an account? <SiteLink to="/login">Log in</SiteLink>.</p>
          </form>
        )}
      </div>
    </section>
  );
}
