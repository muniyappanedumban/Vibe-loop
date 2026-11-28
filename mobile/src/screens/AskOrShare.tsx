// Compose a Question post (EM-13-008) or a Link post (EM-13-009). params { mode: 'question' | 'link' }
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Btn, Field, Chip, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useFeature } from '../lib/config';

export function AskOrShare({ route, navigation }: any) {
  const [mode, setMode] = useState<'question' | 'link'>(route?.params?.mode === 'link' ? 'link' : 'question');
  const qOn = useFeature('questionPosts'); const lOn = useFeature('linkPosts');
  const [text, setText] = useState(''); const [url, setUrl] = useState(''); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const on = mode === 'question' ? qOn : lOn;
  const post = () => { setBusy(true);
    call<any>('POST', mode === 'question' ? '/posts/question' : '/posts/link', mode === 'question' ? { text } : { text, url })
      .then(p => { show('Posted'); setTimeout(() => navigation.replace ? navigation.replace('PostDetail', { id: p.id }) : navigation.goBack(), 600); })
      .catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={mode === 'question' ? 'Ask a question' : 'Share a link'} sub={mode === 'question' ? 'Answers come in as comments — pin the best one' : 'People see the site name and open it outside VibeLoop'} />
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 10 }}>
        <Chip label="Question" active={mode === 'question'} onPress={() => setMode('question')} />
        <Chip label="Link" active={mode === 'link'} onPress={() => setMode('link')} />
      </View>
      {!on ? <Text style={T.small}>{mode === 'question' ? 'Question posts' : 'Link posts'} aren't switched on yet.</Text> : <>
        {mode === 'link' ? <Field label="Link (https://…)" value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={500} /> : null}
        <Field label={mode === 'question' ? 'Your question' : 'Say something about it'} value={text} onChangeText={setText} multiline maxLength={2200} />
        <Btn style={{ marginTop: 12 }} title="Post" disabled={busy || !text.trim() || (mode === 'link' && !url.startsWith('https://'))} onPress={post} />
      </>}
    </Screen>{toast}</View>
  );
}
