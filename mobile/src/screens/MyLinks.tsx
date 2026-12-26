// My links (vl9, 22 Dec; Links preview): link card look, read later, own short links with opens, and own posts whose link is gone.
// Each part has its own switch (linkCardStyle, readLater, shortLinks, linkStats, deadLinks), all OFF; a part that is off is not shown.
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, TextInput, View, Share, Linking } from 'react-native';
import { Header, Screen, Card, Btn, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useFeature } from '../lib/config';
import { C, S, T } from '../theme/tokens';

import { checkLink } from '../lib/linkSafety';

export function MyLinks({ navigation }: any) {
  const { toast, show } = useToast();
  const styleOn = useFeature('linkCardStyle'), laterOn = useFeature('readLater'), shortOn = useFeature('shortLinks'), deadOn = useFeature('deadLinks'), checkOn = useFeature('rjiLinkCheck');
  const [style, setStyle] = useState<string | null>(null); const [later, setLater] = useState<any[]>([]); const [short, setShort] = useState<any[]>([]); const [dead, setDead] = useState<any[]>([]);
  const [url, setUrl] = useState('');
  const load = () => {
    if (styleOn) call<any>('GET', '/me/link-card').then(r => setStyle(r.style)).catch(() => {});
    if (laterOn) call<any>('GET', '/me/read-later').then(r => setLater(r.items)).catch(() => {});
    if (shortOn) call<any>('GET', '/me/short-links').then(r => setShort(r.links)).catch(() => {});
    if (deadOn) call<any>('GET', '/me/links/dead').then(r => setDead(r.links)).catch(() => {});
  };
  useEffect(load, [styleOn, laterOn, shortOn, deadOn]);
  const act = async (fn: () => Promise<any>, ok: string) => { try { await fn(); show(ok); load(); } catch (e: any) { show(e.message, 'err'); } };
  const base = (require('../lib/api') as any).API_URL ?? '';
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.MyLinks.title', 'My links')} />
    <ScrollView contentContainerStyle={{ padding: S.md, gap: S.sm }}>
      {styleOn ? <Card>
        <Text style={T.h3}>{$t('app.screens.MyLinks.look', 'How link cards look')}</Text>
        <View style={{ flexDirection: 'row', gap: 6, marginTop: S.sm }}>
          {([['big', $t('app.screens.MyLinks.big', 'Big')], ['small', $t('app.screens.MyLinks.small', 'Small')], ['text', $t('app.screens.MyLinks.text', 'Text only')]] as const).map(([k, n]) =>
            <Btn key={k} small kind={style === k ? undefined : 'ghost'} title={n} onPress={() => act(() => call('PUT', '/me/link-card', { style: k }), $t('app.screens.MyLinks.saved', 'Saved'))} />)}
        </View>
      </Card> : null}
      {checkOn ? <Card>
        <Text style={T.h3}>{$t('app.screens.MyLinks.check_title', 'Is this link safe?')}</Text>
        <TextInput value={url} onChangeText={setUrl} placeholder="https://" autoCapitalize="none" accessibilityLabel={$t('app.screens.MyLinks.check_link', 'Link to check')}
          style={{ borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: S.sm, color: C.ink, marginTop: S.sm }} />
        {url.trim() ? (() => { const r = checkLink(url.trim()); return <Text style={[T.small, { marginTop: S.sm, color: r.level === 'danger' ? C.pink : C.ink }]} accessibilityLiveRegion="polite">
          {r.level === 'danger' ? $t('app.screens.MyLinks.check_danger', 'Do not open this link.') : r.level === 'caution' ? $t('app.screens.MyLinks.check_caution', 'Be careful with this link.') : $t('app.screens.MyLinks.check_ok', 'Nothing wrong was found, but still take care.')} {r.site}{r.reasons.length ? ` · ${r.reasons.join(' · ')}` : ''}</Text>; })() : null}
      </Card> : null}
      {laterOn || shortOn ? <Card>
        <TextInput value={url} onChangeText={setUrl} placeholder="https://" autoCapitalize="none" accessibilityLabel={$t('app.screens.MyLinks.link', 'Link')}
          style={{ borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: S.sm, color: C.ink }} />
        <View style={{ flexDirection: 'row', gap: 6, marginTop: S.sm }}>
          {laterOn ? <Btn small title={$t('app.screens.MyLinks.keep', 'Read later')} onPress={() => act(() => call('POST', '/me/read-later', { url }), $t('app.screens.MyLinks.kept', 'Kept to read later'))} /> : null}
          {shortOn ? <Btn small kind="ghost" title={$t('app.screens.MyLinks.make_short', 'Make a short link')} onPress={() => act(() => call('POST', '/me/short-links', { url }), $t('app.screens.MyLinks.made', 'Short link made'))} /> : null}
        </View>
      </Card> : null}
      {laterOn ? <Card>
        <Text style={T.h3}>{$t('app.screens.MyLinks.later', 'Read later')}</Text>
        {later.length ? later.map(x => <View key={x.url} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 6 }}>
          <Text style={[T.small, { flex: 1 }]} numberOfLines={2} onPress={() => Linking.openURL(x.url)}>{x.preview?.title || x.url}</Text>
          <Btn small kind="ghost" title={$t('app.screens.MyLinks.done', 'Done')} onPress={() => act(() => call('DELETE', `/me/read-later?url=${encodeURIComponent(x.url)}`), $t('app.screens.MyLinks.removed', 'Removed'))} />
        </View>) : <Text style={T.small}>{$t('app.screens.MyLinks.later_empty', 'Nothing kept yet.')}</Text>}
      </Card> : null}
      {shortOn ? <Card>
        <Text style={T.h3}>{$t('app.screens.MyLinks.short', 'My short links')}</Text>
        {short.map(x => <View key={x.code} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 6 }}>
          <Text style={[T.small, { flex: 1 }]} numberOfLines={2}>{x.path} · {x.url}{x.opens != null ? ` · ${$t('app.screens.MyLinks.opens', 'opened {n} times').replace('{n}', String(x.opens))}` : ''}</Text>
          <Btn small kind="ghost" title={$t('app.screens.MyLinks.send', 'Send')} onPress={() => Share.share({ message: base + x.path })} />
          <Btn small kind="ghost" title={$t('app.screens.MyLinks.remove', 'Remove')} onPress={() => act(() => call('DELETE', `/me/short-links/${x.code}`), $t('app.screens.MyLinks.removed', 'Removed'))} />
        </View>)}
      </Card> : null}
      {deadOn && dead.length ? <Card>
        <Text style={T.h3}>{$t('app.screens.MyLinks.dead', 'Links that stopped working')}</Text>
        {dead.map(x => <Text key={x.post + x.url} style={[T.small, { marginTop: 6 }]} onPress={() => navigation.navigate('EditPost', { id: x.post })}>{x.url} · {$t('app.screens.MyLinks.fix', 'tap to edit the post')}</Text>)}
      </Card> : null}
    </ScrollView>
  </Screen>{toast}</View>;
}
