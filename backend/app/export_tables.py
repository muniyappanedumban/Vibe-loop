"""What a data export takes from every table that points at a person. A table is in exactly one of three groups; one in none is left out and named in the
export's "incomplete" (tests/test_export_tables.py fails for it). Nothing the other person in a row wrote, and nothing that tells who they are where that
is not plainly known to both."""

# The row is the person's own: the columns they get. Every column is here or in DROP (a new one is left out, and the test fails until it is placed).
OWN = {t: cols.split() for t, cols in {
    "employees": "id brand job state number department branch place joined consent consent_at taken_back_at at left_at",      # with the contact and all records opened: employees.mine
    # The shop. Saved addresses are encrypted in the row: shop_erase.copy adds them, opened, to the person's copy.
    "shop_stores": "id name kind about logo banner state reason address pin town district state_code lat lng hours paused_until services order_ways site_url app_url quick_km self_delivery sent_at decided_at at",
    "shop_staff": "store_id role at", "shop_holds": "stock_id qty until state", "shop_carts": "ways offer use_points call_on_arrival at",
    "shop_cart_lines": "product_id variant_id qty price_seen at", "shop_addresses": "id label pin town district state_code lat lng at",
    "shop_orders": "id number way total costs pay_way pay_state place call_on_arrival later_at url at", "shop_order_parts": "id order_id store_id state state_at service total bill_no report_days at",
    "travel_requests": "id number kind what from_at until_at many people total_paise deposit_paise terms state state_at why note record steps at",
    "shop_proofs": "part_id step media_url at gone_at", "shop_problems": "id part_id what text media want state answer at",
    "shop_repeats": "id lines every days minute service next_at state at", "shop_plan_uses": "id store_id plan_id state from_at until_at at",
    "lift_vehicles": "id kind name colour seats photos helmets works per_km parcel_kg state reason opened_at sent_at decided_at at", "lift_trips": "id vehicle_id state from_name from_lat from_lng to_name to_lat to_lng km leave_at seats per_km parcels women at",
    "lift_answers": "id order_id vehicle_id state price at answered_at", "lift_fees": "id kind order_id vehicle_id amount gst state why at state_at",
    "shop_wallet_lines": "id side kind amount why ref at", "shop_cases": "id about reason penalty answer answer_by state decided_at at",
    "shop_point_lines": "name points ends_at at", "shop_wishes": "product_id at", "shop_price_watch": "product_id below at", "shop_tells": "store_id product_id variant_id until at", "shop_banners": "id slot_id kind_id words area store_id from_at until_at unit price in_plan pay_state paid_at state reason decided_at at", "shop_bookings": "id store_id product_id what from_at until_at people state state_at why note at",
    "shop_own_links": "app wanted tell state roles store_id joined_at at", "shop_own_jobs": "app ref side kind state total store_id answer_by at updated_at",
    "shop_prints": "id store_id job lines total paper binding cover note state state_at why at",
    "shop_drivers": "state vehicle works allowed pin town state_code km store_id on_since reason sent_at decided_at at",
    "biz_api_keys": "id name scopes ips day_limit test created_at last_used_at ends_at",   # Business API keys the person made (never the key or its hash)
    "biz_api_messages": "id org_id template at",       # Business API: messages a business sent the person through its key
    "biz_api_consents": "org_id state source at",      # the person's yes or stop for each business
    "biz_api_consent_log": "org_id action source at",  # every yes and stop, with time and source
    "advertisers": "id owner_id business_name legal_name email phone category website address tax_id representative status at",
    "loop_sessions": "id module side host_id title about kind how area place starts_at minutes seats status at",
    "loop_help_answers": "check_id user_id status at",
    "install_events": "product_id stage platform class user_id at",   # R170: which promoted app they installed and used, when
    "loop_queues": "id owner_id title area open most last at",
    "loop_tickets": "id queue_id user_id number status at",
    "loop_records": "id module conv_id user_id title about status due_at file_id at",
    "loop_record_people": "record_id user_id step status text at",
    "loop_post_replies": "post_id user_id status text amount confirmed at",
    "loop_post_comments": "id post_id user_id text at",
    "loop_session_people": "session_id user_id status swap note rating feedback attended at",
    "loop_session_items": "id session_id user_id done at",
    "loop_alerts": "user_id module area at last_at last_at",      # last_at: when they were last told; theirs
    "search_names": "user_id word",
    "loop_quizzes": "id session_id host_id q options correct status at",
    "loop_quiz_answers": "quiz_id user_id choice at",
    "loop_battle_votes": "battle_id user_id choice at",
    "assets": "id owner_id title kind hue synthetic core_identity versions",
    "travel_trip_people": "trip_id user_id state at",   # R154: trips one is asked to
    "travel_saves": "id user_id place area note budget month visited at",   # R154: the travel list
    "travel_suggestions": "id user_id what place_id name kind lat lng note state at decided_at",   # places the person sent to the staff desk
    "b10_countdowns": "id owner_id title event_at reminded at",
    "credit_entries": "id user_id delta reason ref at",
    "access_requests": "id user_id feature mode note status reason sent_at decided_at",   # R136
    "badges": "id user_id code source ref at",                                   # R78
    "assessment_attempts": "id user_id area level score shown started_at finished_at",   # R78: no item ids or picks (they point at the bank)
    "competition_entries": "id competition_id name captain_id status at",        # R78: the person's own entry (as captain)
    "job_posts": "id owner_id org_id title body place district pay_text kind status created_at closed_at",
    "job_applications": "id job_id applicant_id note resume_media_id status interview_at at",
    "b10_nod_areas": "id user_id area area_key at",
    "b10_poll_questions": "id creator_id question options status outcome closed_at at",
    "b10_relay_links": "id relay_id user_id position line at",
    "b10_relays": "id owner_id title max_links status at",
    "b10_sunrise_notes": "id user_id text show_at hide_at at",
    "b11_bucket_items": "id user_id text done_at photo_url at",
    "b11_pin_saves": "id pin_id user_id at",
    "b11_pins": "id user_id url title artist mood note at",
    "b11_swap_optins": "id user_id month at",
    "b11_throwback_entries": "id prompt_id user_id post_id caption at",
    "b11_truth_games": "id author_id statements lie revealed revealed_at at",
    "b11_truth_guesses": "id game_id user_id pick at",
    "b12_deal_reports": "id deal_id user_id reason at",
    "b12_deals": "id user_id shop text area expires_at hidden at",
    "b12_doodles": "id day user_id media_url caption at",
    "b12_fit_ratings": "id fit_id user_id style colour vibe at",
    "b12_fits": "id user_id media_url caption items at",
    "b12_milestone_congrats": "id milestone_id user_id note at",
    "b12_milestones": "id user_id threshold at",
    "b12_note_saves": "id note_id user_id at",
    "b12_notes": "id user_id title subject text at",
    "b12_pet_follows": "id pet_id user_id at",
    "b12_pet_likes": "id pet_id user_id at",
    "b12_pets": "id owner_id name species bio media_url at",
    "b13_answers": "id question_id user_id text at",
    "b13_guides": "id user_id title city blurb updated_at at",
    "b13_lang_profiles": "id user_id speaks learning note open at",
    "b13_needs": "id user_id cause title place details starts_at slots status at",
    "b13_questions": "id user_id title body tags at",
    "b13_signups": "id need_id user_id note status at",
    "b14_night_owl": "id user_id enabled start_min end_min tz_offset held held_since at",
    "b14_polls": "id conv_id created_by question options closes_at closed summary_msg_id at",
    "b14_shop_items": "id conv_id added_by name qty unit bought_at at",
    "b14_voice_notes": "id msg_id conv_id user_id text at",
    "b15_card_shares": "id card_id conv_id shared_by at",
    "b15_countdowns": "id conv_id created_by title target_at fired at",
    "b15_pay_cards": "id owner_id name upi note at",
    "b15_place_notes": "id conv_id user_id place note until_at at",
    "b16_lost_items": "id conv_id user_id kind item details place resolved_at at",
    "b16_mood_weather": "id conv_id user_id day sky note at",
    "b16_night_questions": "id text created_by at",
    "b16_pack_lists": "id conv_id created_by template_id title at",
    "b16_pack_templates": "id user_id name items uses at",
    "b16_recipe_cards": "id conv_id user_id note at",
    "b16_recipe_keeps": "card_id user_id at",
    "b16_workouts": "id conv_id user_id kind minutes day note at",
    "b17_anniv_mutes": "id conv_id user_id at",
    "b17_help_contacts": "id user_id contacts at",
    "b17_plan_polls": "id conv_id created_by title place slots closed final_slot at",
    "b2_challenge_entries": "id challenge_id user_id text media_url at",
    "b2_duel_takes": "id duel_id user_id side argument at",
    "b2_duels": "id author_id statement side_a side_b at",
    "b2_gratitude_notes": "id user_id day text at",
    "b2_spotlights": "id user_id position at",
    "b2_streak_freezes": "id user_id day at",
    "b2_vibe_votes": "id post_id user_id value at",
    "b3_goals": "id user_id title why steps done_at at",
    "b3_memories": "id user_id post_id note at",
    "b3_pulse": "id user_id area area_key text hidden expires_at at",
    "b3_pulse_reports": "id pulse_id user_id reason status at",
    "b3_skills": "id user_id teach learn note open at",
    "b3_wish_claims": "wish_id user_id at",
    "b3_wishes": "id owner_id title link note at",
    "b4_books": "id user_id title author status rating review at updated_at",
    "b4_gems": "id user_id name area category why at",
    "b4_meetups": "id host_id title place starts_at capacity note status at",
    "b4_mentor_notes": "id mentorship_id user_id text at",
    "b4_mentor_profiles": "id user_id role topic bio at",
    "b4_photo_entries": "id week user_id media_url caption at",
    "b4_photo_votes": "id entry_id user_id week at",
    "b4_recipe_cooks": "id recipe_id user_id at",
    "b4_recipe_saves": "recipe_id user_id at",
    "b4_recipes": "id user_id title ingredients steps minutes servings at",
    "b4_rsvps": "id meetup_id user_id status at",
    "b5_canvases": "id owner_id title locked at",
    "b5_mission_claims": "id mission_id fan_id proof status at decided_at",
    "b5_missions": "id creator_id title detail points active at",
    "b5_moodboards": "id owner_id name public at",
    "b5_poll_votes": "poll_id user_id choice at",
    "b5_polls": "id creator_id question options reveal_at at",
    "b6_birthdays": "id conv_id user_id month day reminded at",
    "b6_checkins": "id conv_id user_id day mood note at",
    "b6_dice": "id conv_id created_by question options method settled_at at",
    "b6_gifts": "id conv_id organiser_id for_name idea target currency purchased at",
    "b6_plans": "id conv_id created_by title place starts_at at",
    "b6_rides": "id conv_id driver_id dest leaves_at seats closed at",
    "b7_chores": "id conv_id created_by title every_days due_at last_at at",
    "b7_habit_checks": "id habit_id user_id day at",
    "b7_santas": "id conv_id organiser_id title budget status at",
    "b7_trips": "id conv_id created_by title starts at",
    "b7_watch_items": "id conv_id added_by title kind at",
    "b8_away_notes": "user_id text enabled start_min end_min tz_min at",
    "b8_emergency_cards": "user_id blood allergies meds notes contacts at updated_at",
    "b8_jar_items": "id conv_id saved_by at",
    "b8_meeting_notes": "id conv_id created_by title body at",
    "b9_budget_spends": "id budget_id user_id category amount note at",
    "b9_budgets": "id conv_id created_by title currency categories at",
    "b9_confession_boxes": "id conv_id created_by title open at",
    "b9_confessions": "id box_id user_id text at",
    "b9_pin_proposals": "id conv_id user_id text status pinned_at at",
    "b9_shelf_items": "id conv_id user_id url title note at",
    "b9_sprints": "id conv_id created_by goal minutes ends_at status at",
    "b9_tz_entries": "id conv_id user_id city offset_min wake sleep at",
    "capsules": "id owner_id title text media_url unlock_at at",
    "collections": "id owner_id name items at",
    "creator_monetization": "creator_id status features at",
    "drafts": "id user_id kind title body version device created_at updated_at",
    "echoes": "id post_id by url duration_sec at",
    "edges": "user_id kind target at",
    "group_calls": "id conv_id started_by media started_at ended_at",
    "handle_changes": "id user_id old new at",
    "highlights": "id owner_id title hue spark_ids position at",
    "hiring_applications": "id job_id applicant_id status answers cover_note resume_url source consent_at pruned at updated_at",   # HGV2-20: the applicant's own
    "hiring_jobs": "id poster_id org_id title category description skills salary_min salary_max exp_min exp_max vacancies work_mode job_type duration_months location state deadline_at screening platform status at updated_at closed_at",
    "hush_channel_reactions": "post_id user_id emoji at",
    "hush_channel_subs": "channel_id user_id muted at",
    "hush_channels": "id owner_id name about public suspended posts last_post_at at",
    "insights": "id owner_id text source corrected note",
    "lead_forms": "id owner_id name purpose template version spec retention_days expires_at target_count status at",
    "live_comments": "id live_id user_id text at",
    "live_events": "id author_id title at hue status started_at ended_at peak_viewers",
    "loops": "id owner_id title template size_limit min_score window_hours status opened_at silent paid_only fail_reason demo",
    "meeting_participants": "meeting_id user_id role response proposed_at recording_consent attended joined_at",   # HGV2-21
    "meetings": "id code host_id org_id kind title agenda starts_at duration_min mode place status recording minutes at updated_at",
    "message_receipts": "message_id user_id delivered_at read_at",
    "notices": "id user_id kind route read at module",
    "orbit_positions": "owner_id lat lng at",
    "onetap_orders": "id user_id app remote_ref state total_minor currency at updated_at",
    "trust_docs": "id user_id kind last4 status reason reupload_due valid_until decided_at tries second_why at",   # R123: masked only, never numbers or files
    "trust_checks": "id user_id kind slab scope status reason at decided_at",
    "trust_seals": "user_id type plan months scope from_at until show_glow show_hush status revoked_reason",
    "trust_seal_orders": "order_id user_id type months refunded at",
    "trust_consents": "id user_id check_id purpose notice_version granted_at withdrawn_at",
    "orders": "id user_id kind ref_id creator_id amount currency provider provider_ref test_mode status fee note at paid_at",
    "pacts": "id conv_id created_by title due_at at",
    "payouts": "id creator_id amount_paise status at",   # amount moved to whole paise (b4d6f8a0c2e4)
    "post_reactions": "user_id post_id key at",
    "post_views": "id post_id viewer_id day watch_ms completed pings source first_at last_at ok_ms qual",
    "privacy_requests": "id user_id kind status at",
    "qr_tokens": "id kind target_kind target_id created_by expires_at max_uses uses revoked_at at",
    "reports": "id reporter_id target reason reason_code status at",
    "reviews": "id type author_id target_id rating text context verified_purchase status at updated_at",
    "safe_arrivals": "id user_id note due_at status at closed_at",
    "sealed_devices": "user_id device_id at",
    "sounds": "id title artist url duration_sec cover_url genre source status uses created_by at",
    "spam_flags": "id user_id kind status at",
    "spark_answers": "id day user_id text at",
    "spark_views": "spark_id viewer_id at",
    "sparks": "id author_id hue text close at lens media_url place expires_at chain_id chain_open",
    "speakup_tickets": "id code reporter_id category target_type target_id details priority status at updated_at",
    "status_views": "status_id viewer_id at moji",
    "statuses": "id user_id kind text moji bg at media",
    "store_claims": "user_id product_id creator_id at",
    "store_products": "id creator_id title desc price currency media_url kind stock active demo at preview_url rights_declared_at",
    "subscriptions": "id user_id plan_id status renews_at order_id price at",
    "store_waits": "id store_id name people state state_at offer_until at",      # their place in a restaurant's waiting list
    "tabs": "id conv_id paid_by title amount currency at",
    "town_bans": "town_id user_id at",
    "town_join_requests": "town_id user_id note at",
    "town_members": "town_id user_id role at",
    "towns": "id name open hue about owner_id suspended at rules approval",
    "txns": "id creator_id kind gross fee at demo",
    "upload_sessions": "id owner_id filename ext mime kind size received sha256 duration_sec done media_id at",
}.items()}

