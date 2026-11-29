"""What a data export takes from every table that points at a person. A table is in exactly one of three groups; one in none is left out and named in the
export's "incomplete" (tests/test_export_tables.py fails for it). Nothing the other person in a row wrote, and nothing that tells who they are where that
is not plainly known to both."""

# The row is the person's own. Columns that hold other people's words, ids or choices, or a staff member's, are in DROP.
OWN = set("""advertisers assets b10_countdowns b10_nod_areas b10_poll_questions b10_relay_links b10_relays b10_sunrise_notes b11_bucket_items b11_pin_saves b11_pins
b11_swap_optins b11_throwback_entries b11_truth_games b11_truth_guesses b12_deal_reports b12_deals b12_doodles b12_fit_ratings b12_fits b12_milestone_congrats
b12_milestones b12_note_saves b12_notes b12_pet_follows b12_pet_likes b12_pets b13_answers b13_guides b13_lang_profiles b13_needs b13_questions b13_signups
b14_night_owl b14_polls b14_shop_items b14_voice_notes b15_card_shares b15_countdowns b15_pay_cards b15_place_notes b16_lost_items b16_mood_weather
b16_night_questions b16_pack_lists b16_pack_templates b16_recipe_cards b16_recipe_keeps b16_workouts b17_anniv_mutes b17_help_contacts b17_plan_polls
b2_challenge_entries b2_duel_takes b2_duels b2_gratitude_notes b2_spotlights b2_streak_freezes b2_vibe_votes b3_goals b3_memories b3_pulse b3_pulse_reports b3_skills
b3_wish_claims b3_wishes b4_books b4_gems b4_meetups b4_mentor_notes b4_mentor_profiles b4_photo_entries b4_photo_votes b4_recipe_cooks b4_recipe_saves b4_recipes
b4_rsvps b5_canvases b5_mission_claims b5_missions b5_moodboards b5_poll_votes b5_polls b6_birthdays b6_checkins b6_dice b6_gifts b6_plans b6_rides b7_chores
b7_habit_checks b7_santas b7_trips b7_watch_items b8_away_notes b8_emergency_cards b8_jar_items b8_meeting_notes b9_budget_spends b9_budgets b9_confession_boxes
b9_confessions b9_pin_proposals b9_shelf_items b9_sprints b9_tz_entries capsules collections creator_monetization drafts echoes edges group_calls handle_changes
highlights hush_channel_reactions hush_channel_subs hush_channels insights lead_forms live_comments live_events loops message_receipts notices orbit_positions orders
pacts payouts post_reactions post_views privacy_requests qr_tokens reports reviews safe_arrivals sealed_devices sounds spam_flags spark_answers spark_views sparks
speakup_tickets status_views statuses store_claims store_products subscriptions tabs town_bans town_join_requests town_members towns txns upload_sessions""".split())

DROP = {k: set(v.split()) for k, v in {
    "advertisers": "review_note reviewed_by", "b10_countdowns": "subscribers", "b10_poll_questions": "votes", "b12_fits": "likes", "b12_doodles": "likes",
    "b12_notes": "upvotes", "b12_deals": "upvotes", "b13_answers": "upvotes", "b13_guides": "followers", "b13_questions": "best_answer_id",
    "b14_night_owl": "last_digest", "b14_polls": "votes result", "b14_shop_items": "bought_by", "b15_countdowns": "reactions",
    "b16_lost_items": "seen_by resolved resolution", "b16_pack_lists": "items", "b17_plan_polls": "ticks", "b2_challenge_entries": "votes", "b2_duel_takes": "backers",
    "b2_spotlights": "added_by reason", "b3_goals": "cheers", "b3_pulse": "reports", "b4_gems": "upvotes", "b5_canvases": "coauthors tiles", "b6_dice": "votes result",
    "b6_gifts": "pledges", "b6_plans": "rsvps", "b6_rides": "riders", "b7_chores": "rota turn last_by", "b7_santas": "joined pairs", "b7_trips": "days",
    "b7_watch_items": "votes ratings watched", "b8_jar_items": "text sender_id msg_at msg_id", "b8_meeting_notes": "items", "b9_confessions": "reactions",
    "b9_pin_proposals": "yes", "b9_shelf_items": "read_by", "b9_sprints": "members quit", "b11_bucket_items": "metoo", "creator_monetization": "note reviewed_by",
    "b8_emergency_cards": "shared_with", "capsules": "audience", "group_calls": "participants", "hush_channels": "subscribers", "live_events": "room audience",
    "loops": "drafts members notes dna invite", "notices": "title body params", "pacts": "items", "payouts": "reviewed_by", "safe_arrivals": "watchers",
    "spark_answers": "cheers", "sparks": "poll", "speakup_tickets": "history evidence", "statuses": "audience audience_ids hide_ids", "tabs": "split settled",
    "town_bans": "by reason", "towns": "invite_code", "txns": "from_name", "spam_flags": "detail"}.items()}

# Two people in one row: for each side's column, what that side may have. A side that is missing gets nothing, not even that the row exists.
TWO = {t: {side: cols.split() for side, cols in v.items()} for t, v in {
    "b10_compliment_cards": {"from_id": "template message"}, "b10_nods": {"from_id": "area_key"}, "b11_shoutouts": {"from_id": "note"}, "b11_swap_pairs": {},
    "b13_lang_requests": {"from_id": "message"}, "b14_group_roles": {"user_id": "conv_id label"}, "b15_appreciations": {"from_id": "conv_id week text"},
    "b15_wake_calls": {"from_id": "due_at note", "to_id": "due_at status on_time woke_at"}, "b16_workout_nudges": {"from_id": "conv_id"},
    "b17_silent_checks": {"asker_id": "", "target_id": "answer note"}, "b3_questions": {"owner_id": "answer", "asker_id": "text"}, "b3_swaps": {"from_id": "message"},
    "b4_mentorships": {"mentee_id": "topic note"}, "b5_office_slots": {"creator_id": "starts_at minutes status", "booked_by": "starts_at minutes topic status"},
    "b5_thanks": {"author_id": "text"}, "b7_habits": {"owner_id": "title status"}, "b7_lends": {"lender_id": "item due_at returned", "borrower_id": "item due_at returned"},
    "b8_kind_notes": {"from_id": "text"}, "b8_reminders": {"from_id": "note due_at"}, "calls": {"caller_id": "media status started_at ended_at", "callee_id": "media status started_at ended_at"},
    "follow_requests": {"from_id": "to_id status"}, "friend_requests": {"from_id": "to_id status"}, "friends": {"user_id": "friend_id close bestie since"},
    "kudos": {"from_id": "kind note"}, "mood_mutes": {"user_id": "muted_id"}, "orbit_shares": {"owner_id": "viewer_id precision started_at ended_at"}}.items()}

STAFF = {"ui_layouts"}   # made at work, not about the person
NOT_STAFF_COLS = ("reviewed_by", "published_by")


def classified() -> set: return OWN | set(TWO) | STAFF


def columns(table, side: str) -> list | None:
    """The columns this side gets; None = not classified; [] = nothing."""
    t = table.name
    if t in STAFF: return []
    if t in TWO: return [c for c in TWO[t].get(side, []) if c in table.c]
    if t not in OWN: return None
    from .routes_trust import EXPORT_SECRET_COLS
    return [c.name for c in table.c if c.name not in DROP.get(t, ()) and c.name not in NOT_STAFF_COLS and not any(x in c.name.lower() for x in EXPORT_SECRET_COLS)]
