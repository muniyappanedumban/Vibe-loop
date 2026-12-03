# Motion and graphics master list (both designs)

Owner, 29 Nov 2026: all motions and graphics asked for earlier go into Stage and Aura, none forgotten, none twice.

| Set | Count |
|---|---|
| Approved catalogue | 266 |
| Hush, to reach 100 | 21 |
| Starting pages | 19 (+ 1 reused) |
| Sign-in and account steps | 18 (+ 2 reused) |
| **App and admin motions** | **324** (Glow 110, Hush 100, shared 96, admin 18) |
| Ads Manager looks (10 palettes x 10 patterns, web) | 100 |
| **Total** | **424** |

206 keys are named in code on unmerged branches, 118 are to build, 0 are on develop. Named in code does not mean checked on a phone.

Reused instead of built twice: `both.signin_code_digits` = `both.sign_in_otp_boxes`, `both.signin_lock_open` = `both.otp_success`, `both.splash_logo_draw` = `both.launch_logo`. `both.help_search_help` and `both.help_search_public` are the same motion in two places (app, public site).

## Rules
- One key, one switch, one code path: `useMotion('<key>')`. A design changes how a motion looks, never adds a second one.
- Admin: master, area and single switches, uploads. Off, Reduce Motion or (heavy ones) Data Saver = the still end state.
- New keys enter the catalogue file first (vibeloop3), then the screens use them.
- Real phone graphics replace emoji stand-ins; no cartoon faces or floating emoji (owner rejected that look). The app logo stays as it is.
- No decoration on report, block, SOS and payment confirmation beyond a clear status.

## How each design draws a family
| Family | Stage | Aura |
|---|---|---|
| Enter, rise, slide, fan | from depth, card scales 0.96 to 1, 220 ms | drifts up 12 px with a fade, 280 ms |
| Press, pop, bounce | one firm settle | one soft settle |
| Sweep, shine, shimmer | hard light edge across the card | soft light across the glass |
| Ring, ripple, pulse | solid accent ring | blurred halo (flat translucent ring without blur) |
| Draw, tick, stamp | solid line | line with gradient |
| Count, timer, progress | large digits roll | thin bar or ring fills |
| Error | one short shake, red edge | one short shake, red edge |

## All keys

### App shell (18)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.launch_logo` | Launch logo | Logo strokes draw in | on a branch |
| `both.glow_hush_switch` | Glow↔Hush switch | Pill morphs, theme cross-fades | on a branch |
| `both.bottom_tabs` | Bottom tabs | Active icon bounces once | on a branch |
| `both.tab_change` | Tab change | Screens slide sideways | on a branch |
| `both.pull_to_refresh` | Pull to refresh | Brand ring loops | on a branch |
| `both.loading_lists` | Loading lists | Skeleton shimmer | on a branch |
| `both.offline_banner` | Offline banner | Drops down / lifts away | on a branch |
| `both.back_online` | Back online | Green tick flash | on a branch |
| `both.toasts` | Toasts | Rise and fade | on a branch |
| `both.error_card` | Error card | Gentle wobble | on a branch |
| `both.empty_states` | Empty states | Illustration floats | on a branch |
| `both.maintenance_screen` | Maintenance screen | Tools icon sways | on a branch |
| `both.update_required` | Update required | Arrow nudges up | on a branch |
| `both.account_switcher` | Account switcher | Avatars fan out | on a branch |
| `both.sign_in_otp_boxes` | Sign-in OTP boxes | Digits pop in | on a branch |
| `both.otp_success` | OTP success | Lock opens | on a branch |
| `both.theme_toggle` | Theme toggle | Sun/moon rotate swap | on a branch |
| `both.search_bar_focus` | Search bar focus | Field widens | on a branch |