# Columns of those rows that hold other people's words, ids or choices, a staff member's, or secrets.
DROP = {t: cols.split() for t, cols in {
    "employees": "user_id manager_id contact_enc",
    "shop_own_links": "id user_id ask_enc ask_until token_enc person_hash", "shop_own_jobs": "id link_id user_id asking version body",
    "shop_stores": "owner_id advertiser_id parent_id brand_id settings version", "shop_staff": "user_id", "shop_holds": "id key user_id", "shop_carts": "user_id address_id",
    "lift_vehicles": "user_id plate_enc plate_hash decided_by", "lift_trips": "driver_id key line free state_code district lat0 lat1 lng0 lng1", "lift_answers": "driver_id", "lift_fees": "once who_id ref",
    "shop_cart_lines": "id user_id", "shop_addresses": "user_id body", "shop_orders": "buyer_id key pay_order_id address repeat_id zone_id",
    "shop_order_parts": "seller_id reach quote steps answer_by collect_code door_code code_tries",      # steps name the store's people
    "shop_proofs": "id by_id", "shop_problems": "line_id buyer_id ticket_id", "shop_repeats": "user_id address_id", "shop_plan_uses": "owner_id key pay_order_id",
    "shop_wallet_lines": "owner_id key by", "shop_cases": "about_id person_id proof decided_by steps agent_id notes", "shop_point_lines": "id user_id key", "shop_wishes": "user_id", "shop_price_watch": "id user_id", "shop_tells": "id user_id", "shop_banners": "person_id creative change quote pay_order_id key promotion_id decided_by",
    "travel_requests": "user_id key org_id item_id cancel_hours code tries", "shop_bookings": "user_id staff_id code data key", "shop_prints": "part_id user_id key files code ticket_hash ticket_until opened data gone_at",
    "shop_drivers": "user_id lat lng helper_enc version",
    "biz_api_keys": "org_id prefix hash created_by",   # the business's id and the key's secret parts
    "biz_api_messages": "key_id user_id msg_id idem test",
    "biz_api_consents": "user_id", "biz_api_consent_log": "id user_id",
    "travel_suggestions": "by",   # the staff member who decided: their handle is not the person's data
    "credit_entries": "by",   # the staff member who granted it
    "install_events": "id event_id campaign_id creative_id placement_id zone_id source",   # the advertiser's and the engine's own keys
    "loop_sessions": "conv_id reminded alerted",
    "loop_queues": "stopped",
    "loop_records": "reminded",
    "loop_session_items": "text",   # the host's words
    "access_requests": "decided_by",   # R136: the staff member who decided
    "badges": "verified_by",  # R78: a staff handle or "server"
    "assessment_attempts": "items expires_at",   # R78: ids of bank questions (staff content) and the picks on them; the deadline says nothing
    "competition_entries": "members",   # R78: the other team members' ids
    "job_applications": "contact_enc call_link_id",   # encrypted at rest; a call link is a join secret
    "orders": "pay_url",      # a payment page: never given out again in an export (#389)
    "onetap_orders": "client_key asked_hash text_enc purge_at",
    "trust_docs": "number_enc number_bidx fields_enc files_enc files_purge_at version decided_by",   # R123: encrypted values, the duplicate index and blob names never leave
    "trust_checks": "docs order_id provider provider_ref decided_by version",   # decided_by: staff names never go to the person
    "trust_seals": "check_id",
    "trust_consents": "subject_ref doc_id keep_until",   # the person→subject_ref link is never exported (vibeloop5)   # keys of the connection; the text is shown and can be read in the app (GET /onetap/orders)
    "b16_recipe_cards": "title ingredients steps minutes servings source_id",   # a shared card can be a copy of someone else's recipe
    "advertisers": "review_note reviewed_by",
    "b10_countdowns": "subscribers",
    "b10_poll_questions": "votes",
    "b11_bucket_items": "metoo",
    "b12_deals": "upvotes",
    "b12_doodles": "likes",
    "b12_notes": "upvotes",
    "b13_answers": "upvotes",
    "b13_guides": "followers stops",
    "b13_questions": "best_answer_id",
    "b14_night_owl": "last_digest",
    "b14_polls": "votes result",
    "b14_shop_items": "bought_by",
    "b15_countdowns": "reactions",
    "b16_lost_items": "seen_by resolved resolution",
    "b16_pack_lists": "items",
    "b17_plan_polls": "ticks",
    "b2_challenge_entries": "votes",
    "b2_duel_takes": "backers",
    "b2_spotlights": "reason added_by",
    "b3_goals": "cheers",
    "b3_pulse": "reports",
    "b4_gems": "upvotes",
    "b5_canvases": "coauthors tiles",
    "b6_dice": "votes result",
    "b6_gifts": "pledges",
    "b6_plans": "rsvps",
    "b6_rides": "riders",
    "b7_chores": "rota turn last_by",
    "b7_santas": "joined pairs",
    "b7_trips": "days",
    "b7_watch_items": "votes ratings watched",
    "b8_emergency_cards": "shared_with",
    "b8_jar_items": "msg_id sender_id text msg_at",
    "b8_meeting_notes": "items",
    "b9_confessions": "reactions",
    "b9_pin_proposals": "yes",
    "b9_shelf_items": "read_by",
    "b9_sprints": "members quit",
    "capsules": "audience",
    "creator_monetization": "note reviewed_by",
    "group_calls": "participants",
    "hiring_applications": "history",   # the employer's status changes, handles and private notes
    "hiring_jobs": "review_note reviewed_by reports",   # staff review; other people's reports
    "hush_channels": "subscribers",
    "live_events": "room audience",
    "loops": "drafts members notes dna invite",
    "meeting_participants": "feedback",   # the host's notes about a candidate, never shown to them
    "meetings": "action_items application_id reminded pruned",   # action items can name other people as owners
    "notices": "title body params",
    "pacts": "items",
    "payouts": "token_id reviewed_by",
    "qr_tokens": "token_hash",
    "safe_arrivals": "watchers",
    "sealed_devices": "keys fallback",
    "spam_flags": "detail",
    "spark_answers": "cheers",
    "sparks": "poll include_ids hide_from",   # who the author chose, like statuses audience_ids/hide_ids
    "speakup_tickets": "evidence history",
    "statuses": "audience audience_ids hide_ids",
    "tabs": "split settled",
    "town_bans": "by reason",
    "towns": "invite_code",
    "store_waits": "user_id key table_id note data",      # the store's own note and table
    "txns": "from_name",
}.items()}

