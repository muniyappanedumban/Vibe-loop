// "May others use my post?" (backend/app/content_licence.py, features.contentLicensing, OFF). The choices and their words are staff's (admin); a post keeps the words its author picked.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, Chip } from './UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';

type Term = { term: string; name: string; text: string };
const K = 'app.components.PostTerms.';
const useOn = () => useConfig(s => (s.cfg.features as any).contentLicensing === true);
/** For the author, on Edit post: saved at once. */
export function PostTermsPick({ postId, say }: { postId: string; say: (m: string, kind?: 'err') => void }) {
  const on = useOn(); const now = useGet<Term>(on ? `/posts/${encodeURIComponent(postId)}/licence` : null); const list = useGet<{ id: string; name: string; text: string }[]>(on ? '/licence-terms' : null); const [busy, setBusy] = useState(false);
  if (!on || !now.d || !list.d?.length) return null;
  const pick = async (term: string) => { if (busy) return; setBusy(true); try { now.setD(await call<Term>('PUT', `/posts/${encodeURIComponent(postId)}/licence`, { term })); say($t(K + 'saved', 'Saved')); } catch (e: any) { say(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'title', 'May others use this post?')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.sm }}>{list.d.map(x => <Chip key={x.id} label={x.name} active={now.d!.term === x.id} onPress={() => pick(x.id)} />)}</View>
    <Text style={T.small} accessibilityLiveRegion="polite">{now.d.text}</Text></Card>;
}
/** For everybody who sees the post: only when the author allows something. */
export function PostTermsLine({ postId }: { postId: string }) {
  const on = useOn(); const { d } = useGet<Term>(on && postId ? `/posts/${encodeURIComponent(postId)}/licence` : null);
  return !on || !d || d.term === 'all-rights' ? null : <Card style={{ marginTop: S.md }}><Text style={T.h3}>{d.name}</Text><Text style={T.small}>{d.text}</Text></Card>;
}