### Glow feed (19)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.feed_cards` | Feed cards | Fade up in order | on a branch |
| `glow.like` | Like | Heart bursts | on a branch |
| `glow.double_tap_photo` | Double-tap photo | Big heart pops | on a branch |
| `glow.unlike` | Unlike | Heart shrinks | on a branch |
| `glow.save_post` | Save post | Bookmark fills from bottom | on a branch |
| `glow.share_sheet` | Share sheet | Springs up | to build |
| `glow.share_sent` | Share sent | Paper plane flies off | on a branch |
| `glow.carousel_dots` | Carousel dots | Active dot stretches | on a branch |
| `glow.carousel_swipe` | Carousel swipe | Slight parallax | on a branch |
| `glow.caption_more` | Caption more | Text unfolds | on a branch |
| `glow.hashtag_tap` | Hashtag tap | Chip glows | on a branch |
| `glow.mention_tap` | Mention tap | Underline sweeps | on a branch |
| `glow.poll_vote` | Poll vote | Bars fill to result | on a branch |
| `glow.poll_winner` | Poll winner | Crown drops on | on a branch |
| `glow.new_posts_pill` | New posts pill | Slides down with count | on a branch |
| `glow.scroll_to_top` | Scroll to top | Rocket lifts | on a branch |
| `glow.post_menu` | Post menu | Items cascade | on a branch |
| `glow.hide_post` | Hide post | Card collapses | on a branch |
| `glow.not_interested` | Not interested | Card tilts away | on a branch |

### Blinks (stories) (15)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.unseen_ring` | Unseen ring | Gradient rotates | on a branch |
| `glow.seen_ring` | Seen ring | Fades to grey | on a branch |
| `glow.open_blink` | Open Blink | Zooms from the ring | on a branch |
| `glow.progress_bars` | Progress bars | Fill smoothly | on a branch |
| `glow.next_blink` | Next Blink | Cube turn | on a branch |
| `glow.close_blink` | Close Blink | Shrinks back to ring | on a branch |
| `glow.reply_bar` | Reply bar | Slides up on focus | on a branch |
| `glow.quick_reactions` | Quick reactions | Emoji float up | on a branch |
| `glow.close_friends_tag` | Close friends tag | Green glow pulse | on a branch |
| `glow.blink_sticker` | Blink sticker | Wiggles once | on a branch |
| `glow.blink_poll` | Blink poll | Options slide in | on a branch |
| `glow.blink_countdown` | Blink countdown | Digits flip | on a branch |
| `glow.add_blink` | Add Blink | Plus spins into camera | on a branch |
| `glow.blink_posted` | Blink posted | Ring draws around avatar | on a branch |
| `glow.viewers_list` | Viewers list | Avatars stack in | on a branch |

### Flicks (video) (11)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.swipe_next` | Swipe next | Vertical slide with depth | to build |
| `glow.sound_tag` | Sound tag | Equaliser bars | on a branch |
| `glow.mute_toggle` | Mute toggle | Speaker waves fade | on a branch |
| `glow.pause` | Pause | Play icon pops | on a branch |
| `glow.scrub` | Scrub | Thumb grows | on a branch |
| `glow.like_on_flick` | Like on Flick | Hearts stream up | on a branch |
| `glow.remix_button` | Remix button | Two circles merge | to build |
| `glow.follow_from_flick` | Follow from Flick | Plus turns to tick | on a branch |
| `glow.captions` | Captions | Words highlight as spoken | on a branch |
| `glow.loading_flick` | Loading Flick | Ring around thumbnail | on a branch |
| `glow.duet_split` | Duet split | Panels slide apart | to build |

### Create & Make (12)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.make_button` | Make button | Soft pulse | on a branch |
| `glow.create_menu` | Create menu | Options fan out | on a branch |
| `glow.camera_shutter` | Camera shutter | Iris closes | to build |
| `glow.filter_swipe` | Filter swipe | Edge wipe between filters | to build |
| `glow.lens_pick` | Lens pick | Lens bounces into slot | on a branch |
| `glow.trim_handles` | Trim handles | Handles snap | on a branch |
| `glow.text_tool` | Text tool | Cursor blinks with colour | to build |
| `glow.sticker_drop` | Sticker drop | Sticker pops and settles | to build |
| `glow.upload_progress` | Upload progress | Ring fills | on a branch |
| `glow.publish` | Publish | Confetti burst | on a branch |
| `glow.draft_saved` | Draft saved | Cloud tick | on a branch |
| `glow.schedule_post` | Schedule post | Clock hands spin to time | on a branch |