# Two people in one row: for each side's column, what that side may have. A side that is missing gets nothing, not even that the row exists.
TWO = {t: {side: cols.split() for side, cols in v.items()} for t, v in {
    "lift_orders": {"person_id": "id number service state seats from_name from_lat from_lng to_name to_lat to_lng km later_at offer price fee fee_gst women parcel why at", "driver_id": "id number service state seats from_name to_name km later_at price driver_fee at"},
    "lift_tips": {"person_id": "id about amount way at", "driver_id": "id about amount way at"}, "lift_stars": {"by_id": "id order_id stars words at", "about_id": "id stars words at"},
    "shop_jobs": {"sender_id": "id order_ref work state from_name from_addr from_pin packets at over_at", "buyer_id": "id order_ref work state packets at over_at",
                  "driver_id": "id work state packets cash_paise cash_taken pay_paise at over_at"},      # never the buyer's door to the driver, nor the driver to the buyer
    "agreements": {"person_id": "id kind party area title version from_at until_at state accepted_at at", "accepted_by": "id kind party area title version from_at until_at state accepted_at at"},      # the staff who made or approved it: nothing
    "brought": {"by_id": "id code state state_at at", "user_id": "id at"},      # never who the other one is
    "loop_battles": {"a_user": "a_post a_loop status ends_at at", "b_user": "b_post b_loop status ends_at at"},
    "loop_posts": {"owner_id": "id module side type kind title about area price photo options status expires_at at",      # c2: also names who was chosen: two people now
                   "chosen_id": "id module side type kind title area status at"},      # the one chosen sees what they were chosen for, not the owner's other fields
    "b10_compliment_cards": {"from_id": "template message"}, "b10_nods": {"from_id": "area_key"}, "b11_shoutouts": {"from_id": "note"}, "b11_swap_pairs": {},
    "b13_lang_requests": {"from_id": "message"}, "b14_group_roles": {"user_id": "conv_id label"}, "b15_appreciations": {"from_id": "conv_id week text"},
    "b15_wake_calls": {"from_id": "due_at note", "to_id": "due_at status on_time woke_at"}, "b16_workout_nudges": {"from_id": "conv_id"},
    "b17_silent_checks": {"asker_id": "", "target_id": "answer note"}, "b3_questions": {"owner_id": "answer", "asker_id": "text"}, "b3_swaps": {"from_id": "message"},
    "b4_mentorships": {"mentee_id": "note", "mentor_id": "topic"}, "b5_office_slots": {"creator_id": "starts_at minutes topic status", "booked_by": "starts_at minutes status"},
    "b5_thanks": {"author_id": "text"}, "b7_habits": {"owner_id": "title status"}, "b7_lends": {"lender_id": "item due_at returned", "borrower_id": "item due_at returned"},
    "b8_kind_notes": {"from_id": "text"}, "b8_reminders": {"from_id": "note due_at"}, "calls": {"caller_id": "media status started_at ended_at", "callee_id": "media status started_at ended_at"},
    "follow_requests": {"from_id": "to_id status"}, "friend_requests": {"from_id": "to_id status"}, "friends": {"user_id": "friend_id close bestie since"},
    "kudos": {"from_id": "kind note"}, "mood_mutes": {"user_id": "muted_id"}, "orbit_shares": {"owner_id": "viewer_id precision started_at ended_at"}}.items()}

STAFF = {"ui_layouts", "special_days", "pantry_moves", "supplier_papers"}   # made at work, not about the person


def classified() -> set: return set(OWN) | set(TWO) | STAFF


def columns(table, side: str) -> list | None:
    """The columns this side gets; None = not classified; [] = nothing."""
    if table.name in STAFF: return []
    if table.name in TWO: return [c for c in TWO[table.name].get(side, []) if c in table.c]
    if table.name not in OWN: return None
    return [c for c in OWN[table.name] if c in table.c]


def unplaced(table) -> list:
    """Own-row columns in neither list, or in both."""
    t = table.name
    return [c.name for c in table.c if t in OWN and (c.name in OWN[t]) == (c.name in DROP.get(t, []))]
