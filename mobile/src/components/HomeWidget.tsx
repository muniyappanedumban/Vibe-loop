// The home-screen widget (owner's yes, 16 Dec; features.homeWidget, OFF; each person may switch it off for themselves). Android: modules/loopvib-widget.
// iPhone, the browser and an app made before it have no module, so nothing is offered there. What it may show: lib/homeWidgetRules.ts.
import { shownLang, t as $t, useConfig, useSwitch } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Platform, Text } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { useChat } from '../chat/useChat';
import { useVaultForCounts } from '../chat/vault';
import { T } from '../theme/tokens';
import { useSession } from '../lib/api';
import { useAppLock } from '../lib/appLock';
import { hushUnread, unreadNotices } from '../lib/counts';
import { widgetOffer, widgetShows } from '../lib/homeWidgetRules';
import { useStore } from '../store/useStore';
import { Btn, Card } from './UI';
import { dateTime } from '../lib/locale';

const N: any = Platform.OS === 'android' ? requireOptionalNativeModule('LoopvibWidget') : null;
const safe = <T,>(f: () => T, or: T): T => { try { return f(); } catch { return or; } };
const clockNow = () => dateTime(Date.now(), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

/** Mounted once in App. Draws nothing. */
export function HomeWidgetHost() { return N ? <Host /> : null; }
function Host() {
  const on = useSwitch('homeWidget'); const loadedAt = useConfig(s => s.loadedAt); const chats = useConfig(s => s.cfg.modules.chat !== false); const lang = useConfig(s => shownLang(s.cfg));
  const online = useSession(s => s.mode === 'online' && !!s.token); const who = useSession(s => s.activeId);
  const since = useRef({ who: '', at: 0 }); const key = online ? String(who) : ''; if (since.current.who !== key) since.current = { who: key, at: Date.now() };
  const lock = useAppLock(s => !s.loaded || s.on);      // not read yet counts as on: no numbers
  const vault = useVaultForCounts(); const ready = useChat(s => s.ready); const talks = useChat(s => hushUnread(s.convs, vault)); const alerts = useStore(s => unreadNotices(s.notices as any, vault));
  const offer = widgetOffer({ online, on, loadedAt, since: since.current.at });
  useEffect(() => { if (offer !== 'wait') safe(() => N.allow(offer === 'allow'), undefined); }, [offer, key]);
  const known = !chats || (ready && vault !== null);
  useEffect(() => {
    if (!online) { safe(() => N.show(null), undefined); return; }      // signed out: nothing of the last person stays on the home screen
    const draw = () => { const locked = lock || !known || !on;
      safe(() => N.show(JSON.stringify(widgetShows({ online, locked, talks: chats ? talks : null, alerts, when: clockNow(), words: { talks: $t('app.components.HomeWidget.talks', 'Messages'), alerts: $t('app.components.HomeWidget.alerts', 'Alerts'), post: $t('app.components.HomeWidget.post', 'New post') } }))), undefined); };
    draw(); const sub = AppState.addEventListener('change', s => { if (s !== 'active') draw(); });      // leaving the app: the time on it is the time it was true
    return () => sub.remove();
  }, [online, key, on, lock, known, chats, talks, alerts, lang]);
  return null;
}

/** Control Room, Look: add the widget. Hidden while it is switched off, and on phones that have none. */
export function HomeWidgetCard() {
  const on = useSwitch('homeWidget'); const locked = useAppLock(s => s.on); const [placed, setPlaced] = useState(() => (N ? safe(() => N.placed() as number, 0) : 0)); const [no, setNo] = useState(false);
  useEffect(() => { if (!N) return; const s = AppState.addEventListener('change', x => { if (x === 'active') setPlaced(safe(() => N.placed() as number, 0)); }); return () => s.remove(); }, []);
  if (!N || !on) return null;
  return <Card style={{ marginTop: 12 }}>
    <Text accessibilityRole="header" style={T.h3}>{$t('app.components.HomeWidget.title', 'Home screen widget')}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{locked ? $t('app.components.HomeWidget.locked', 'App lock is on, so the widget shows no numbers. It only opens LoopVib and a new post.')
      : $t('app.components.HomeWidget.why', 'Shows how many new messages and alerts you had when you last used LoopVib, and opens a new post. Never a name or a word from a chat.')}</Text>
    {placed ? <Text style={T.small}>{$t('app.components.HomeWidget.placed', 'It is on your home screen. To take it off, hold it there and remove it.')}</Text>
      : safe(() => N.canAdd() as boolean, false) && !no ? <Btn small title={$t('app.components.HomeWidget.add', 'Add to home screen')} onPress={() => setNo(!safe(() => { N.allow(true); return N.add() as boolean; }, false))} />
      : <Text style={T.small}>{$t('app.components.HomeWidget.by_hand', 'Hold an empty place on your home screen, choose Widgets, then LoopVib.')}</Text>}
  </Card>;
}
