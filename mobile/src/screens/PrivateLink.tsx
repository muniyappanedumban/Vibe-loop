// Private share links (features.privateShareLinks, OFF). The server part existed without a screen (register row "Link sharing").
// With a Drop's id: its author makes a link that ends (and may stop after a number of openings), sees the live ones and takes one back.
// With a token, or a link pasted here: a signed-in person opens the Drop. The server decides who may; every refusal reads the same.
// A link is shown once, when it is made: the server keeps only its fingerprint, so it cannot be shown again.
import React, { useCallback, useEffect, useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { liveSheet } from '../theme/liveSheet';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { HOURS, VIEWS, linkOf, tokenOf, untilText } from '../lib/privateLink';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';

type Live = { end: string; until: number; maxViews: number | null; views: number };

export function PrivateLink({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const given = String(route?.params?.token ?? '');
  const { show, toast } = useToast();
  const [links, setLinks] = useState<Live[] | null>(null); const [noList, setNoList] = useState<string | null>(null); const [hours, setHours] = useState(24); const [max, setMax] = useState(0);
  const [made, setMade] = useState(''); const [busy, setBusy] = useState(false); const [paste, setPaste] = useState(''); const [err, setErr] = useState('');
  const load = useCallback(() => { if (!id) return; setNoList(null); call<{ links: Live[] }>('GET', `/posts/${encodeURIComponent(id)}/private-links`).then(r => setLinks(r.links ?? [])).catch(e => setNoList(e.message ?? '')); }, [id]);
  useEffect(load, [load]);
  const open = useCallback((token: string) => {
    if (!token) { setErr($t('app.screens.PrivateLink.bad', "That doesn't look like a private link")); return; }
    setBusy(true); setErr('');
    call<{ post: any }>('GET', `/private-links/${encodeURIComponent(token)}`).then(r => (navigation.replace ?? navigation.navigate)('PostDetail', { id: r.post.id, post: r.post })).catch(e => setErr(e.message ?? '')).finally(() => setBusy(false));
  }, [navigation]);
  useEffect(() => { if (given) open(given); }, [given, open]);
  const make = () => {
    setBusy(true); setErr('');
    call<{ token: string }>('POST', `/posts/${encodeURIComponent(id)}/private-links`, { hours, ...(max ? { maxViews: max } : {}) }).then(r => { setMade(linkOf(r.token)); load(); }).catch(e => setErr(e.message ?? '')).finally(() => setBusy(false));
  };
  const back = (end: string) => call('DELETE', `/posts/${encodeURIComponent(id)}/private-links/${encodeURIComponent(end)}`).then(() => { show($t('app.screens.PrivateLink.taken', 'Link taken back')); load(); }).catch(e => setErr(e.message ?? ''));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.PrivateLink.title', 'Private link')} sub={id ? $t('app.screens.PrivateLink.sub_make', 'A link to this Drop that ends by itself') : $t('app.screens.PrivateLink.sub_open', 'Open a Drop someone shared with you')} />
      {err ? <Text style={[T.small, s.err]} accessibilityRole="alert">{err}</Text> : null}
      {id ? <>
        <Section title={$t('app.screens.PrivateLink.ends', 'Ends after')}>
          <View style={s.chips}>{HOURS.map(h => <Chip key={h[0]} label={$t('app.screens.PrivateLink.h' + h[0], h[1])} active={hours === h[0]} onPress={() => setHours(h[0])} />)}</View>
        </Section>
        <Section title={$t('app.screens.PrivateLink.opens', 'Can be opened')}>
          <View style={s.chips}>{VIEWS.map(v => <Chip key={v[0]} label={$t('app.screens.PrivateLink.v' + v[0], v[1])} active={max === v[0]} onPress={() => setMax(v[0])} />)}</View>
        </Section>
        <Btn style={s.gap} title={$t('app.screens.PrivateLink.make', 'Make link')} icon="link" disabled={busy} onPress={make} />
        {made ? <Card style={s.made}>
          <Text style={T.small}>{$t('app.screens.PrivateLink.once', 'Copy it now. It is shown only this once.')}</Text>
          <Text selectable style={[T.small, s.link]} numberOfLines={3}>{made}</Text>
          <Btn small title={$t('app.screens.PrivateLink.copy', 'Copy link')} icon="link" onPress={() => Clipboard.setStringAsync(made).then(() => show($t('app.screens.PrivateLink.copied', 'Link copied')))} />
          <View style={{ height: S.sm }} />
          <Btn small kind="ghost" title={$t('app.screens.PrivateLink.send', 'Send it')} icon="send" onPress={() => { Share.share({ message: made }).catch(() => {}); }} />
          <Text style={[T.small, s.note]}>{$t('app.screens.PrivateLink.how', 'The other person opens it in LoopVib, signed in: by tapping it, or by pasting it under Me > Open a private link.')}</Text>
        </Card> : null}
        <Section title={$t('app.screens.PrivateLink.live', 'Live links')}>
          {noList || !links ? <LoadState loading={!noList} err={noList} onRetry={load} /> : links.length ? links.map(l => <Row key={l.end} icon="link" title={'…' + l.end} sub={untilText(l, Date.now())} right={<Btn small kind="ghost" title={$t('app.screens.PrivateLink.take_back', 'Take back')} onPress={() => back(l.end)} />} />)
            : <Text style={T.small}>{$t('app.screens.PrivateLink.none', 'No live links for this Drop.')}</Text>}
        </Section>
      </> : <>
        <Field label={$t('app.screens.PrivateLink.paste', 'Paste the link')} value={paste} onChangeText={setPaste} autoCapitalize="none" autoCorrect={false} />
        <Btn style={s.gap} title={$t('app.screens.PrivateLink.open', 'Open')} disabled={busy || !paste.trim()} onPress={() => open(tokenOf(paste))} />
        <Text style={[T.small, s.note]}>{$t('app.screens.PrivateLink.rules', 'A link stops working when its time is over, when it has been opened enough times, or when its owner takes it back.')}</Text>
      </>}
    </Screen>{toast}</View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm },
  made: { marginTop: S.md },
  gap: { marginTop: S.md },
  link: { marginVertical: S.sm, color: C.ink },
  note: { marginTop: S.md, color: C.inkSoft },
  err: { color: C.danger, marginBottom: S.sm },
}));