### Profile & creator (14)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.cover_photo` | Cover photo | Parallax on scroll | on a branch |
| `glow.avatar_tap` | Avatar tap | Ring ripple | on a branch |
| `glow.stats` | Stats | Numbers count up | on a branch |
| `glow.follow_button` | Follow button | Morphs to tick | on a branch |
| `glow.grid_load` | Grid load | Tiles pop in sequence | on a branch |
| `glow.pinned_post` | Pinned post | Pin drops in | on a branch |
| `glow.creator_passport` | Creator Passport | Card flips in | on a branch |
| `glow.passport_qr` | Passport QR | Corners trace | on a branch |
| `glow.edit_profile_save` | Edit profile save | Button fills then tick | on a branch |
| `glow.verified_badge` | Verified badge | Shine sweep | on a branch |
| `glow.milestone` | Milestone | Trophy rises | on a branch |
| `glow.earnings` | Earnings | Coin flips | on a branch |
| `glow.tip_received` | Tip received | Coins rain briefly | on a branch |
| `glow.shop_item` | Shop item | Price tag swings | on a branch |

### Discover & search (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.search_results` | Search results | Fade up in order | on a branch |
| `glow.trending_tag` | Trending tag | Flame flickers | on a branch |
| `glow.interest_chips` | Interest chips | Bounce when picked | on a branch |
| `glow.explore_grid` | Explore grid | Mosaic fades | on a branch |
| `glow.no_results` | No results | Magnifier sweeps | on a branch |
| `glow.recent_searches` | Recent searches | Slide out on clear | on a branch |
| `glow.nearby` | Nearby | Map pin drops | on a branch |
| `glow.live_badge_discover` | Live badge | Red dot pulses | on a branch |

### Ads & business (Glow only) (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.sponsored_label` | Sponsored label | Quiet fade-in | on a branch |
| `glow.ad_card_cta` | Ad card CTA | Arrow nudges | on a branch |
| `glow.ads_manager_kpis` | Ads Manager KPIs | Count up | on a branch |
| `glow.budget_slider` | Budget slider | Fill follows thumb | to build |
| `glow.campaign_live` | Campaign live | Status dot pulses | on a branch |
| `glow.lead_arrives` | Lead arrives | Inbox tray bounces | to build |
| `glow.wallet_top_up` | Wallet top-up | Coins drop into wallet | on a branch |
| `glow.pay_with_upi` | Pay with UPI | QR corners trace | to build |

### Hush chats (10)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.chats_list` | Chats list | New row slides in | on a branch |
| `hush.unread_badge` | Unread badge | Count pops | on a branch |
| `hush.pin_chat` | Pin chat | Pin twists in | on a branch |
| `hush.archive` | Archive | Row slides into box | on a branch |
| `hush.mute` | Mute | Bell swings and stops | on a branch |
| `hush.swipe_actions` | Swipe actions | Icons scale with swipe | on a branch |
| `hush.chat_open` | Chat open | Avatar grows into header | on a branch |
| `hush.search_chats` | Search chats | Results fade | on a branch |
| `hush.folders_tabs` | Folders tabs | Underline glides | on a branch |
| `hush.requests` | Requests | Envelope opens | on a branch |

