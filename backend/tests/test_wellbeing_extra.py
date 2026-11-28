"""CAT10K M086: mindful pause preference, focus streak (within own limit), weekly balance."""
import datetime as dt
from app import catalog10k as K
from app.db import SessionLocal
from app.routes_wellbeing import UsageDay

def test_streak_balance_pause(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    client.put("/me/wellbeing", headers=riya, json={"dailyLimitMin": 60, "mindfulPause": True, "tzOffset": 0})
    today = dt.datetime.now(dt.timezone.utc).date()
    with SessionLocal() as db:
        for i, m in ((1, 30), (2, 50), (3, 120), (8, 200)): db.add(UsageDay(user_id=uid, day=(today - dt.timedelta(days=i)).isoformat(), minutes=m))
        db.commit()
    s = client.get("/me/wellbeing/status", headers=riya).json()
    assert s["mindfulPause"] is True and s["focusStreak"] == {"days": 2, "needsLimit": False}     # day 3 was over the limit
    assert s["balance"]["thisWeekMin"] == 200 and s["balance"]["lastWeekMin"] == 200 and s["balance"]["changePct"] == 0
    with SessionLocal() as db:
        st = K.state(db); K.set_switch(st, "M086.A07", "glow", False); K.save(db, st); db.commit()
    assert client.put("/me/wellbeing", headers=riya, json={"mindfulPause": False}).status_code == 403
