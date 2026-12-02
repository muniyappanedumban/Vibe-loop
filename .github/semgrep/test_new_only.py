"""Self-test of the gate (vibeloop1): one text() baselined in a file, two in the scan -> the second is new and fails."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import new_only as G

root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, "app"))
open(os.path.join(root, "app/gst.py"), "w").write("a = 1\ndb.execute(text(q))\nb = 2\ndb.execute(text(q))\n")
f = lambda line: {"check_id": "avoid-sqlalchemy-text", "path": "app/gst.py", "start": {"line": line}, "end": {"line": line}, "extra": {"lines": "requires login"}}
one, two = [f(2)], [f(2), f(4)]
base = os.path.join(root, "b.json"); json.dump({}, open(base, "w")); G.write(one, base, root)
b = json.load(open(base))
assert list(b) == ["avoid-sqlalchemy-text|app/gst.py|db.execute(text(q))"], b          # the real line, not "requires login"
assert G.check(one, b, root) == [], "the baselined finding passes"
assert len(G.check(two, b, root)) == 1, "a second identical finding in the same file must fail"
other = [{**f(2), "path": "app/x.py"}]; open(os.path.join(root, "app/x.py"), "w").write("\ndb.execute(text(q))\n")
assert len(G.check(other, b, root)) == 1, "the same line in another file is new"
G.write(two, base, root); b2 = json.load(open(base))
assert b2["avoid-sqlalchemy-text|app/gst.py|db.execute(text(q))#2"].startswith("TODO"), "a later --write never blesses a new finding"
print("new_only self-test: ok")