### Hush messages (17)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.send_message` | Send message | Bubble pops from composer | on a branch |
| `hush.typing` | Typing | Three dots bounce | on a branch |
| `hush.delivered_read` | Delivered→read | Tick morphs | on a branch |
| `hush.reply_swipe` | Reply swipe | Arrow follows finger | on a branch |
| `hush.quoted_reply` | Quoted reply | Highlight flashes | on a branch |
| `hush.edit_message` | Edit message | Pencil scribble | on a branch |
| `hush.delete_for_all` | Delete for all | Bubble dissolves | on a branch |
| `hush.star_message` | Star message | Star twinkles | on a branch |
| `hush.forward` | Forward | Arrow loops | on a branch |
| `hush.long_press_menu` | Long-press menu | Blurs background | on a branch |
| `hush.reactions` | Reactions | BubbleMoji pops | on a branch |
| `hush.link_preview` | Link preview | Card unfolds | to build |
| `hush.location_message` | Location message | Pin bounces | on a branch |
| `hush.contact_card` | Contact card | Card slides | on a branch |
| `hush.poll_in_chat` | Poll in chat | Bars fill | on a branch |
| `hush.send_later` | Send later | Clock spins once | on a branch |
| `hush.scroll_to_bottom` | Scroll to bottom | Arrow bounces with count | on a branch |

### Hush media & private (12)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.voice_record` | Voice record | Mic pulses | on a branch |
| `hush.voice_playback` | Voice playback | Waveform moves | on a branch |
| `hush.photo_send` | Photo send | Thumbnail rises | on a branch |
| `hush.view_once` | View once | Blur lifts | on a branch |
| `hush.zap_open` | Zap open | Countdown ring | on a branch |
| `hush.mystery_drop` | Mystery Drop | Shake then reveal | on a branch |
| `hush.together_timer` | Together Timer | Ring ticks down | on a branch |
| `hush.decision_tap` | Decision Tap | Yes/No split bar | on a branch |
| `hush.file_upload` | File upload | Paper fills | on a branch |
| `hush.gallery_picker` | Gallery picker | Checks pop | to build |
| `hush.id_card` | ID Card | Card slides from wallet | on a branch |
| `hush.scanner` | Scanner | Scan line sweeps | on a branch |

### Hush calls (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.incoming_call` | Incoming call | Ripples | on a branch |
| `hush.ringing_out` | Ringing out | Dots orbit | on a branch |
| `hush.connected` | Connected | Timer fades in | on a branch |
| `hush.mute_in_call` | Mute in call | Slash draws | on a branch |
| `hush.camera_flip` | Camera flip | Card flip | on a branch |
| `hush.raise_hand` | Raise hand | Hand waves | on a branch |
| `hush.call_ended` | Call ended | Button shrinks to dot | on a branch |
| `hush.call_log` | Call log | Rows slide | on a branch |

### Squad, Moods, Hoods (10)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.moods_ring` | Moods ring | Fills for unseen | on a branch |
| `hush.post_a_mood` | Post a Mood | Ring draws | on a branch |
| `hush.squad_list` | Squad list | Avatars cascade | on a branch |
| `hush.friend_request` | Friend request | Two hands meet | on a branch |
| `hush.accept` | Accept | Cards merge | on a branch |
| `hush.hoods_groups` | Hoods (groups) | Houses rise | on a branch |
| `hush.join_group` | Join group | Door opens | on a branch |
| `hush.group_slow_mode` | Group slow mode | Hourglass flips | to build |
| `hush.channels` | Channels | Megaphone pulse | on a branch |
| `hush.community_event` | Community event | Calendar page turns | to build |

### Hush safety & privacy (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.encrypted_lock` | Encrypted lock | Shimmers once | on a branch |
| `hush.key_changed` | Key changed | Key turns | on a branch |
| `hush.privacy_split` | Privacy split | Toggle glides | on a branch |
| `hush.block_confirm` | Block confirm | Shield closes | on a branch |
| `hush.report_sent` | Report sent | Check stamps | on a branch |
| `hush.safe_arrival` | Safe Arrival | Path traces home | on a branch |
| `hush.chat_lock` | Chat lock | Padlock clicks | on a branch |
| `hush.screen_hidden` | Screen hidden | Eye closes | on a branch |

### Money & payments (10)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.checkout_open` | Checkout open | Sheet rises | to build |
| `both.paying` | Paying | Spinner in rupee ring | on a branch |
| `both.payment_confirmed` | Payment confirmed | ₹ tick stamps | on a branch |
| `both.payment_failed` | Payment failed | Card shakes | on a branch |
| `both.receipt` | Receipt | Paper prints down | on a branch |
| `both.refund_status` | Refund status | Steps light up | on a branch |
| `both.credits_balance` | Credits balance | Count up | to build |
| `both.quote_expiry` | Quote expiry | Ring counts down | to build |
| `both.subscription_badge` | Subscription badge | Glint | on a branch |
| `both.payout_sent` | Payout sent | Bank arrow sweeps | on a branch |

