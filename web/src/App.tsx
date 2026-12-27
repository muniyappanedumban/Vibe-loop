import { applyButtons } from './buttonsOff';
import { applySkyline } from './skyline';
import { Suspense, lazy, useEffect, useState } from 'react';
import { api, getToken } from './api';
import { pageOn } from './roleMenu';
import { useRoute } from './router';
import { applyMotion, browserEnv, watchScroll } from './motion/runtime';
import { applyEffects, type Def as EffectDef } from './effects';
import { Loading, useLoad } from './ui';
import { ModePick } from './looks';
import { Grievance } from './grievance';
import { WebPromo } from './webPromo';
import { StatusPage } from './statusPage';
import { remember, remembered } from './statusModel';
import { SignIn } from './signIn';

// The Ads Manager opens with the sign-in page alone: the workspace (every page after sign-in) and the Hush landing page are fetched when
// they are first needed, so the first load is small. The sign-in page itself lives in signIn.tsx, apart from the other pages.
const Workspace = lazy(() => import('./workspace').then(m => ({ default: m.Workspace })));
const HushLanding = lazy(() => import('./extra').then(m => ({ default: m.HushLanding })));

export default function App() {
  const [tok, setTok] = useState(getToken);
  useEffect(() => { const f = () => setTok(getToken()); addEventListener('vl-auth', f); return () => removeEventListener('vl-auth', f); }, []);
  const route = useRoute();
  useEffect(() => { watchScroll(); api<Parameters<typeof applyMotion>[0] & NonNullable<Parameters<typeof applySkyline>[0]>>('/app-config').then(c => { applyButtons(c as Parameters<typeof applyButtons>[0]); return c; }).then(c => { void applyEffects(c, ids => api<{ defs: Record<string, EffectDef> }>(`/effects/defs?ids=${encodeURIComponent(ids.join(','))}`).then(r => r.defs), browserEnv()); return c; }).then(c => { applyMotion(c); applySkyline(c); }).catch(() => undefined); }, [tok]);   // R72: motions the admin switched on (all OFF by default)
  const boot = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  useEffect(() => { remember(boot.data?.features, localStorage); }, [boot.data]);      // statusPage (OFF): kept for the moment the server can't be asked
  if (route === '/status' && !boot.loading && (boot.data ? boot.data.features?.statusPage === true : remembered(localStorage))) return <main id="main"><StatusPage /></main>;
  if (route.startsWith('/hush') && !boot.loading && pageOn(boot.data?.features, 'adworks.hushLanding')) return <Suspense fallback={<Loading />}><HushLanding /></Suspense>;   // separate Hush business landing (no ads)
  return tok ? <Suspense fallback={<Loading />}><Workspace key={tok} /></Suspense> : <><SignIn /><div className="page narrow"><Grievance signedOut /></div><div className="page narrow"><ModePick cfg={boot.data} /></div><div className="page narrow"><WebPromo place="signin" /></div></>;   // r.3(2): also for people with no account
}

