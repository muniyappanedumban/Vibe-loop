"""FSI-9 acceptance on a controlled dataset (spec §16): exact match 100%, Precision@K / Recall@K / NDCG, zero leakage of
blocked / hidden / private / muted content, no duplicate ids in feed responses. Prints the numbers for FSI_EVALUATION.md."""
import json
from app.db import SessionLocal
from app import models as M
from app.search_eval import precision_at_k, recall_at_k, ndcg_at_k, exact_match_success, zero_result_rate

H = 3_600_000


def _user(uid, handle, name):
    db = SessionLocal(); db.add(M.User(id=uid, email=f"{uid}@eval.test", handle=handle, name=name, role="creator", hue=1, password_hash="x", verified=False)); db.commit(); db.close()

def _town(tid, name, about=""):
    db = SessionLocal(); db.add(M.Town(id=tid, name=name, about=about, hue=1, open=True, owner_id="u4")); db.commit(); db.close()

def _post(pid, uid, text, tags=(), audience="public", hidden=False):
    db = SessionLocal(); db.add(M.Post(id=pid, author_id=uid, kind="thought", text=text, interest="Life", mood="Happy", tags=list(tags), audience=audience,
                                       hidden=hidden, at=M.now_ms() - H)); db.commit(); db.close()

def ids(r, kind=None): return [x["id"] for x in r["results"] if not kind or x["type"] == kind]


def test_controlled_dataset_metrics(client, riya, capsys):
    # people: exact handles must come first, whatever else matches
    for i, (h, n) in enumerate([("@meena.kovai", "Meena R"), ("@meenakshi", "Meenakshi S"), ("@meena", "Meena K"), ("@arun.dev", "Arun Dev"), ("@arunima", "Arunima P")]):
        _user(f"ev{i}", h, n)
    exact = [(ids(client.get(f"/search/v3?q={q}&type=people", headers=riya).json()), t) for q, t in
             [("@meena", "ev2"), ("@meena.kovai", "ev0"), ("@arun.dev", "ev3"), ("@arunima", "ev4"), ("@meenakshi", "ev1")]]
    em = exact_match_success(exact)
    # hoods across scripts and spellings (Hush): relevant sets are known
    _town("evt1", "Kovai Coders"); _town("evt2", "கோவை சமையல்"); _town("evt3", "Coimbatore Runners"); _town("evt4", "Madurai Music"); _town("evt5", "Chennai Chess")
    cases = {"kovai": {"evt1", "evt2", "evt3"}, "கோவை": {"evt1", "evt2", "evt3"}, "coimbatore": {"evt1", "evt2", "evt3"}, "madurai": {"evt4"}, "chennai": {"evt5"}}
    p, r, n, outs = [], [], [], []
    for q, rel in cases.items():
        res = client.get(f"/search/v3?q={q}&module=hush&type=hoods&limit=10", headers=riya).json()
        got = [x for x in ids(res) + [x["id"] for x in res["related"]] if x.startswith("evt")]
        outs.append(got); p.append(precision_at_k(got, rel, 3)); r.append(recall_at_k(got, rel, 3)); n.append(ndcg_at_k(got, rel, 3))
    zr = zero_result_rate(outs)
    # leakage: blocked author, hidden post, circle-only post, muted keyword must never appear
    _post("evp1", "u5", "secret mango recipe"); _post("evp2", "u4", "mango festival", hidden=True); _post("evp3", "u6", "mango for friends only", audience="circle")
    _post("evp4", "u3", "mango spam deal"); _post("evp5", "u3", "mango harvest diary")
    db = SessionLocal()
    if not db.get(M.Edge, ("usr_riya", "block", "u5")): db.add(M.Edge(user_id="usr_riya", kind="block", target="u5")); db.commit()
    db.close()
    client.post("/me/content-prefs", json={"kind": "mute", "targetType": "keyword", "target": "spam"}, headers=riya)
    leaked = set(ids(client.get("/search/v3?q=mango&type=posts&limit=20", headers=riya).json(), "posts")) & {"evp1", "evp2", "evp3", "evp4"}
    feed_ids = [it["id"] for it in client.get("/feed/v2?mode=fresh", headers=riya).json()["items"]]
    dup = len(feed_ids) - len(set(feed_ids)); feed_leak = set(feed_ids) & {"evp1", "evp2", "evp4"}
    report = {"exactMatchSuccess": em, "precision@3": round(sum(p) / len(p), 3), "recall@3": round(sum(r) / len(r), 3), "ndcg@3": round(sum(n) / len(n), 3),
              "zeroResultRate": zr, "searchLeaks": sorted(leaked), "feedLeaks": sorted(feed_leak), "duplicateIdsInFeed": dup}
    print("FSI_EVAL " + json.dumps(report))
    assert em == 1.0 and zr == 0.0 and not leaked and not feed_leak and dup == 0
    assert report["recall@3"] == 1.0 and report["ndcg@3"] >= 0.9