### Help & settings (10)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.help_search_help` | Help search | Typing dots | on a branch |
| `both.faq_expand` | FAQ expand | Chevron rotates | on a branch |
| `both.ticket_sent` | Ticket sent | Envelope flies | on a branch |
| `both.support_hours` | Support hours | Clock face ticks | on a branch |
| `both.notifications_toggle` | Notifications toggle | Bell rings | on a branch |
| `both.data_saver` | Data saver | Leaf grows | to build |
| `both.storage_cleanup` | Storage cleanup | Bars shrink | to build |
| `both.appearance` | Appearance | Swatches flip | to build |
| `both.wallpaper_pick` | Wallpaper pick | Preview slides | to build |
| `both.keyboard_look` | Keyboard look | Keys tap | to build |

### Admin-uploaded graphics (10)
| Key | Place | Motion | State |
|---|---|---|---|
| `admin.splash_art` | Splash art | Fades in behind logo | to build |
| `admin.onboarding_slides` | Onboarding slides | Slide with each step | on a branch |
| `admin.festival_header` | Festival header | Seasonal overlay floats | on a branch |
| `admin.festival_blink_ring` | Festival Blink ring | Themed ring rotates | to build |
| `admin.badge_artwork` | Badge artwork | Shines once | on a branch |
| `admin.empty_state_art` | Empty-state art | Floats | on a branch |
| `admin.chat_wallpapers` | Chat wallpapers | Subtle parallax | to build |
| `admin.card_frames` | Card frames | Frame draws around card | to build |
| `admin.confetti_shapes` | Confetti shapes | Custom confetti | on a branch |
| `admin.milestone_art` | Milestone art | Rises with trophy | on a branch |

### Glow Live (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.go_live_countdown` | Go-live countdown | 3-2-1 rings collapse | to build |
| `glow.live_badge_glow` | LIVE badge | Badge breathes | on a branch |
| `glow.viewer_count` | Viewer count | Digits roll | to build |
| `glow.gift_sent` | Gift sent | Gift box bursts | on a branch |
| `glow.live_comments` | Live comments | Comments drift up | on a branch |
| `glow.pinned_comment` | Pinned comment | Pin snaps on | to build |
| `glow.host_joins_guest` | Host joins guest | Split screen opens | to build |
| `glow.end_of_live_summary` | End-of-live summary | Stats tiles pop | on a branch |

### Kiosk shop & paid files (6)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.add_to_cart` | Add to cart | Item drops into bag | on a branch |
| `glow.cart_badge` | Cart badge | Count bounces | on a branch |
| `glow.buy_unlock` | Buy unlock | Padlock opens | on a branch |
| `glow.file_download` | File download | Arrow fills down | on a branch |
| `glow.order_status` | Order status | Steps light up | on a branch |
| `glow.price_change` | Price change | Old price strikes through | on a branch |

### Loops & LifeReel (6)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.loop_progress` | Loop progress | Path fills | on a branch |
| `glow.release_notes` | Release notes | Cards fan out | on a branch |
| `glow.experiment_result` | Experiment result | Bars rise | on a branch |
| `glow.lifereel_intro` | LifeReel intro | Year counts up | on a branch |
| `glow.lifereel_chapters` | LifeReel chapters | Pages turn | on a branch |
| `glow.lifereel_share` | LifeReel share | Card flies out | on a branch |

### Notifications screen (4)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.new_notice` | New notice | Slides in from the top | on a branch |
| `both.grouped_stack` | Grouped stack | Cards stack and expand | on a branch |
| `both.mark_all_read` | Mark all read | Sweep across the list | on a branch |
| `both.notice_action_done` | Notice action done | Tick stamps | on a branch |

