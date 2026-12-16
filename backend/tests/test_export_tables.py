"""Every table that points at a person is classified; an export holds nothing of the other person's."""
from app import export_tables as X
from app import models as M
from app import routes_trust as T
from app.db import Base, SessionLocal


def _tables(): return {t for t, _ in T._user_fk_columns() if t != "users" and t not in T.EXPORT_SKIP_TABLES}


def test_every_table_is_classified_once():
    assert sorted(_tables() - X.classified()) == [], "classify new tables in app/export_tables.py"
    assert sorted(X.classified() - _tables()) == []
    assert not set(X.OWN) & set(X.TWO) and not set(X.OWN) & X.STAFF and not set(X.TWO) & X.STAFF and set(X.DROP) <= set(X.OWN)


def test_every_column_of_an_own_row_is_placed_once():
    assert {t: u for t in X.OWN if (u := X.unplaced(Base.metadata.tables[t]))} == {}
    for t in X.OWN: assert set(X.OWN[t]) | set(X.DROP.get(t, [])) == set(Base.metadata.tables[t].columns.keys()), t


def test_a_new_column_is_left_out_and_noticed():
    from sqlalchemy import Column, MetaData, String
    t = Base.metadata.tables["drafts"].to_metadata(MetaData()); t.append_column(Column("brand_new", String(9)))
    assert "brand_new" not in X.columns(t, "user_id") and X.unplaced(t) == ["brand_new"]


def test_no_secret_column_is_given():
    for t, cols in X.OWN.items(): assert not [c for c in cols if any(x in c.lower() for x in T.EXPORT_SECRET_COLS)], t


# JSON can hold anything: each one that is given was read where it is written (29 Nov 2026) and holds only what the person entered or chose.
JSON_READ = {"travel_requests.record", "travel_requests.steps",      # 17 Dec: what both sides wrote about one rental, as its own page shows it; no names
             "lift_vehicles.photos", "lift_vehicles.works", "shop_own_links.roles", "shop_stores.hours", "shop_stores.services", "shop_stores.order_ways", "shop_carts.ways", "shop_orders.costs", "shop_orders.place", "shop_problems.media",
             "shop_repeats.lines", "shop_repeats.days", "shop_prints.lines", "shop_drivers.works", "shop_drivers.allowed", "shop_banners.words",      # 16 Dec: the person's own choices; costs are names and sums
             "assets.versions", "b10_poll_questions.options", "b11_truth_games.statements", "b12_fits.items", "b13_lang_profiles.speaks",
             "b13_lang_profiles.learning", "b13_questions.tags", "b14_polls.options", "b16_pack_templates.items", "b17_help_contacts.contacts", "b17_plan_polls.slots",
             "b3_goals.steps", "b4_recipes.ingredients", "b4_recipes.steps", "b5_polls.options", "b6_dice.options", "b8_emergency_cards.contacts", "b9_budgets.categories", "collections.items",
             "creator_monetization.features", "drafts.body", "highlights.spark_ids", "lead_forms.spec", "statuses.media",
             "hiring_applications.answers", "hiring_jobs.skills", "hiring_jobs.screening",
             "loop_quizzes.options", "biz_api_keys.scopes", "biz_api_keys.ips"}   # 5 Dec: the host's own quiz answers to choose from   # 1 Dec: the applicant's own answers; the poster's skills and questions


def test_json_columns_are_given_only_after_reading():
    from sqlalchemy import JSON
    assert {f"{t}.{c}" for t, cols in X.OWN.items() for c in cols if isinstance(Base.metadata.tables[t].c[c].type, JSON)} == JSON_READ

def test_the_lists_name_real_columns():
    fk = {}
    for t, c in T._user_fk_columns(): fk.setdefault(t, set()).add(c)
    for t, sides in X.TWO.items():
        assert set(sides) <= fk[t], t
        for cols in sides.values(): assert set(cols) <= set(Base.metadata.tables[t].columns.keys()), t
    for t in X.OWN: assert len(fk[t]) == 1, f"{t} points at two people: not OWN"


