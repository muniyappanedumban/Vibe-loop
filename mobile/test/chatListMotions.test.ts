// Hush chat list, search, new chat and chat room: motions that nothing played before; OFF until the admin, off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const KEYS = ['hush.decision_tap', 'hush.photo_send', 'hush.file_upload', 'hush.delete_for_all', 'hush.folders_tabs', 'hush.requests', 'hush.archive', 'hush.search_chats', 'hush.r72_hush_chats_contact_pick_chip', 'hush.r72_hush_chats_new_group_step_slide',
  'hush.long_press_menu', 'hush.forward', 'hush.edit_message', 'hush.quoted_reply', 'hush.send_later', 'hush.view_once', 'hush.contact_card',
  'hush.r72_hush_chats_chat_moved_to_top', 'hush.r72_hush_chats_muted_icon_settle',
  'hush.r72_hush_messages_date_chip_float', 'hush.r72_hush_messages_new_messages_divider', 'hush.voice_record', 'hush.wallpaper_change', 'hush.album_open', 'hush.draft_restored', 'hush.moment_opened', 'hush.moment_sent'];   // R72 slice 1 (vibeloop4)
test('each has one renderer in Chats.tsx and is OFF by default', () => {
  const s = at('../src/chat/screens/Chats.tsx'); assert.deepEqual([...s.matchAll(/<Ev [^>]*?motionKey="(hush\.\w+)"/g)].map(m => m[1]).sort(), [...KEYS].sort());
  for (const k of KEYS) { const on = { motion: { places: { [k]: true } } }; assert.equal(placeAllowed(ROWS[k], {}, k, false), false, k); assert.equal(placeAllowed(ROWS[k], on, k, false), true, k); assert.equal(placeAllowed(ROWS[k], on, k, true), false, k); }
});
