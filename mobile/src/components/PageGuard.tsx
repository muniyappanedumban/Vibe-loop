// One broken page must not take the whole app with it. A fault while a page is drawn stops at that page: the tabs, the other pages and the place the person was in stay.
// AppErrorBoundary (SystemStates) stays around everything for what is outside a page. The fault goes to the same list as every other one (lib/crash): page name and fault only.
import React from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { report } from '../lib/crash';
import { errCode } from '../lib/errCode';
import { C, T, vfs } from '../theme/tokens';
import { Btn, Screen } from './UI';
import { Icon } from './Icon';

type P = { name: string; navigation?: any; children: React.ReactNode };
export class PageGuard extends React.Component<P, { err: Error | null }> {
  state = { err: null as Error | null }; private times = 0;
  static getDerivedStateFromError(err: Error) { return { err }; }
  componentDidCatch(err: Error) {
    try { report(err, false, this.props.name); } catch {}
    // broken again after "Try again": it may be the chosen design, so the next start takes the default look (owner, 8 Dec)
    if (++this.times > 1) try { require('../theme/designs').fallbackToDefaultDesign(); } catch {}
  }
  render() {
    if (!this.state.err) return this.props.children;
    const nav = this.props.navigation, back = !!nav?.canGoBack?.();
    return <Screen><View accessibilityRole="alert" style={{ alignItems: 'center', gap: 12, marginTop: 56 }}>
      <Icon name="flag" size={44} color={C.violet} />
      <Text style={[T.h2, { textAlign: 'center' }]}>{$t('app.components.PageGuard.title', 'This page stopped working')}</Text>
      <Text style={[T.body, { textAlign: 'center' }]}>{$t('app.components.PageGuard.safe', 'Your data is safe, and the rest of the app still works.')}</Text>
      <Btn icon="refresh" title={$t('app.components.SystemStates.try_again', 'Try again')} style={{ alignSelf: 'stretch' }} onPress={() => this.setState({ err: null })} />
      {back ? <Btn kind="ghost" title={$t('app.components.RouteGuard.go_back', 'Go back')} style={{ alignSelf: 'stretch' }} onPress={() => nav.goBack()} /> : null}
      <Text selectable style={{ color: C.inkSoft, fontSize: vfs(12), textAlign: 'center' }}>{errCode(this.state.err)}</Text>
    </View></Screen>;
  }
}
/** The pages of the tab bars, each with its own guard. Made once, so a tab is never drawn anew. */
export const guardTabs = (tabs: Record<string, React.ComponentType<any>>) => Object.fromEntries(Object.entries(tabs).map(([name, Comp]) => {
  const Guarded = (p: any) => <PageGuard name={name} navigation={p.navigation}><Comp {...p} /></PageGuard>;
  Guarded.displayName = `Guard(${name})`; return [name, Guarded];
})) as Record<string, React.ComponentType<any>>;
