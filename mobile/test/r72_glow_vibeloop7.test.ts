// R72 Glow motions wired by vibeloop7: each key stays literally on its screen (OFF by default via the admin switch; Mo renders still when OFF).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const W: Record<string, string[]> = {
  'src/chat/screens/Parity.tsx': ['create_make_timer_count_ring'],
  'src/screens/Hub.tsx': ['kiosk_shop_paid_files_stock_low_pulse'],
  'src/screens/LiveLane.tsx': ['glow_live_live_reminder_bell'],
  'src/components/BlinkStickers.tsx': ['blinks_stories_mention_sticker_wiggle', 'blinks_stories_quiz_sticker_reveal', 'blinks_stories_slider_sticker_fill', 'blinks_stories_question_sticker_flip', 'blinks_stories_link_sticker_lift'],
  'src/screens/Social.tsx': ['blinks_stories_reaction_float_up', 'blinks_stories_hold_to_pause_dim'],
  'src/screens/Studio.tsx': ['create_make_aspect_ratio_morph', 'create_make_location_pin_drop', 'create_make_audience_switch_slide'],
  'src/screens/Discover.tsx': ['glow_feed_feed_filter_chip_slide', 'glow_feed_image_blur_up', 'glow_feed_seen_all_caught_up'],
  'src/components/MediaEditor.tsx': ['create_make_crop_grid_fade'],
  'src/components/MediaTray.tsx': ['create_make_multi_select_number_pop'],
  'src/screens/Create.tsx': ['flicks_video_undo_rewind', 'flicks_video_split_clip_cut'],
};
for (const [f, keys] of Object.entries(W)) test(`R72 Glow keys on ${f}`, () => {
  const s = __RFS(new URL('../' + f, import.meta.url), 'utf8');
  for (const k of keys) assert.match(s, new RegExp(`<Mo motionKey="glow\\.r72_${k}"`), k);
});
