"""Staging CI shard 10 (vibeloop1): two workers made backend/.master_key at the same moment and one died with FileExistsError.
Now one of them makes it and every other one reads that same key; an existing key is never overwritten. No database needed."""
import multiprocessing as mp
import os, threading
from app import crypto_store as CS


def test_many_threads_at_once_get_one_key(tmp_path):
    path = str(tmp_path / ".master_key"); n = 16; start = threading.Barrier(n); got, errs = [], []
    def one():
        try: start.wait(); got.append(CS._dev_key(path))
        except Exception as e: errs.append(repr(e))
    ts = [threading.Thread(target=one) for _ in range(n)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert errs == [] and len(got) == n and len(set(got)) == 1
    assert open(path).read().strip() == got[0] and oct(os.stat(path).st_mode & 0o777) == "0o600"
    assert [f for f in os.listdir(tmp_path) if f != ".master_key"] == []      # no temp files left behind


def _proc(path, q):
    from app import crypto_store as C
    try: q.put(C._dev_key(path))
    except Exception as e: q.put("ERR " + repr(e))


def test_several_processes_at_once_get_one_key(tmp_path):
    path = str(tmp_path / ".master_key"); ctx = mp.get_context("spawn"); q = ctx.Queue()
    ps = [ctx.Process(target=_proc, args=(path, q)) for _ in range(6)]
    for p in ps: p.start()
    out = [q.get(timeout=60) for _ in ps]
    for p in ps: p.join(30)
    assert not any(x.startswith("ERR") for x in out) and len(set(out)) == 1 and open(path).read().strip() == out[0]


def test_an_existing_key_is_kept(tmp_path):
    path = str(tmp_path / ".master_key"); open(path, "w").write("kept-key")
    assert CS._dev_key(path) == "kept-key" and open(path).read() == "kept-key"


def test_a_file_still_being_written_is_waited_for(tmp_path):
    path = str(tmp_path / ".master_key"); open(path, "w").close()      # made, words not in yet (the old way of writing it)
    threading.Timer(0.1, lambda: open(path, "w").write("late-key")).start()
    assert CS._dev_key(path) == "late-key"


def test_without_hard_links_one_writer_still_wins(tmp_path, monkeypatch):
    path = str(tmp_path / ".master_key")
    def no_link(*a): raise PermissionError("no hard links here")
    monkeypatch.setattr(os, "link", no_link)
    k = CS._dev_key(path); assert open(path).read().strip() == k and CS._dev_key(path) == k
    assert [f for f in os.listdir(tmp_path) if f != ".master_key"] == []


def test_an_empty_file_that_never_fills_says_what_to_do(tmp_path):
    import pytest
    path = str(tmp_path / ".master_key"); open(path, "w").close()
    with pytest.raises(RuntimeError, match="set MASTER_KEY"): CS._dev_key(path, tries=3)
