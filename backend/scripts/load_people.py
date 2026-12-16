"""Many people for a load test: fills a LOCAL, throwaway database and writes one sign-in per test person to a file.
  DATABASE_URL=...vl9_load python scripts/load_people.py --people 100000 --posts 500000 --tokens 1000 --out tokens.json
Rows are copies of one real row with their own ids, so every column has a valid value. Not for a shared database: the name must contain "load"."""
import argparse, json, time
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from app import main, models as M, models_shop as S          # main: every table is known
from app.db import SessionLocal, engine
from app.models_conv_members import ConvMember
from app.security import make_access

ap = argparse.ArgumentParser()
for k, v in (("people", 100_000), ("posts", 500_000), ("follows", 40), ("chats", 5), ("messages", 10), ("notices", 5), ("stores", 2_000), ("products", 50_000), ("tokens", 1_000)): ap.add_argument("--" + k, type=int, default=v)
ap.add_argument("--out", default="load_tokens.json"); A = ap.parse_args()
url = make_url(str(engine.url))
if "load" not in (url.database or "") or url.host not in ("127.0.0.1", "localhost"): raise SystemExit("only a local database with 'load' in its name")


@event.listens_for(engine, "begin")
def _no_limit(cx): cx.exec_driver_sql("SET LOCAL statement_timeout = 0")      # the app's limit for one question is for people, not for this


def copies(db, model, tpl_id: str, n: int, sets: str, key: str = "id"):
    """n copies of one row; `sets` is SQL for jsonb_build_object, with i = 0..n-1."""
    t = model.__tablename__; t0 = time.time()
    for a in range(0, n, 50_000):
        db.execute(text(f"INSERT INTO {t} SELECT (jsonb_populate_record(p, jsonb_build_object({sets}))).* FROM (SELECT p FROM {t} p WHERE p.{key} = :tpl) x, generate_series({a}, {min(n, a + 50_000) - 1}) i"), {"tpl": tpl_id}); db.commit()
    print(f"{t}: {n} rows, {time.time() - t0:.0f} s", flush=True)


now = int(time.time() * 1000); P = A.people
with SessionLocal() as db:
    def tpl(row): db.add(row); db.commit(); return row
    tpl(M.User(id="lu_t", email="lt@load.example", handle="lu_t", name="Load", role="user", password_hash="!x"))
    copies(db, M.User, "lu_t", P, "'id','lu_'||i,'email','l'||i||'@load.example','handle','lu_'||i,'name','Person '||i")
    tpl(M.Post(id="lp_t", author_id="lu_t", kind="thought", text="first"))
    copies(db, M.Post, "lp_t", A.posts, f"'id','lp_'||i,'author_id','lu_'||((i::bigint*7919)%{P}),'text','post '||i||' chai monsoon market','at',{now}-i::bigint*5000")      # 500,000 posts = 29 days
    n, f = min(P, 100_000) * A.follows, A.follows; t0 = time.time()      # everybody follows `follows` people
    for a in range(0, n, 500_000):
        db.execute(text(f"INSERT INTO edges (user_id, kind, target, at) SELECT 'lu_'||(i/{f}), 'follow', 'lu_'||((i/{f}+1+(i%{f})*37)%{P}), {now} FROM generate_series({a},{min(n, a + 500_000) - 1}) i ON CONFLICT DO NOTHING")); db.commit()
    print(f"edges: {n} rows, {time.time() - t0:.0f} s", flush=True)
    c = P * A.chats // 2      # every chat has two people: i and a neighbour
    who = f"'lu_'||(i%{P})", f"'lu_'||((i%{P}+1+i/{P})%{P})"
    tpl(M.Conv(id="lc_t", members=["lu_t"], created_by="lu_t"))
    copies(db, M.Conv, "lc_t", c, f"'id','lc_'||i,'members',jsonb_build_array({who[0]},{who[1]}),'last_at',{now}-i,'created_by',{who[0]}")
    for w in who: db.execute(text(f"INSERT INTO {ConvMember.__tablename__} (conv_id,user_id,joined_at) SELECT 'lc_'||i, {w}, {now} FROM generate_series(0,{c - 1}) i ON CONFLICT DO NOTHING"))
    db.commit(); tpl(M.ChatMsg(id="lm_t", conv_id="lc_t", sender="lu_t", text="hello"))
    copies(db, M.ChatMsg, "lm_t", c * A.messages, f"'id','lm_'||i,'conv_id','lc_'||(i%{c}),'sender','lu_'||((i%{c})%{P}),'at',{now}-i::bigint*100,'text','message '||i")
    tpl(M.Notice(id="ln_t", user_id="lu_t", kind="like", title="Hello"))
    copies(db, M.Notice, "ln_t", P * A.notices, f"'id','ln_'||i,'user_id','lu_'||(i%{P}),'at',{now}-i::bigint*50")
    tpl(S.ShopStore(id="ls_t", owner_id="lu_t", name="Load store", state="open", town="Pune", district="Pune", state_code="MH", pin="411001", lat=18.52, lng=73.85, services=["standard"], order_ways=["loopvib"]))
    copies(db, S.ShopStore, "ls_t", A.stores, f"'id','ls_'||i,'owner_id','lu_'||i,'name','Store '||i,'lat',8+(i%250)/10.0,'lng',72+(i%170)/10.0")
    tpl(M.Product(id="lg_t", creator_id="lu_t", title="Load", price=9900, kind="physical")); tpl(S.ShopItem(product_id="lg_t", store_id="ls_t", state="live", find="load")); tpl(S.ShopStock(id="lk_t", store_id="ls_t", product_id="lg_t", on_hand=1000))
    copies(db, M.Product, "lg_t", A.products, f"'id','lg_'||i,'creator_id','lu_'||(i%{A.stores}),'title','Product '||i,'price',100*(10+i%900)")
    copies(db, S.ShopItem, "lg_t", A.products, f"'product_id','lg_'||i,'store_id','ls_'||(i%{A.stores}),'find','product '||i||' cotton shirt','sold',(i*31)%500,'at',{now}-i::bigint*1000", "product_id")
    copies(db, S.ShopStock, "lk_t", A.products, f"'id','lk_'||i,'store_id','ls_'||(i%{A.stores}),'product_id','lg_'||i")
    out = []
    for i in range(0, P, max(1, P // A.tokens)):
        out.append(make_access(db.get(M.User, f"lu_{i}")))
with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as cx: cx.execute(text("ANALYZE"))
json.dump(out, open(A.out, "w")); print(len(out), "sign-ins written")