def test_no_side_gets_the_others_id_unless_they_chose_them():
    chosen = {("follow_requests", "to_id"), ("friend_requests", "to_id"), ("friends", "friend_id"), ("mood_mutes", "muted_id"), ("orbit_shares", "viewer_id")}
    fk = set(T._user_fk_columns())
    assert {(t, c) for t, s in X.TWO.items() for cols in s.values() for c in cols if (t, c) in fk} == chosen


# Who wrote each text, said here a second time on purpose: the rules in app/export_tables.py are checked against this, not against themselves.
WROTE = {"b10_compliment_cards": {"message": "from_id", "template": "from_id"}, "b11_shoutouts": {"note": "from_id"}, "b13_lang_requests": {"message": "from_id"},
         "b15_appreciations": {"text": "from_id"}, "b15_wake_calls": {"note": "from_id"}, "b17_silent_checks": {"answer": "target_id", "note": "target_id"},
         "b3_questions": {"text": "asker_id", "answer": "owner_id"}, "b3_swaps": {"message": "from_id"}, "b4_mentorships": {"note": "mentee_id", "topic": "mentor_id"},
         "b5_office_slots": {"topic": "creator_id"}, "b5_thanks": {"text": "author_id"}, "b8_kind_notes": {"text": "from_id"}, "b8_reminders": {"note": "from_id"},
         "kudos": {"note": "from_id"}}


def test_every_two_person_row_keeps_the_other_side_out(client):
    """Words and ids of one side never reach the other side's export, for every table and side, with real rows."""
    from sqlalchemy import Boolean, Integer, BigInteger, Float, JSON, text
    left = []
    for t, sides in X.TWO.items():
        tab = Base.metadata.tables[t]; fk = [c for n, c in T._user_fk_columns() if n == t]
        db = SessionLocal()
        try:
            row = {}
            for i, c in enumerate(tab.c):
                if c.name in fk: row[c.name] = f"u{3 + fk.index(c.name)}"
                elif c.primary_key: row[c.name] = 987650 + i if isinstance(c.type, (Integer, BigInteger)) else "x-row"
                elif isinstance(c.type, Boolean): row[c.name] = False
                elif isinstance(c.type, (Integer, BigInteger, Float)): row[c.name] = 1
                elif isinstance(c.type, JSON): row[c.name] = []
                else: row[c.name] = f"w-{c.name}"[: getattr(c.type, "length", None) or 30]
            db.execute(text("SET LOCAL session_replication_role = replica")); db.execute(tab.delete())
            for (ck,) in db.execute(text("select conname from pg_constraint where contype = 'c' and conrelid = cast(:t as regclass)"), {"t": t}).all():
                db.execute(text(f'ALTER TABLE "{t}" DROP CONSTRAINT "{ck}"'))   # made-up values; the whole transaction is rolled back
            db.execute(tab.insert().values(**row))
            for side in fk:
                out, _ = T.export_other_tables(db, row[side]); got = out.get(t, [])
                allowed = sides.get(side, [])
                assert (not got) if not allowed else all(set(g) <= set(allowed) for g in got), (t, side, got)
                if allowed: assert got, (t, side)
                for c, writer in WROTE.get(t, {}).items():
                    if writer != side: assert all(c not in g for g in got), (t, side, c)
            assert t not in T.export_other_tables(db, "nobody-in-this-row")[0], t
        except AssertionError: raise
        except Exception as e: left.append(f"{t}: {type(e).__name__} {str(e)[:120]}")
        finally: db.rollback(); db.close()
    assert left == []


def test_an_unclassified_table_is_left_out_and_named(client, monkeypatch):
    monkeypatch.setattr(X, "OWN", {t: c for t, c in X.OWN.items() if t != "drafts"})
    with SessionLocal() as db: out, missing = T.export_other_tables(db, "u4")
    assert "drafts" in missing and "drafts" not in out


def test_staff_export_has_no_other_data_without_a_request(client, admin):
    with SessionLocal() as db:
        db.query(M.PrivacyRequest).filter_by(user_id="u4").delete(); db.commit()
    d = client.get("/admin/privacy/users/u4/export?reason=Access request 12", headers=admin).json()
    assert d["otherData"] == {} and d["chatsNote"]
