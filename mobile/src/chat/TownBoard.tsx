import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { CCard, CBtn, CInput, CToggle, ct, when } from './ui';
import { FieldRow } from '../components/FieldRow';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { call } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { S } from '../theme/tokens';
import { BannerPlace, useShopBanners } from '../shop/Banners';
import { paidAfter } from '../shop/bannerRules';
import { HoodProductCard, HoodShopBar, type HoodRules } from '../shop/HoodShop';
import { BoardPost, sortBoard, boardFull, canManageBoard, canRemoveComment } from '../lib/townBoard';

type Comment = { id: string; text: string; at: number; mine: boolean; user: { name: string } | null };

/** L1025/L1329 Tribe Board (features.townBoard, OFF): pinned announcements and notes. Owner and admins post, edit, pin and remove; members read and, when the Hood allows it, comment. */
export function TownBoardCard({ tid, role, show }: { tid: string; role: string | null; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).townBoard === true);
  const [data, setData] = useState<{ items: BoardPost[]; comments: boolean; official?: boolean; max: number; shop?: HoodRules } | null>(null);
  const [draft, setDraft] = useState(''); const [editing, setEditing] = useState<string | null>(null); const [editText, setEditText] = useState('');
  const [openC, setOpenC] = useState<string | null>(null); const [cs, setCs] = useState<Comment[]>([]); const [cText, setCText] = useState('');
  const load = () => call<any>('GET', `/towns/${tid}/board/posts`).then(setData).catch(e => show(e.message, true));
  useEffect(() => { if (on && role) load(); }, [on, tid, role]);
  const paid = useShopBanners('hood', { hood: tid }, useSwitch('shopHoods') && on && !!role && !!data?.shop?.open), after = paidAfter(paid.places[0], data?.items.length ?? 0);      // one paid post at most, after eight or more, and it says Sponsored
  if (!on || !role) return null;
  const admin = canManageBoard(role); const items = sortBoard(data?.items ?? []);
  const act = (p: Promise<any>) => p.then(load).catch(e => show(e.message, true));
  const loadC = (bid: string) => call<Comment[]>('GET', `/towns/${tid}/board/posts/${bid}/comments`).then(setCs).catch(e => show(e.message, true));
  return (
    <CCard style={{ marginBottom: S.md, backgroundColor: CC.sunSoft, borderColor: CC.sun }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}><ChatIcon name="board" size={18} color="#C98A00" /><Text style={ct.h3}>{$t('app.chat.TownBoard.title', 'Tribe Board')}</Text></View>
      {!items.length ? <Text style={ct.small}>{$t('app.chat.TownBoard.empty', 'Nothing on the board yet.')}</Text> : null}
      {items.map((b, i) => (
        <React.Fragment key={b.id}><View style={{ marginBottom: S.sm }}>
          {editing === b.id ? (
            <View style={{ gap: S.xs }}><CInput value={editText} onChangeText={setEditText} />
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t('app.chat.TownBoard.save', 'Save')} onPress={() => act(call('PATCH', `/towns/${tid}/board/posts/${b.id}`, { text: editText.trim() }).then(() => setEditing(null)))} /><CBtn small kind="ghost" title={$t('app.chat.TownBoard.cancel', 'Cancel')} onPress={() => setEditing(null)} /></View></View>
          ) : b.product && b.text === b.product.title && !b.pinned ? null : <Text style={{ fontWeight: '600', color: CC.ink }}>{b.pinned ? `${$t('app.chat.TownBoard.pinned', 'Pinned')} · ` : '• '}{b.text}</Text>}
          {b.product && editing !== b.id ? <HoodProductCard p={b.product} onTake={() => act(call('DELETE', `/towns/${tid}/board/products/${b.id}`))} /> : null}
          <Text style={ct.small}>{when(b.at)}{b.editedAt ? ` · ${$t('app.chat.TownBoard.edited', 'edited')}` : ''}</Text>
          <View style={{ flexDirection: 'row', gap: S.md, marginTop: 2 }}>
            {admin ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => act(call('PATCH', `/towns/${tid}/board/posts/${b.id}`, { pinned: !b.pinned }))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{b.pinned ? $t('app.chat.TownBoard.unpin', 'Unpin') : $t('app.chat.TownBoard.pin', 'Pin')}</Text></Pressable> : null}
            {admin ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => { setEditing(b.id); setEditText(b.text); }}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownBoard.edit', 'Edit')}</Text></Pressable> : null}
            {admin ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => act(call('DELETE', `/towns/${tid}/board/posts/${b.id}`))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownBoard.remove', 'Remove')}</Text></Pressable> : null}
            {data?.comments ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => { if (openC === b.id) { setOpenC(null); return; } setOpenC(b.id); setCs([]); loadC(b.id); }}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownBoard.comments', 'Comments ({n})').replace('{n}', String(b.comments))}</Text></Pressable> : null}
          </View>
          {openC === b.id ? (
            <View style={{ marginTop: S.xs, paddingLeft: S.md, gap: S.xs }}>
              {cs.map(c => (
                <View key={c.id} style={{ flexDirection: 'row', gap: S.sm }}><Text style={{ flex: 1, color: CC.ink }}><Text style={{ fontWeight: '700', color: CC.ink }}>{c.user?.name ?? ''} </Text>{c.text}</Text>
                  {canRemoveComment(role, c.mine) ? <Pressable hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t('app.chat.TownBoard.remove_comment', 'Remove comment')} onPress={() => call('DELETE', `/towns/${tid}/board/posts/${b.id}/comments/${c.id}`).then(() => { loadC(b.id); load(); }).catch(e => show(e.message, true))}><ChatIcon name="close" size={14} color={CC.inkSoft} /></Pressable> : null}</View>))}
              <FieldRow><View style={{ flex: 1 }}><CInput placeholder={$t('app.chat.TownBoard.comment_ph', 'Add a comment')} value={cText} onChangeText={setCText} /></View>
                <CBtn small title={$t('app.chat.TownBoard.send', 'Send')} disabled={!cText.trim()} onPress={() => cText.trim() && call('POST', `/towns/${tid}/board/posts/${b.id}/comments`, { text: cText.trim() }).then(() => { setCText(''); loadC(b.id); load(); }).catch(e => show(e.message, true))} /></FieldRow>
            </View>) : null}
        </View>{after === i + 1 ? <BannerPlace p={paid.places[0]} hide={paid.hide} /> : null}</React.Fragment>))}
      {admin && data && boardFull(items.length, data.max) ? <Text style={ct.small}>{$t('app.chat.TownBoard.full', 'The board is full. Remove a post to add another.')}</Text> : null}
      {admin && data && !boardFull(items.length, data.max) ? (
        <FieldRow style={{ gap: S.sm, marginTop: 6 }}><View style={{ flex: 1 }}><CInput placeholder={$t('app.chat.screens.People.post_an_announcement', 'Post an announcement')} value={draft} onChangeText={setDraft} /></View>
          <CBtn small title={$t('app.chat.screens.People.post', 'Post')} kind="ink" disabled={!draft.trim()} onPress={() => draft.trim() && act(call('POST', `/towns/${tid}/board/posts`, { text: draft.trim() }).then(() => setDraft('')))} /></FieldRow>) : null}
      {data ? <HoodShopBar tid={tid} rules={data.shop} admin={admin} full={boardFull(items.length, data.max)} on={items.flatMap(i => i.product?.id ?? [])} reload={load} show={show} /> : null}
      {admin && data ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm }}><Text style={ct.small}>{$t('app.chat.TownBoard.allow_comments', 'Members can comment')}</Text><CToggle label={$t('app.chat.TownBoard.allow_comments', 'Members can comment')} value={data.comments} onChange={(v: boolean) => act(call('PUT', `/towns/${tid}/board/settings`, { comments: v }))} /></View> : null}
      {admin && data ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm }}><Text style={ct.small}>{$t('app.chat.TownBoard.official', 'News from LoopVib')}</Text><CToggle label={$t('app.chat.TownBoard.official', 'News from LoopVib')} value={data.official !== false} onChange={(v: boolean) => act(call('PUT', `/towns/${tid}/board/settings`, { comments: data.comments, official: v }))} /></View> : null}
    </CCard>
  );
}
