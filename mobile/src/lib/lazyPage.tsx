// A page whose code comes when it is first opened (the website only; scripts/babel-lazy-pages.js writes the calls while the site is built).
// While it comes: a calm empty page in the colours of the look, a small wheel only when it takes longer. If it can't come (no internet, or
// the site was renewed meanwhile) it says so and offers "Try again". Once fetched it is drawn at once, like any page.
// On a good connection the other pages are fetched quietly afterwards, so they still open when the internet goes away.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, Text, View } from 'react-native';
import { C } from '../theme/tokens';
import { t as $t } from './config';
import { calm, pick, pause } from './lazyPages';

type Loader = () => Promise<any>;
const waiting: Loader[] = [];      // not fetched yet, in the order the lists name them
let quiet = false;

/** One after the other, in idle moments; stops at the first that can't come and tries again later. */
function fetchQuietly() {
  if (quiet || Platform.OS !== 'web' || process.env.NODE_ENV === 'test') return; quiet = true;
  const g = globalThis as any; const idle = (f: () => void) => (g.requestIdleCallback ? g.requestIdleCallback(f, { timeout: 4000 }) : setTimeout(f, 250));
  const next = () => { if (!calm(g.navigator)) { setTimeout(next, pause); return; }
    const l = waiting.shift(); if (!l) { setTimeout(next, pause); return; }
    l().then(() => idle(next), () => { waiting.push(l); setTimeout(next, pause); }); };
  setTimeout(() => idle(next), 15000);
}

export function lazyPage(load: Loader, name: string, inline = false): React.ComponentType<any> {
  let Page: React.ComponentType<any> | null = null; let tries = 0;
  const get = () => load().then(m => { Page = pick(m, name); if (!Page) throw new Error(`no page ${name}`); });
  waiting.push(get); fetchQuietly();
  return function LazyPage(p: any) {
    const [, draw] = useState(0); const [bad, setBad] = useState(false); const [slow, setSlow] = useState(false); const [n, setN] = useState(0);
    const drawn = !!Page;      // the code may come between this drawing and the effect (another place asked for it): then draw again, or this place stays empty for good
    useEffect(() => { if (Page) { if (!drawn) draw(x => x + 1); return; } let live = true, w2: any; setBad(false); const w = setTimeout(() => live && setSlow(true), 350);
      get().then(() => { tries = 0; if (live) draw(x => x + 1); }, () => { tries += 1; if (!live) return; if (inline) w2 = setTimeout(() => live && setN(x => x + 1), Math.min(60000, 4000 * tries)); else { setBad(true); if (tries === 1) try { (require('./crash') as typeof import('./crash')).report(new Error(`page ${name} did not load`), false, name); } catch {} } }).finally(() => clearTimeout(w));
      return () => { live = false; clearTimeout(w); clearTimeout(w2); }; }, [n]);      // a part (the ringing page, a toast) tries again by itself
    if (Page) return <Page {...p} />;
    if (inline) return null;      // a part of a page that is already there: it appears when it has come
    const again = () => { if (tries > 1 && Platform.OS === 'web' && (globalThis as any).navigator?.onLine !== false) (globalThis as any).location?.reload(); else setN(x => x + 1); };      // twice in vain while online: the site is newer than this page
    const b = (label: string, go: () => void) => <Pressable onPress={go} accessibilityRole="button" style={{ minHeight: 44, paddingHorizontal: vsp(18), borderRadius: 22, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: C.ink, fontWeight: '700', fontSize: vfs(15) }}>{label}</Text></Pressable>;
    return <View style={{ flex: 1, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center', padding: vsp(24), gap: 12 }}>
      {bad ? <><Text accessibilityLiveRegion="polite" style={{ color: C.ink, fontSize: vfs(16), textAlign: 'center' }}>{$t('app.lib.lazyPage.failed', 'This page didn’t load. Check your internet connection and try again.')}</Text>
        <View style={{ flexDirection: 'row', gap: 10 }}>{b($t('app.lib.lazyPage.again', 'Try again'), again)}{p.navigation?.canGoBack?.() ? b($t('app.lib.lazyPage.back', 'Back'), () => p.navigation.goBack()) : null}</View></>
        : slow ? <ActivityIndicator color={C.inkSoft} accessibilityLabel={$t('app.lib.lazyPage.loading', 'Loading')} /> : null}
    </View>;
  };
}
