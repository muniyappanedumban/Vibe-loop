// Compose a Question post (EM-13-008) or a Link post (EM-13-009). params { mode: 'question' | 'link' }
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Btn, Field, Chip, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useFeature } from '../lib/config';
import { LinkCard } from '../components/LinkCard';

export function AskOrShare({ route, navigation }: any) {
  const [asked, setMode] = useState<'question' | 'link'>(route?.params?.mode === 'link' ? 'link' : 'question');
  const qOn = useFeature('questionPosts'); const lOn = useFeature('linkPosts');
  const both = qOn && lOn, mode = both || qOn === lOn ? asked : qOn ? 'question' : 'link';   // one of the two is switched off: the page is the other one
  const [text, setText] = useState(''); const [url, setUrl] = useState(''); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const on = mode === 'question' ? qOn : lOn;
  const post = () => { setBusy(true);
    call<any>('POST', mode === 'question' ? '/posts/question' : '/posts/link', mode === 'question' ? { text } : { text, url })
      .then(p => { show('Posted'); setTimeout(() => navigation.replace ? navigation.replace('PostDetail', { id: p.id }) : navigation.goBack(), 600); })
      .catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={mode === 'question' ? 'Ask a question' : 'Share a link'} sub={mode === 'question' ? 'Answers come in as comments — pin the best one' : 'People see the site name and open it outside LoopVib'} />
      {both ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
        <Chip label={$t("app.screens.AskOrShare.question", "Question")} active={mode === 'question'} onPress={() => setMode('question')} />
        <Chip label={$t("app.screens.AskOrShare.link", "Link")} active={mode === 'link'} onPress={() => setMode('link')} />
      </View> : null}
      {!on ? <Text style={T.small}>{mode === 'question' ? 'Question posts' : 'Link posts'} {$t("app.screens.AskOrShare.aren_t_switched_on_yet", "aren't switched on yet.")}</Text> : <>
        {mode === 'link' ? <Field label={$t("app.screens.AskOrShare.link_https", "Link (https://…)")} value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={500} /> : null}
        {mode === 'link' ? <LinkCard url={url} /> : null}
        <Field label={mode === 'question' ? 'Your question' : 'Say something about it'} value={text} onChangeText={setText} multiline maxLength={2200} />
        <Btn style={{ marginTop: 12 }} title={$t("app.screens.AskOrShare.post", "Post")} disabled={busy || !text.trim() || (mode === 'link' && !url.startsWith('https://'))} onPress={post} />
      </>}
    </Screen>{toast}</View>
  );
}
