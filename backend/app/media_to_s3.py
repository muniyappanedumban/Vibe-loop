"""Media ↔ S3 tool for operators. Run it inside the API (or worker) container, where MEDIA_DIR, S3_BUCKET, S3_REGION and the
host role are already set. Runbook: docs/operations/MEDIA_STORAGE.md.

  python -m app.media_to_s3 --check            # preflight: credentials, read/write/delete, presigned GET, versioning, disk
  python -m app.media_to_s3 --dry-run          # what a copy would do
  python -m app.media_to_s3                    # copy local media to the bucket; safe to re-run (same-size objects are skipped)
  python -m app.media_to_s3 --delete-local     # copy, verify, then remove the local file (what the background sweep does)
  python -m app.media_to_s3 --restore          # rollback: download every object back into MEDIA_DIR under its original name

Only files named <id>.<ext> at the top of MEDIA_DIR that have a media row are copied: files without a row are uploads still
in progress (or left by a crashed request) and are only counted. Works with MEDIA_BACKEND=local too (S3_BUCKET must be set),
so the copy can be made BEFORE switching the backend. Exit code 1 if anything failed.
"""
import argparse, os, re, secrets, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

ID_RE = re.compile(r"^[A-Za-z0-9]{1,40}$")


def _say(ok: bool | None, what: str, detail: str = "") -> bool:
    print(f"  {'ok  ' if ok else 'FAIL' if ok is False else 'note'}  {what}" + (f" — {detail}" if detail else "")); return ok is not False


def check() -> int:
    """Preflight. Writes one small probe object under the prefix and deletes it again."""
    from . import storage
    good = True
    print(f"backend={storage.backend()} bucket={os.environ.get('S3_BUCKET', '')!r} region={os.environ.get('S3_REGION', 'ap-south-1')} prefix={storage._prefix()!r} "
          f"keepLocal={storage._keep_local()} versioned={storage._versioned()} mediaDir={storage._media_dir()}")
    try: b, c = storage._bucket(), storage.client()
    except Exception as e: _say(False, "settings", str(e)); return 1
    try: c.head_bucket(Bucket=b); _say(True, "credentials + bucket reachable (s3:ListBucket)")
    except Exception as e:
        _say(False, "credentials + bucket reachable", f"{type(e).__name__}: {e}. Inside Docker on EC2 this is usually the instance metadata hop limit (needs 2) or a missing role policy.")
        return 1
    key, body = f"{storage._prefix()}.vl-probe-{secrets.token_hex(6)}", secrets.token_bytes(64)
    try:
        args = storage._upload_args("probe.bin", "application/octet-stream")
        c.put_object(Bucket=b, Key=key, Body=body, **args); good &= _say(True, "write (s3:PutObject)", f"encryption {args.get('ServerSideEncryption', 'bucket default')}")
    except Exception as e: _say(False, "write (s3:PutObject)", f"{type(e).__name__}: {e}"); return 1
    try: good &= _say(c.get_object(Bucket=b, Key=key)["Body"].read() == body, "read back (s3:GetObject)")
    except Exception as e: good &= _say(False, "read back (s3:GetObject)", type(e).__name__)
    try:
        u = c.generate_presigned_url("get_object", Params={"Bucket": b, "Key": key, "ResponseContentType": "application/octet-stream"}, ExpiresIn=60)
        if not u.startswith("https://"): raise ValueError("presigned URL must be https")   # so the urlopen below (bandit B310) is https-only
        with urllib.request.urlopen(u, timeout=20) as r: good &= _say(r.status == 200 and r.read() == body, "presigned GET (what phones and browsers will use)", u.split("?")[0])
    except Exception as e: good &= _say(False, "presigned GET", f"{type(e).__name__}: {e}")
    try: c.list_objects_v2(Bucket=b, Prefix=key, MaxKeys=1); good &= _say(True, "list (s3:ListBucket)")
    except Exception as e: good &= _say(False, "list (s3:ListBucket)", type(e).__name__)
    really_versioned = None
    try:
        v = c.get_bucket_versioning(Bucket=b).get("Status") or "off"; really_versioned = v == "Enabled"
        if really_versioned != storage._versioned():
            good &= _say(False, "versioning", f"bucket versioning is {v} but S3_VERSIONED={'1' if storage._versioned() else '0'}: " +
                         ("erasure would leave old versions behind — set S3_VERSIONED=1" if really_versioned else "set S3_VERSIONED=0"))
        else: _say(True, "versioning matches S3_VERSIONED", v)
    except Exception as e: _say(None, "versioning not readable", f"{type(e).__name__} (needs s3:GetBucketVersioning); S3_VERSIONED={'1' if storage._versioned() else '0'} is trusted as set")
    try:
        if storage._versioned() or really_versioned:   # remove the probe completely, whatever the setting says
            for _ in range(2):   # the first pass may leave only a delete marker behind
                vs = c.list_object_versions(Bucket=b, Prefix=key)
                objs = [{"Key": key, "VersionId": x["VersionId"]} for x in (vs.get("Versions") or []) + (vs.get("DeleteMarkers") or [])]
                if objs: c.delete_objects(Bucket=b, Delete={"Objects": objs, "Quiet": True})
            vs = c.list_object_versions(Bucket=b, Prefix=key)
            good &= _say(not (vs.get("Versions") or vs.get("DeleteMarkers")), "delete every version (s3:ListBucketVersions + s3:DeleteObjectVersion)")
        else:
            c.delete_object(Bucket=b, Key=key)
            good &= _say(storage._remote_size(key) is None, "delete (s3:DeleteObject)")
    except Exception as e: good &= _say(False, "delete", f"{type(e).__name__}: {e} — the probe {key} may still be in the bucket")
    d = storage._media_dir(); probe = os.path.join(d, f".vl-probe-{secrets.token_hex(4)}")
    try:
        with open(probe, "wb") as f: f.write(b"x")
        try: os.link(probe, probe + ".l"); os.remove(probe + ".l"); _say(True, "MEDIA_DIR writable, hard links supported")
        except OSError: _say(None, "MEDIA_DIR writable, no hard links", "render/caption jobs will copy the source instead of linking it")
        os.remove(probe)
    except OSError as e: good &= _say(False, "MEDIA_DIR writable", f"{type(e).__name__}: {e}")
    print("PREFLIGHT " + ("PASSED" if good else "FAILED"))
    return 0 if good else 1