### Orbit location sharing (4)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.live_pin` | Live pin | Pin pulses with rings | on a branch |
| `hush.share_timer` | Share timer | Ring counts down | on a branch |
| `hush.friend_arrives` | Friend arrives | Pins meet | on a branch |
| `hush.stop_sharing` | Stop sharing | Pin fades out | on a branch |

### Moments & magic filters (6)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.capture` | Capture | Shutter flash | to build |
| `hush.magic_filter_swipe` | Magic filter swipe | Colour wipe | to build |
| `hush.moment_sent` | Moment sent | Card zips away | to build |
| `hush.moment_opened` | Moment opened | Blur lifts | to build |
| `hush.moment_reply` | Moment reply | Bubble pops | to build |
| `hush.expiry` | Expiry | Card fades with clock | to build |

### Towns & Hoods events (4)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.rsvp` | RSVP | Ticket stamps | to build |
| `hush.event_countdown` | Event countdown | Digits flip | to build |
| `hush.vote_results` | Vote results | Bars race | to build |
| `hush.event_reminder` | Event reminder | Bell swings | to build |

### Vibe Work (jobs, meetings, leads) (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.apply_sent` | Apply sent | Paper plane flies | to build |
| `both.interview_booked` | Interview booked | Calendar ticks | to build |
| `both.new_lead` | New lead | Inbox bounces | on a branch |
| `both.lead_to_group` | Lead to group | Avatar joins circle | to build |
| `both.excel_pdf_export_done` | Excel/PDF export done | File stamps | to build |
| `both.meeting_link` | Meeting link | Link pulses | to build |
| `both.job_post_live` | Job post live | Badge shines | to build |
| `both.verified_company` | Verified company | Seal draws | to build |

### Saathi help assistant (3)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.thinking` | Thinking | Dots orbit | to build |
| `both.answer_reveal` | Answer reveal | Lines fade up | to build |
| `both.hand_off_to_a_person` | Hand-off to a person | Two avatars merge | to build |

### Brand Drops & promotions (3)
| Key | Place | Motion | State |
|---|---|---|---|
| `glow.drop_countdown` | Drop countdown | Ring ticks | to build |
| `glow.drop_reveal` | Drop reveal | Curtain lifts | to build |
| `glow.promo_banner` | Promo banner | Shine sweep | to build |

### Admin panel (web) (8)
| Key | Place | Motion | State |
|---|---|---|---|
| `admin.dashboard_numbers` | Dashboard numbers | Count up | on a branch |
| `admin.save` | Save | Button fills then tick | on a branch |
| `admin.publish` | Publish | Stamp | on a branch |
| `admin.preview_frame` | Preview frame | Phone frame zooms | on a branch |
| `admin.approval_queue` | Approval queue | Rows slide in | on a branch |
| `admin.rollback` | Rollback | Arrow loops back | on a branch |
| `admin.error_field` | Error field | Field shakes | on a branch |
| `admin.upload_artwork` | Upload artwork | Ring fills | on a branch |

### Public website & Ads Manager web (6)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.hero` | Hero | Phones float in | to build |
| `both.campaign_wizard_steps` | Campaign wizard steps | Steps light up | to build |
| `both.upi_qr` | UPI QR | Corners trace | to build |
| `both.plan_cards` | Plan cards | Cards lift on hover | to build |
| `both.sign_in` | Sign in | Lock opens | to build |
| `both.help_search_public` | Help search | Typing dots | to build |

