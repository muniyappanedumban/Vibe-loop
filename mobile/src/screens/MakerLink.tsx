// Make from a link (Design maker + Story maker, owner 13 Dec 2026). Paste a link, the server reads the words the page shows the
// public, and the person starts a design or a story about the same subject. Pictures, video and music from the link are not taken.
import { t as $t } from '../lib/config';
import React, { useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, LoadState, Row, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { useMaker } from '../lib/useMaker';
import { MakerTool, LinkRead, looksLikeLink, posterLines, storyText, leftLine, canMake, PriceAsk, newIdem, askFrom, canPay, askLine } from '../lib/maker';
import { rupeeText } from '../lib/applyFee';

export function MakerLink({ navigation, route }: any) {
  const { st, setSt, no: noSt, read: readSt } = useMaker(); const [tool, setTool] = useState<MakerTool>(route?.params?.tool === 'story' ? 'story' : 'design');
  const [url, setUrl] = useState(''); const [read, setRead] = useState<LinkRead | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const mine = st ? st[tool] : null;
  const fetchLink = async () => {
    setBusy(true); setRead(null);
    try { setRead(await call<LinkRead>('POST', '/maker/from-link', { url: url.trim(), tool }, 15000)); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  // Paid extras: the first tap never pays. The server answers with the price; the person sees it and taps again to pay exactly that.
  const idem = useRef(newIdem()); const [ask, setAsk] = useState<PriceAsk | null>(null);
  const make = async (payPaise?: number) => {
    if (!read) return; setBusy(true);
    try {
      const now = await call<any>('POST', '/maker/use', { tool, idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setSt(s => (s ? { ...s, [tool]: now } : s));
      idem.current = newIdem(); setAsk(null);
      if (tool === 'design') navigation.navigate('PosterMaker', { lines: posterLines(read) });
      else navigation.navigate('NewPost', { mode: 'story', text: storyText(read) });
    } catch (e: any) {
      const price = askFrom(e?.status, e?.body);
      if (price) setAsk(price);                                                     // also when the price changed meanwhile: the new one is shown, nothing was paid
      else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t("app.screens.MakerLink.pay_again", "That payment can't be used again. Tap Make to see the price."), 'err'); }
      else show(e.message, 'err');
    } finally { setBusy(false); }
  };
  if (st === undefined || noSt) return <Screen><Header title={$t("app.screens.MakerLink.make_from_a_link", "Make from a link")} /><LoadState loading={!noSt} err={noSt} onRetry={readSt} /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MakerLink.make_from_a_link", "Make from a link")} sub={$t("app.screens.MakerLink.sub", "Paste a link. We read its words and you make your own.")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
        {st?.design.on ? <Chip label={$t("app.screens.MakerLink.design", "Design")} active={tool === 'design'} onPress={() => setTool('design')} /> : null}
        {st?.story.on ? <Chip label={$t("app.screens.MakerLink.story", "Story")} active={tool === 'story'} onPress={() => setTool('story')} /> : null}
      </View>
      <Field label={$t("app.screens.MakerLink.link", "Link")} value={url} onChangeText={setUrl} placeholder={$t("app.screens.MakerLink.https", "https://")} autoCapitalize="none" keyboardType="url" />
      <Btn title={busy && !read ? $t("app.screens.MakerLink.reading", "Reading…") : $t("app.screens.MakerLink.read_link", "Read the link")} icon="link" disabled={busy || !online() || !looksLikeLink(url) || !mine?.on || !st?.fromLink} onPress={fetchLink} />
      {mine?.on ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{leftLine(mine)}</Text> : null}
      {read ? <Card style={{ marginTop: S.lg }}>
        <Text style={T.h3}>{read.title ?? read.about}</Text>
        {read.points.slice(0, 3).map(p => <Text key={p} style={[T.body, { color: C.inkSoft, marginTop: S.xs }]}>{p}</Text>)}
        {read.credit ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{read.credit}</Text> : null}
        <Btn style={{ marginTop: S.md }} title={tool === 'design' ? $t("app.screens.MakerLink.make_design", "Make a design") : $t("app.screens.MakerLink.make_story", "Make a story")} icon={tool === 'design' ? 'image' : 'spark'} disabled={busy || !mine || !canMake(mine) || !!ask} onPress={() => make()} />
        {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          <Text style={T.body}>{askLine(ask)}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
            {canPay(ask) ? <Btn small title={`${$t("app.screens.MakerLink.pay_and_make", "Pay and make")} · ${rupeeText(ask.paise)}`} icon="cash" disabled={busy} onPress={() => make(ask.paise)} /> : null}
            <Btn small kind="ghost" title={$t("app.screens.MakerLink.not_now", "Not now")} disabled={busy} onPress={() => setAsk(null)} /></View>
          {canPay(ask) ? null : <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t("app.screens.MakerLink.need_credits", "Add credits first, or come back tomorrow for the free ones.")}</Text>}
        </View> : null}
      </Card> : null}
      <Card style={{ marginTop: S.lg }}>
        <Row icon="shield" title={$t("app.screens.MakerLink.rule_title", "What we take from a link")} sub={$t("app.screens.MakerLink.rule", "Only the words the page shows everyone, and its name as the source. Pictures, video and music stay with their owner. Add your own photo or video.")} />
      </Card>
    </Screen>{toast}</View>
  );
}
