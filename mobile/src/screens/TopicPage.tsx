// R187: a hashtag's page (features.topicPages, OFF): GET /topics/{tag}, newest posts the viewer may see, "Load more" by the server's cursor.
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Chip, LoadState, Row } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { searchLook } from '../lib/searchSkyline';

const K = 'app.screens.TopicPage.';
type Page = { topic: string; items: any[]; next: string | null };

export function TopicPage({ navigation, route }: any) {
  const sk = searchLook(useSkyline('glow'));   // R190 Skyline (OFF = today's look)
  const on = useConfig(s => (s.cfg.features as any).topicPages === true);
  const tag = String(route?.params?.tag ?? '').replace(/^#/, '').slice(0, 60);
  const [items, setItems] = useState<any[]>([]); const [next, setNext] = useState<string | null>(null);
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const shown = useRef('');      // the tag on screen now: an answer for any other tag (asked earlier) is dropped
  const load = (cursor: string | null) => { if (!on || !tag || (cursor && busy)) return; const asked = tag; setBusy(true); setErr('');
    call<Page>('GET', `/topics/${encodeURIComponent(asked)}${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`)
      .then(p => { if (shown.current !== asked) return;
        setItems(xs => { const had = new Set(cursor ? xs.map(x => x.id) : []); return [...(cursor ? xs : []), ...p.items.filter(x => !had.has(x.id))]; }); setNext(p.next); })
      .catch(e => { if (shown.current === asked) setErr(e.message); }).finally(() => { if (shown.current === asked) setBusy(false); }); };
  useEffect(() => { shown.current = tag; setItems([]); setNext(null); setBusy(false); load(null); return () => { shown.current = ''; }; }, [tag, on]);
  if (!on) return <Screen><Header title={`#${tag}`} /><OffNote text={$t(K + 'off', 'Not available yet.')} of={['topicPages']} /></Screen>;
  return (
    <Screen>
      <Header title={`#${tag}`} />
      {err ? <LoadState err={err} onRetry={() => load(null)} /> : null}
      {!busy && !err && !items.length ? <Card style={sk ? sk.card : undefined}><Text style={T.body}>{$t(K + 'none', 'No posts with this tag yet.')}</Text></Card> : null}
      {items.map(x => <Row key={x.id} title={String(x.text ?? '').slice(0, 80) || $t(K + 'post', 'Post')} sub={x.author?.handle ?? x.handle}
        onPress={() => navigation.navigate('PostDetail', { id: x.id })} />)}
      {next ? <Chip label={busy ? $t(K + 'loading', 'Loading…') : $t(K + 'more', 'Load more')} onPress={() => load(next)} /> : null}
    </Screen>
  );
}
