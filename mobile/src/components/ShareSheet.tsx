// The Share list of LoopVib (features.shareApps, OFF): a Hush chat, copy, and only the apps the admin switched on. Every Share button of the app asks
// React Native's Share.share; while the switch is on this answers it instead of the phone's own list of every app, so no page needs its own.
import React, { useEffect, useState } from 'react';
import { Linking, Pressable, ScrollView, Share, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { MoModal } from '../lib/motion';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { Icon } from './Icon';
import { t as $t, useConfig } from '../lib/config';
import { online } from '../lib/api';
import { hushShown } from '../lib/sides';
import { flash } from '../lib/flash';
import { appsOn, copies, ourList, wordsOf, type ShareApp, type ShareWhat } from '../lib/shareApps';

const K = 'app.components.ShareSheet.';
type Ask = { what: ShareWhat; opts?: any; done: (sent: boolean) => void };
const phones = Share.share.bind(Share);
const feats = () => useConfig.getState().cfg.features as Record<string, unknown>;
let show: ((a: Ask) => void) | null = null;
(Share as any).share = (what: ShareWhat, opts?: any) => show && ourList(feats(), what)
  ? new Promise(ok => show!({ what, opts, done: sent => ok({ action: sent ? Share.sharedAction : Share.dismissedAction }) }))
  : phones(what as any, opts);

function Row({ icon, title, sub, on }: { icon: string; title: string; sub?: string; on: () => void }) {
  return <Pressable onPress={on} accessibilityRole="button" accessibilityLabel={sub ? `${title}. ${sub}` : title} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 52, paddingVertical: S.xs }}>
    <Icon name={icon as any} size={22} color={C.violet} /><View style={{ flex: 1 }}><Text style={T.body}>{title}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}</View></Pressable>;
}

export function ShareSheetHost({ go }: { go: (route: string, params: object) => void }) {
  const [a, setA] = useState<Ask | null>(null); const f = useConfig(c => c.cfg.features) as Record<string, unknown>;
  useEffect(() => { show = x => setA(old => { old?.done(false); return x; }); return () => { show = null; }; }, []);
  if (!a) return null;
  const text = wordsOf(a.what); const end = (sent: boolean) => { setA(null); a.done(sent); };
  const copy = () => Clipboard.setStringAsync(text).then(() => true, () => false);
  const open = async (x: ShareApp) => {
    const put = copies(x, text) && await copy();
    try { await Linking.openURL(x.open(text)); if (put) flash($t(K + 'copied_paste', 'Copied. Paste it in {app}').replace('{app}', x.name)); end(true); }
    catch { flash($t(K + 'no_app', '{app} could not open').replace('{app}', x.name)); }
  };
  return <MoModal visible transparent low onRequestClose={() => end(false)}>
    <Pressable style={{ flex: 1 }} onPress={() => end(false)} accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close')} />
    <View style={{ backgroundColor: C.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg, maxHeight: '75%' }}>
      <Text style={T.h2} accessibilityRole="header">{$t(K + 'title', 'Share')}</Text><Text style={[T.small, { marginVertical: S.sm }]} numberOfLines={2}>{text}</Text>
      <ScrollView>
        {online() && hushShown() ? <Row icon="send" title={$t(K + 'hush', 'A chat in Hush')} on={() => { end(true); go('ShareToChat', { type: 'words', id: 'words', title: text }); }} /> : null}
        <Row icon="copy" title={$t(K + 'copy', 'Copy')} on={() => { void copy().then(ok => { flash(ok ? $t(K + 'copied', 'Copied') : $t(K + 'not_copied', 'Could not copy')); end(ok); }); }} />
        {appsOn(f).map(x => <Row key={x.id} icon={x.id === 'sms' || x.id === 'whatsapp' || x.id === 'telegram' ? 'chat' : 'globe'} title={x.name} sub={copies(x, text) ? $t(K + 'copy_first', 'Copied first, then you paste it there') : undefined} on={() => { void open(x); }} />)}
        {f.shareOther === true ? <Row icon="more" title={$t(K + 'other', 'More apps')} on={() => { const w = a; setA(null); setTimeout(() => { phones(w.what as any, w.opts).then((r: any) => w.done(r?.action !== Share.dismissedAction), () => w.done(false)); }, 350); }} /> : null}
      </ScrollView>
      <Btn kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => end(false)} />
    </View></MoModal>;
}
