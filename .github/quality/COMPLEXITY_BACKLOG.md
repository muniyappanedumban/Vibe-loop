# Complexity backlog (from the 6 Dec 2026 staging release)

Functions that reached grade F or got more complex between 02ab888d5 and 8b2f708a2. Split each into smaller functions (with tests), then set STRICT: "1" in .github/workflows/duplicates-complexity.yml.

- [x] backend/app/addons/routes_addons_b7.py::trip_update: F (44), was D (27) — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/calls.py::handle: F (57), was F (45) — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/cutroom.py::_run: F (44), was E (38) — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/feature_center.py::why: F (46), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/game_history.py::_note: F (45), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/game_rules/badminton_ref.py::check: F (49), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/game_rules/volleyball_ref.py::check: F (81), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/loop_posts.py::create: F (42), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/loop_sessions.py::show: F (42), new — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [x] backend/app/main.py::bootstrap: F (58), was F (54) — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec)
- [ ] backend/app/notif_rules.py::put_rules: F (43), was E (36)
- [ ] backend/app/promotions.py::_validate: F (58), was F (57)
- [ ] backend/app/push.py::_send: F (133), was F (126)
- [ ] backend/app/render.py::_process: F (76), was F (47)
- [ ] backend/app/report_desk.py::content: F (45), new
- [ ] backend/app/routes_advertisers.py::put_policy: F (48), was E (36)
- [x] backend/app/routes_identity.py::otp_verify: F (47), was F (45) → split into _otp_candidates D (23), _otp_finish C (18), otp_verify B (8); same limits, holds, checks and answers in the same order (bg vibeloop3, 7 Dec)
- [x] backend/app/routes_media.py::serve: F (53), was F (45) — split (bg vibeloop7, vl7-cc): serve ~14, largest helper _access ~17; 391 media/fx tests same as before
- [x] backend/app/search_v3.py::run: F (48), was E (31) → split into _expansions B (9), _collect B (10), _hide_in_hush B (7), _ordered A (3), _strong_weak B (9), run C (15); same steps in the same order (bg vibeloop3, 7 Dec)
- [x] backend/app/routes_posts_edit.py::edit_post: F (69), was F (60) — split into ordered helpers, no behaviour change (bg vibeloop4, 7 Dec; largest helper _media)
- [x] backend/app/serial.py::preload_posts: F (49), was F (42) — split into one helper per part, no behaviour change (bg vibeloop4, 7 Dec)
- [ ] backend/app/staff_security.py::people_named: F (63), was F (57)
- [x] backend/app/studio_fx.py::create: F (52), was F (42) — split by op (bg vibeloop7, vl7-cc): create ~8, largest helper _preset ~10
- [ ] backend/app/studio_jobs.py::_check: F (67), was E (35)
- [ ] backend/app/trust.py::put_rules: F (51), was E (40)