def copy(dry_run: bool, delete_local: bool, workers: int) -> int:
    from . import storage
    d = storage._media_dir(); names = storage.local_names()
    rows = storage._media_rows([n.split(".", 1)[0] for n in names]) if names else {}
    todo = [n for n in names if n.split(".", 1)[0] in rows]
    counts = {"uploaded": 0, "present": 0, "busy": 0, "gone": 0, "failed": 0, "noRow": len(names) - len(todo), "deletedLocal": 0}

    def one(n: str) -> str:
        p = os.path.join(d, n)
        try:
            if dry_run:
                same = storage._remote_size(storage._key(n)) == os.path.getsize(p)
                if not same: print(f"would copy {n} → s3://{storage._bucket()}/{storage._key(n)} ({os.path.getsize(p)} B)")
                return "present" if same else "uploaded"
            state = storage.push(p, n, rows[n.split(".", 1)[0]], evict=delete_local)
            if delete_local and state in ("uploaded", "present") and not os.path.exists(p): return state + "+deleted"
            return state
        except Exception as e:
            print(f"FAILED {n}: {type(e).__name__}: {e}", file=sys.stderr); return "failed"

    with ThreadPoolExecutor(max(1, workers)) as ex:
        for state in ex.map(one, todo):
            if state.endswith("+deleted"): counts["deletedLocal"] += 1; state = state[:-8]
            counts[state] += 1
    print(("DRY RUN · " if dry_run else "") + " · ".join(f"{k} {v}" for k, v in counts.items()) + f" · {d} → s3://{storage._bucket()}/{storage._prefix()}")
    if counts["busy"]: print("busy = another uploader (the background sweep) had the file; run again to confirm")
    return 1 if counts["failed"] else 0


def restore(dry_run: bool, workers: int) -> int:
    """Download every media object back to MEDIA_DIR under its original "<id>.<ext>" name (from object metadata)."""
    from . import storage
    c, b, prefix, d = storage.client(), storage._bucket(), storage._prefix(), storage._media_dir()
    keys = []
    for page in c.get_paginator("list_objects_v2").paginate(Bucket=b, Prefix=prefix):
        keys += [(o["Key"], o["Size"]) for o in page.get("Contents") or [] if ID_RE.match(o["Key"][len(prefix):])]
    have = {n.split(".", 1)[0]: n for n in storage.local_names()}
    rows = storage._media_rows([k[len(prefix):] for k, _ in keys]) if keys else {}
    counts = {"restored": 0, "present": 0, "failed": 0, "noName": 0}

    def one(item) -> str:
        key, size = item; mid = key[len(prefix):]
        try:
            if mid in have and os.path.getsize(os.path.join(d, have[mid])) == size: return "present"
            name = (c.head_object(Bucket=b, Key=key).get("Metadata") or {}).get("name") or ""
            if not storage._name_re().match(name) or name.split(".", 1)[0] != mid:
                if mid not in rows: return "noName"   # no metadata and no media row: we can't know its extension
                from .routes_uploads import ALLOWED
                name = f"{mid}.{next((e for e, (_, mime, _f) in ALLOWED.items() if mime == rows[mid]), 'bin')}"
            if dry_run: print(f"would restore {name} ({size} B)"); return "restored"
            tmp = os.path.join(d, f".restore-{secrets.token_hex(4)}-{name}")
            try:
                c.download_file(b, key, tmp)
                if os.path.getsize(tmp) != size: raise RuntimeError("size mismatch after download")
                os.replace(tmp, os.path.join(d, name))
            finally:
                if os.path.exists(tmp): os.remove(tmp)
            return "restored"
        except Exception as e:
            print(f"FAILED {key}: {type(e).__name__}: {e}", file=sys.stderr); return "failed"

    with ThreadPoolExecutor(max(1, workers)) as ex:
        for state in ex.map(one, keys): counts[state] += 1
    print(("DRY RUN · " if dry_run else "") + " · ".join(f"{k} {v}" for k, v in counts.items()) + f" · s3://{b}/{prefix} → {d}")
    return 1 if counts["failed"] or counts["noName"] else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true"); ap.add_argument("--restore", action="store_true")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--delete-local", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    if a.check: return check()
    if a.restore:
        if a.delete_local: ap.error("--restore and --delete-local don't go together")
        return restore(a.dry_run, a.workers)
    return copy(a.dry_run, a.delete_local, a.workers)


if __name__ == "__main__":
    sys.exit(main())