### Hush (new) (21)
| Key | Place | Motion | State |
|---|---|---|---|
| `hush.call_quality` | Call quality | Signal bars settle | to build |
| `hush.screen_share` | Screen share | Frame draws open | to build |
| `hush.call_hold` | Call on hold | Ring breathes slowly | to build |
| `hush.add_to_call` | Add people to a call | Faces fan out | to build |
| `hush.voice_video_switch` | Voice to video | Card turns over | to build |
| `hush.backup_progress` | Chat backup running | Vault fills up | to build |
| `hush.backup_done` | Chat backup done | Seal stamps | to build |
| `hush.backup_partial` | Backup incomplete | Card wobbles once | to build |
| `hush.peek_preview` | Quiet preview | Blur lifts | to build |
| `hush.message_info` | Message details | Panel unfolds | to build |
| `hush.timer_set` | Disappearing timer set | Clock hand turns | to build |
| `hush.online_dot` | Friend comes online | Dot glows | to build |
| `hush.wallpaper_change` | Chat wallpaper | Colour wipes across | to build |
| `hush.draft_restored` | Draft restored | Cursor blinks back | to build |
| `hush.pinned_bar` | Pinned message bar | Drops in | to build |
| `hush.mention_jump` | Jump to mention | Highlight sweeps | to build |
| `hush.album_open` | Photo album | Tiles pop in order | to build |
| `hush.voice_speed` | Voice note speed | Numbers flip | to build |
| `hush.device_linked` | New device linked | Two phones meet | to build |
| `hush.invite_qr` | Group invite code | Scan line moves | to build |
| `hush.squad_streak` | Squad streak | Flame flickers | to build |

### Starting pages (new) (19)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.splash_aura` | Start: logo aura | Light breathes | to build |
| `both.splash_loops_join` | Start: two loops join | Loops slide together | to build |
| `both.splash_letters` | Start: name letters | Letters rise one by one | to build |
| `both.splash_ripple` | Start: Hush ripple | Rings spread | to build |
| `both.splash_beads` | Start: loading beads | Beads bounce | to build |
| `both.splash_credit` | Start: Dendo line | Rises softly | to build |
| `both.intro_tiles_fan` | Glow intro: photos | Photos fan out | to build |
| `both.intro_lens_sweep` | Glow intro: lens | Light sweeps across | to build |
| `both.intro_spark_twinkle` | Glow intro: spark | Spark twinkles | to build |
| `both.intro_title_wipe` | Intro titles | Title wipes in | to build |
| `both.intro_text_rise` | Intro text | Text rises | to build |
| `both.intro_bubbles` | Hush intro: chat | Bubbles talk | to build |
| `both.intro_voice_wave` | Hush intro: voice | Wave moves | to build |
| `both.intro_typing` | Hush intro: typing | Dots hop | to build |
| `both.intro_lock` | Hush intro: privacy | Lock clicks | to build |
| `both.intro_language_cards` | India intro: languages | Cards flip in | to build |
| `both.intro_orbit` | India intro: people | Friends orbit | to build |
| `both.intro_page_dots` | Page dots | Dot stretches | to build |
| `both.intro_next` | Next button | Soft pulse | to build |

### Sign-in (new) (18)
| Key | Place | Motion | State |
|---|---|---|---|
| `both.signin_bg` | Sign-in background | Background moves slowly | to build |
| `both.signin_floats` | Sign-in shapes | Shapes drift (was floating emojis) | to build |
| `both.signin_mark_glint` | Sign-in logo | Light glint on the existing logo (was blinking eyes) | to build |
| `both.signin_title_rise` | Sign-in title | Title rises | to build |
| `both.signin_tabs_slide` | Phone / email / @ID | Selected tab slides | to build |
| `both.signin_fields_rise` | Fields | Fields rise in | to build |
| `both.signin_box_glow` | Field in use | Box glows | to build |
| `both.signin_flag_wave` | +91 | Flag waves once | to build |
| `both.signin_cursor` | Field in use | Cursor blinks | to build |
| `both.signin_button_shine` | Main button | Light sweeps | to build |
| `both.signin_button_press` | Main button | Presses in | to build |
| `both.signin_send_code` | Code sent | Plane flies | to build |
| `both.signin_error_shake` | Error | Box shakes once | to build |
| `both.signin_progress_fill` | Steps 1 to 4 | Bar fills | to build |
| `both.signin_date_wheel` | Date of birth | Wheel turns | to build |
| `both.signin_id_card_tilt` | Claim ID | Card tilts | to build |
| `both.signin_tick_draw` | ID free | Tick draws | to build |
| `both.signin_approve_radar` | Other phone | Radar sweeps | to build |
