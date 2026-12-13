// Screens opened without the id they need (deep link, web /app/ crawl, stale back stack) show a friendly
// "nothing to show" state with a way back, instead of crashing. Wraps the screen so hook order never changes.
import { t as $t } from '../lib/config';
import React from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { useLexLabel } from '../lib/lexicon';
import { Screen, Header, Card, Btn } from './UI';

export function MissingParam({ navigation, what }: { navigation?: any; what: string }) {
  const word = useLexLabel(what);   // the name people see (Blink → Story), same as the title
  const back = () => (navigation?.canGoBack?.() ? navigation.goBack() : navigation?.navigate?.('Main'));
  return (
    <Screen>
      <Header title={what} />
      <Card><Text style={T.small}>{`We couldn't find this ${word.toLowerCase()} — the link may be old or incomplete.`}</Text></Card>
      <Btn title={$t("app.components.RouteGuard.go_back", "Go back")} icon="back" style={{ marginTop: S.lg }} onPress={back} />
    </Screen>
  );
}

/** withParams(Screen, ['id'], 'Post'): render Screen only when every listed route param is a non-empty value. */
export function withParams<P extends { route?: any; navigation?: any }>(Comp: React.ComponentType<P>, keys: string[], what: string, ok?: (p: P) => boolean) {
  const G = (p: P) => {
    const params = p.route?.params ?? {};
    const has = keys.every(k => params[k] != null && params[k] !== '') && (!ok || ok(p));
    return has ? <Comp {...p} /> : <MissingParam navigation={p.navigation} what={what} />;
  };
  G.displayName = `Guarded(${Comp.displayName || Comp.name})`;
  return G;
}
