"""An emergency brake for erasing accounts (env ERASURE_HOLD). It can't be undone, so production starts with it ON until the check for unsettled money is in.
Not set, "" or "0": off, nothing changes. Anything else holds, also a typing mistake. Asking for a deletion and cancelling it still work; only the erasure itself waits."""
import os

def held() -> bool: return os.environ.get("ERASURE_HOLD", "").strip() not in ("", "0")
